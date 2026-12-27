//! Phrase search with no file, network, clock or thread access.
//!
//! `Engine::search` either answers or names the blocks it needs. The host reads those, hands them over with `put`, and
//! asks again. The plugin, the website and the HTTP service differ only in how they read a block.

mod block;
mod text;

pub use block::{Author, crc32, gunzip, gzip_header, posting, sentences};
pub use text::tokens;

use block::Block;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, HashMap};

pub const FORMAT: u32 = 1;
/// Results on one page, at most.
pub const MAX_LIMIT: usize = 50;
pub const MAX_QUERY_BYTES: usize = 200;
/// Words and wildcards together.
pub const MAX_WORDS: usize = 12;
/// The index says how many words follow a word only up to this number.
pub const MAX_TRAILING_WILDCARDS: usize = 3;

const USERS: &str = "users.bin";

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct Credit {
    pub attribution: String,
    #[serde(flatten)]
    pub license: License,
}

#[derive(Serialize, Deserialize, Clone, Debug, PartialEq)]
#[serde(rename_all = "camelCase")]
pub struct License {
    pub license: String,
    pub license_url: String,
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct Manifest {
    pub format: u32,
    pub id: String,
    pub name: String,
    /// Date of the source export, `YYYY-MM-DD`. Also the name of the folder that holds the pack.
    pub version: String,
    #[serde(flatten)]
    pub credit: Credit,
    /// The page of a sentence is this address followed by its id.
    pub sentence_url: String,
    /// Only when the source has author pages: the page is this address followed by the number of the author.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    pub author_url: Option<String>,
    /// Only together with `author_url`: the licences of the sentences, when they differ. Each author entry names one.
    #[serde(default, skip_serializing_if = "Vec::is_empty")]
    pub licenses: Vec<License>,
    pub sentences: u32,
    /// Size of all blocks as stored.
    pub bytes: u64,
    /// Every block with the CRC-32 of its unpacked bytes, so a block of another version is refused.
    pub blocks: BTreeMap<String, u32>,
    /// Number of the first sentence of each `s<i>.bin`.
    pub first_sentences: Vec<u32>,
    /// First word of each `t<i>.bin`, in UTF-8 byte order.
    pub first_words: Vec<String>,
}

#[derive(Serialize, Debug, PartialEq)]
pub struct Hit {
    pub id: u32,
    pub author: String,
    pub text: String,
    /// Start and end of the match in UTF-16 units, as JavaScript counts them.
    pub range: [u32; 2],
    pub source: String,
    /// The page of the author, when the source has such pages.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub profile: Option<String>,
    /// The licence of this sentence, when it can differ from sentence to sentence. Otherwise that of `credit` holds.
    #[serde(flatten)]
    pub license: Option<License>,
}

#[derive(Serialize, Debug, PartialEq)]
#[serde(untagged)]
pub enum Step {
    Need { need: Vec<String> },
    Done { total: usize, hits: Vec<Hit>, credit: Credit },
}

#[derive(Debug, PartialEq)]
pub enum Error {
    /// The question cannot be answered as it was asked.
    Query(String),
    /// The pack is damaged, incomplete or of another format.
    Pack(String),
}

impl std::fmt::Display for Error {
    fn fmt(&self, f: &mut std::fmt::Formatter) -> std::fmt::Result {
        let (Error::Query(message) | Error::Pack(message)) = self;
        f.write_str(message)
    }
}

fn damaged(name: &str) -> Error {
    Error::Pack(format!("{name} is damaged"))
}

struct Cached {
    bytes: Vec<u8>,
    used: u64,
}

pub struct Engine {
    manifest: Manifest,
    blocks: HashMap<String, Cached>,
    clock: u64,
    budget: usize,
}

impl Engine {
    /// `budget`: how many unpacked bytes stay in memory between searches.
    pub fn open(manifest: &[u8], budget: usize) -> Result<Engine, Error> {
        let manifest: Manifest =
            serde_json::from_slice(manifest).map_err(|e| Error::Pack(format!("manifest.json: {e}")))?;
        check_manifest(&manifest).map_err(|e| Error::Pack(format!("manifest.json: {e}")))?;
        Ok(Engine { manifest, blocks: HashMap::new(), clock: 0, budget })
    }

    pub fn manifest(&self) -> &Manifest {
        &self.manifest
    }

    /// Checks one stored block completely, without keeping it. Installers call this before a pack becomes active.
    pub fn check(&self, name: &str, stored: &[u8]) -> Result<(), Error> {
        let bytes = self.unpack(name, stored)?;
        let sound = match name.as_bytes()[0] {
            b's' => {
                let i: usize = name[1..name.len() - 4].parse().map_err(|_| damaged(name))?;
                let first = self.manifest.first_sentences[i];
                let end = self.manifest.first_sentences.get(i + 1).copied().unwrap_or(self.manifest.sentences);
                block::sentences(&bytes).is_some_and(|s| s.len() == (end - first) as usize)
            }
            b't' => Block::parse(&bytes).is_some_and(|b| b.is_sound(self.manifest.sentences)),
            _ => block::users(&bytes).is_some_and(|authors| authors.iter().all(|a| self.credit(a).is_some())),
        };
        if sound { Ok(()) } else { Err(damaged(name)) }
    }

    pub fn put(&mut self, name: &str, stored: &[u8]) -> Result<(), Error> {
        let bytes = self.unpack(name, stored)?;
        self.blocks.insert(name.into(), Cached { bytes, used: self.clock });
        Ok(())
    }

    /// Forgets every block.
    pub fn clear(&mut self) {
        self.blocks = HashMap::new();
    }

    pub fn cached_bytes(&self) -> usize {
        self.blocks.values().map(|b| b.bytes.len()).sum()
    }

    /// Answers, or names the blocks to `put` before asking again. Each sentence counts once, at its first match.
    pub fn search(&mut self, query: &str, limit: usize, offset: usize) -> Result<Step, Error> {
        let words = pattern(query)?;
        self.clock += 1;

        let files: Vec<Option<String>> =
            words.iter().map(|w| w.as_ref().map(|w| format!("t{}.bin", last(&self.manifest.first_words, |f| f <= w)))).collect();
        if let Some(need) = self.missing(files.iter().flatten().map(String::as_str).chain([USERS])) {
            return Ok(need);
        }
        let found = self.matches(&words, &files)?;

        let page: Vec<(u32, u32)> = found.iter().skip(offset).take(limit.min(MAX_LIMIT)).copied().collect();
        let blocks: Vec<usize> = page.iter().map(|(id, _)| last(&self.manifest.first_sentences, |f| f <= id)).collect();
        let names: Vec<String> = blocks.iter().map(|b| format!("s{b}.bin")).collect();
        if let Some(need) = self.missing(names.iter().map(String::as_str)) {
            return Ok(need);
        }

        let users = block::users(&self.blocks[USERS].bytes).ok_or_else(|| damaged(USERS))?;
        let mut open = HashMap::new();
        let mut hits = vec![];
        for (((number, start), block), name) in page.iter().zip(&blocks).zip(&names) {
            if !open.contains_key(block) {
                open.insert(*block, block::sentences(&self.blocks[name].bytes).ok_or_else(|| damaged(name))?);
            }
            let hit = || {
                let (id, user, text) = open[block].get((number - self.manifest.first_sentences[*block]) as usize)?;
                let found = tokens(text);
                let span = found.get(*start as usize..*start as usize + words.len())?;
                let utf16 = |byte: usize| text[..byte].encode_utf16().count() as u32;
                let (author, profile, license) = self.credit(users.get(*user as usize)?)?;
                Some(Hit {
                    id: *id,
                    author,
                    text: text.to_string(),
                    range: [utf16(span.first()?.start), utf16(span.last()?.end)],
                    source: format!("{}{id}", self.manifest.sentence_url),
                    profile,
                    license,
                })
            };
            hits.push(hit().ok_or_else(|| damaged(name))?);
        }
        let step = Step::Done { total: found.len(), hits, credit: self.manifest.credit.clone() };
        self.trim();
        Ok(step)
    }

    /// `(sentence, first word of the match)`, best sentence first. Only the candidates are kept in memory: every other
    /// word of the phrase is read as a stream and takes candidates away.
    fn matches(&self, words: &[Option<String>], files: &[Option<String>]) -> Result<Vec<(u32, u32)>, Error> {
        // A wildcard at the end stands for a word, so the last real word must have that many words after it.
        let last_word = words.iter().rposition(Option::is_some).unwrap_or(0);
        let trailing = (words.len() - 1 - last_word) as u32;

        let mut lists = vec![];
        for (at, (word, file)) in words.iter().zip(files).enumerate() {
            let (Some(word), Some(file)) = (word, file) else { continue };
            let block = Block::parse(&self.blocks[file].bytes).ok_or_else(|| damaged(file))?;
            let Some(postings) = block.find(word).ok_or_else(|| damaged(file))? else { return Ok(vec![]) };
            lists.push((postings, at as u32, if at == last_word { trailing } else { 0 }, file));
        }
        lists.sort_by_key(|(postings, ..)| postings.len());

        let mut lists = lists.into_iter();
        let mut found: Vec<(u32, u32)> = vec![];
        if let Some((mut postings, at, after, file)) = lists.next() {
            for p in &mut postings {
                if p.at >= at && p.after >= after {
                    found.push((p.sentence, p.at - at));
                }
            }
            if postings.damaged { return Err(damaged(file)) }
        }
        for (mut postings, at, after, file) in lists {
            let mut here = postings.next();
            found.retain(|(sentence, start)| {
                let want = (*sentence, start + at);
                while here.as_ref().is_some_and(|p| (p.sentence, p.at) < want) {
                    here = postings.next();
                }
                here.as_ref().is_some_and(|p| (p.sentence, p.at) == want && p.after >= after)
            });
            if postings.damaged { return Err(damaged(file)) }
        }
        found.dedup_by_key(|(sentence, _)| *sentence);
        Ok(found)
    }

    /// `(name, profile, licence)`. None when the entry does not fit the manifest.
    fn credit(&self, author: &Author) -> Option<(String, Option<String>, Option<License>)> {
        match (author, &self.manifest.author_url) {
            (Author::Name(name), None) => Some((name.clone(), None, None)),
            (Author::Page(name, number, license), Some(url)) => {
                Some((name.clone(), Some(format!("{url}{number}")), Some(self.manifest.licenses.get(*license)?.clone())))
            }
            _ => None,
        }
    }

    fn unpack(&self, name: &str, stored: &[u8]) -> Result<Vec<u8>, Error> {
        let crc = *self.manifest.blocks.get(name).ok_or_else(|| Error::Pack(format!("{name} is not part of the pack")))?;
        gunzip(stored, crc).ok_or_else(|| damaged(name))
    }

    fn missing<'a>(&mut self, names: impl Iterator<Item = &'a str>) -> Option<Step> {
        let mut need: Vec<String> = vec![];
        for name in names {
            match self.blocks.get_mut(name) {
                Some(block) => block.used = self.clock,
                None if need.iter().any(|n| n == name) => {}
                None => need.push(name.into()),
            }
        }
        (!need.is_empty()).then_some(Step::Need { need })
    }

    fn trim(&mut self) {
        while self.cached_bytes() > self.budget {
            let Some(oldest) = self.blocks.iter().min_by_key(|(_, b)| b.used).map(|(k, _)| k.clone()) else { return };
            self.blocks.remove(&oldest);
        }
    }
}

/// The words of a query. None is a wildcard: a `*` that stands alone between spaces.
fn pattern(query: &str) -> Result<Vec<Option<String>>, Error> {
    if query.len() > MAX_QUERY_BYTES {
        return Err(Error::Query("The phrase is too long.".into()));
    }
    let mut words = vec![];
    for part in query.split_whitespace() {
        let found = tokens(part);
        if found.is_empty() && part.contains('*') { words.push(None) }
        words.extend(found.into_iter().map(|t| Some(t.word)));
    }
    if !words.iter().any(Option::is_some) {
        return Err(Error::Query("Type at least one word.".into()));
    }
    if words.len() > MAX_WORDS {
        return Err(Error::Query(format!("Use at most {MAX_WORDS} words.")));
    }
    if words.iter().rev().take_while(|w| w.is_none()).count() > MAX_TRAILING_WILDCARDS {
        return Err(Error::Query(format!("Use at most {MAX_TRAILING_WILDCARDS} wildcards at the end.")));
    }
    Ok(words)
}

fn check_manifest(m: &Manifest) -> Result<(), String> {
    if m.format != FORMAT {
        return Err(format!("format {} is not supported", m.format));
    }
    let name = |s: &str| !s.is_empty() && s.bytes().all(|b| b.is_ascii_lowercase() || b.is_ascii_digit() || b == b'-');
    if !name(&m.id) || !name(&m.version) {
        return Err("the id or the version is not a valid folder name".into());
    }
    if m.author_url.is_some() == m.licenses.is_empty() {
        return Err("authorUrl and licenses belong together".into());
    }
    let licenses = m.licenses.iter().chain([&m.credit.license]).map(|l| &l.license_url);
    if ![&m.sentence_url].into_iter().chain(&m.author_url).chain(licenses).all(|url| url.starts_with("https://")) {
        return Err("a link does not start with https://".into());
    }
    let ascending = |v: &[u32]| v.first() == Some(&0) && v.windows(2).all(|w| w[0] < w[1]);
    if !ascending(&m.first_sentences) || m.first_sentences.last() >= Some(&m.sentences) {
        return Err("the sentence blocks are not in order".into());
    }
    if m.first_words.is_empty() || !m.first_words.windows(2).all(|w| w[0] < w[1]) {
        return Err("the word blocks are not in order".into());
    }
    let expected = m.first_sentences.len() + m.first_words.len() + 1;
    let all = (0..m.first_sentences.len()).map(|i| format!("s{i}.bin"))
        .chain((0..m.first_words.len()).map(|i| format!("t{i}.bin")))
        .chain([USERS.into()]);
    if m.blocks.len() != expected || !all.into_iter().all(|n: String| m.blocks.contains_key(&n)) {
        return Err("the list of blocks is not complete".into());
    }
    Ok(())
}

/// Index of the last item that passes, in a list where all passing items come first.
fn last<T>(sorted: &[T], passes: impl Fn(&T) -> bool) -> usize {
    sorted.partition_point(passes).saturating_sub(1)
}
