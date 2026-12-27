//! Turns the Tatoeba export, or sentences from Workplace Stack Exchange, into a phrase pack. The same input always gives the same bytes.

use phrase_core::{Author, Credit, Engine, FORMAT, License, Manifest, crc32, gzip_header, posting, tokens};
use std::collections::{BTreeMap, HashMap, HashSet};

/// Unpacked size at which a new block starts. Small, because mobile Obsidian copies every file several times.
pub const BLOCK: usize = 256 * 1024;
const BLOCKED_TATOEBA: &str = include_str!("../blocked-tatoeba.txt");
const BLOCKED_WORKPLACE: &str = include_str!("../blocked-workplace.txt");
/// The licences of Stack Exchange posts since April 2011. An older post would need another line here.
const WORKPLACE_LICENSES: [(&str, &str); 2] = [
    ("CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/"),
    ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"),
];
/// The level "native speaker" in the export of the languages that people speak.
const NATIVE: &str = "5";
/// How the export writes an empty field.
const EMPTY: &str = "\\N";

pub struct Pack {
    pub manifest: Manifest,
    /// The blocks and, last, manifest.json.
    pub files: Vec<(String, Vec<u8>)>,
}

struct Row<'a> {
    /// Sorted by these: how good an example it is, then the author's first sentence, second sentence and so on, so
    /// that one busy author does not fill the first page.
    score: usize,
    turn: usize,
    id: u32,
    author: Author,
    text: &'a str,
    words: Vec<String>,
}

/// `sentences` is `eng_sentences_detailed.tsv` and `speakers` is `eng_user_languages.tsv`.
pub fn build_tatoeba(sentences: &str, speakers: &str, version: &str, block: usize) -> Result<Pack, String> {
    let license = License {
        license: "CC BY 2.0 FR".into(),
        license_url: "https://creativecommons.org/licenses/by/2.0/fr/deed.en".into(),
    };
    let source = Source {
        id: "tatoeba-en",
        name: "Tatoeba (English)",
        attribution: "Sentences from Tatoeba, by the authors named beside them. Selected, reordered and indexed.",
        license,
        sentence_url: "https://tatoeba.org/en/sentences/show/",
        author_url: None,
        licenses: vec![],
    };
    write(source, rank(tatoeba(sentences, speakers)), version, block)
}

/// `posts` comes from `tools/phrases/workplace.py`. `known` has the words of every sentence that the Tatoeba pack has,
/// joined by spaces: those stay out, so that no sentence shows up twice with both packs installed.
pub fn build_workplace(posts: &str, known: &HashSet<String>, version: &str, block: usize) -> Result<Pack, String> {
    let license = License {
        license: "CC BY-SA 3.0 or 4.0, as marked on each sentence".into(),
        license_url: "https://stackoverflow.com/help/licensing".into(),
    };
    let source = Source {
        id: "workplace-se",
        name: "Workplace Stack Exchange",
        attribution: "Sentences from Workplace Stack Exchange, by the authors named beside them. Selected, reordered and indexed.",
        license,
        sentence_url: "https://workplace.stackexchange.com/a/",
        author_url: Some("https://workplace.stackexchange.com/users/".into()),
        licenses: WORKPLACE_LICENSES.map(|(name, url)| License { license: name.into(), license_url: url.into() }).into(),
    };
    let mut rows = workplace(posts)?;
    rows.retain(|r| !known.contains(&r.words.join(" ")));
    write(source, rank(rows), version, block)
}

/// What the manifest says about a source.
struct Source {
    id: &'static str,
    name: &'static str,
    attribution: &'static str,
    license: License,
    sentence_url: &'static str,
    author_url: Option<String>,
    licenses: Vec<License>,
}

fn write(source: Source, rows: Vec<Row>, version: &str, block: usize) -> Result<Pack, String> {
    if rows.is_empty() {
        return Err("no sentence was selected; are these the right files?".into());
    }
    let mut blocks = BTreeMap::new();
    let mut files = vec![];
    let mut store = |name: String, bytes: &[u8]| {
        blocks.insert(name.clone(), crc32(bytes));
        files.push((name, gzip(bytes)));
    };

    let (mut users, mut user_numbers): (Vec<&Author>, HashMap<&Author, usize>) = (vec![], HashMap::new());
    let mut index: BTreeMap<&str, (u32, Vec<u8>)> = BTreeMap::new();
    let (mut first_sentences, mut open, mut size) = (vec![], vec![], 0);
    for (number, row) in rows.iter().enumerate() {
        let user = *user_numbers.entry(&row.author).or_insert_with(|| {
            users.push(&row.author);
            users.len() - 1
        });
        if open.is_empty() {
            first_sentences.push(number as u32);
        }
        open.push((row.id, user, row.text));
        size += row.text.len() + 16;
        if size > block || number + 1 == rows.len() {
            store(format!("s{}.bin", first_sentences.len() - 1), &json(&open)?);
            open.clear();
            size = 0;
        }
        for (at, word) in row.words.iter().enumerate() {
            let (before, postings) = index.entry(word).or_default();
            posting(postings, number as u32 - *before, at, row.words.len());
            *before = number as u32;
        }
    }

    let (mut first_words, mut head, mut body): (Vec<String>, Vec<(&str, usize, usize)>, Vec<u8>) = (vec![], vec![], vec![]);
    let mut close = |number: usize, head: &mut Vec<(&str, usize, usize)>, body: &mut Vec<u8>| -> Result<(), String> {
        let words = json(head)?;
        let mut bytes = (words.len() as u32).to_le_bytes().to_vec();
        bytes.extend(words);
        bytes.append(body);
        head.clear();
        store(format!("t{number}.bin"), &bytes);
        Ok(())
    };
    for (word, (_, postings)) in &index {
        if !head.is_empty() && body.len() + postings.len() > block {
            close(first_words.len() - 1, &mut head, &mut body)?;
        }
        if head.is_empty() {
            first_words.push(word.to_string());
        }
        head.push((word, body.len(), postings.len()));
        body.extend(postings);
    }
    close(first_words.len() - 1, &mut head, &mut body)?;
    store("users.bin".into(), &json(&users)?);

    let manifest = Manifest {
        format: FORMAT,
        id: source.id.into(),
        name: source.name.into(),
        version: version.into(),
        credit: Credit { attribution: source.attribution.into(), license: source.license },
        sentence_url: source.sentence_url.into(),
        author_url: source.author_url,
        licenses: source.licenses,
        sentences: rows.len() as u32,
        bytes: files.iter().map(|(_, b)| b.len() as u64).sum(),
        blocks,
        first_sentences,
        first_words,
    };
    files.push(("manifest.json".into(), json(&manifest)?));
    let pack = Pack { manifest, files };
    pack.check()?;
    Ok(pack)
}

impl Pack {
    /// Reads the finished pack the way every consumer does before it uses one.
    fn check(&self) -> Result<(), String> {
        let Some(((_, manifest), blocks)) = self.files.split_last() else { return Err("the pack is empty".into()) };
        let engine = Engine::open(manifest, 0).map_err(|e| e.to_string())?;
        blocks.iter().try_for_each(|(name, bytes)| engine.check(name, bytes)).map_err(|e| e.to_string())
    }
}

/// Sentences that a self-declared native speaker owns.
fn tatoeba<'a>(sentences: &'a str, speakers: &str) -> Vec<Row<'a>> {
    let native: HashSet<&str> = speakers
        .lines()
        .filter_map(|line| {
            let mut fields = line.split('\t').skip(1);
            (fields.next()? == NATIVE).then(|| fields.next())?
        })
        .filter(|name| !name.is_empty() && *name != EMPTY)
        .collect();
    let blocked = numbers(BLOCKED_TATOEBA);
    let mut rows = vec![];
    for line in sentences.lines() {
        let mut fields = line.split('\t');
        let (Some(id), Some("eng"), Some(text), Some(author)) = (fields.next(), fields.next(), fields.next(), fields.next())
        else { continue };
        let Ok(id) = id.parse() else { continue };
        // A sentence without an owner has nobody to credit.
        if !native.contains(author) || blocked.contains(&id) {
            continue;
        }
        rows.push(row(id, text, Author::Name(author.into())));
    }
    rows
}

/// Each line has the number of the post, the sentence, the name and the number of its author, and its licence.
fn workplace(posts: &str) -> Result<Vec<Row<'_>>, String> {
    let blocked = numbers(BLOCKED_WORKPLACE);
    let mut rows = vec![];
    for line in posts.lines() {
        let parse = || {
            let [id, text, name, number, license] = line.split('\t').collect::<Vec<_>>().try_into().ok()?;
            let license = WORKPLACE_LICENSES.iter().position(|(known, _)| *known == license)?;
            Some((id.parse().ok()?, text, Author::Page(name.into(), number.parse().ok()?, license)))
        };
        let (id, text, author) = parse().ok_or_else(|| format!("this line cannot be credited: {line}"))?;
        if !blocked.contains(&id) {
            rows.push(row(id, text, author));
        }
    }
    Ok(rows)
}

fn numbers(blocked: &str) -> HashSet<u32> {
    blocked.lines().filter_map(|line| line.split(' ').next()?.parse().ok()).collect()
}

fn row(id: u32, text: &str, author: Author) -> Row<'_> {
    let words: Vec<String> = tokens(text).into_iter().map(|t| t.word).collect();
    Row { score: score(&words), turn: 0, id, author, text, words }
}

/// Without repeats, best examples first. Of two sentences with the same words, the first one stays.
fn rank(mut rows: Vec<Row>) -> Vec<Row> {
    let mut seen = HashSet::new();
    rows.retain(|r| !r.words.is_empty() && seen.insert(r.words.join(" ")));
    // Sentences of one post have the same number and stay in the order of the post.
    rows.sort_by_key(|r| (r.score, r.id));
    let mut turns: HashMap<(usize, (String, u32)), usize> = HashMap::new();
    for row in &mut rows {
        // The same person, whatever the licence.
        let person = match &row.author {
            Author::Name(name) => (name.clone(), 0),
            Author::Page(_, number, _) => (String::new(), *number),
        };
        let turn = turns.entry((row.score, person)).or_default();
        row.turn = *turn;
        *turn += 1;
    }
    rows.sort_by_key(|r| (r.score, r.turn, r.id));
    rows
}

/// 0 is best: 6 to 22 words, and not about Tom or Mary, who are in a quarter of all sentences.
fn score(words: &[String]) -> usize {
    let length = match words.len() {
        n @ 0..6 => 6 - n,
        6..=22 => 0,
        n => n - 22,
    };
    length + if words.iter().any(|w| w == "tom" || w == "mary") { 2 } else { 0 }
}

fn gzip(bytes: &[u8]) -> Vec<u8> {
    let mut out = gzip_header().to_vec();
    out.extend(miniz_oxide::deflate::compress_to_vec(bytes, 9));
    out.extend(crc32(bytes).to_le_bytes());
    out.extend((bytes.len() as u32).to_le_bytes());
    out
}

fn json(value: &impl serde::Serialize) -> Result<Vec<u8>, String> {
    serde_json::to_vec(value).map_err(|e| e.to_string())
}
