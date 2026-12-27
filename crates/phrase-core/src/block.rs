//! The stored blocks. Each is one gzip member. See docs/phrase-pack-format.md.

use serde::{Deserialize, Serialize};

/// No honest block is larger than this when unpacked. Stops a damaged or hostile file from filling memory.
const MAX_BLOCK: usize = 8 << 20;

/// The builder writes this plain header, without a name, a time or other extras.
pub fn gzip_header() -> [u8; 10] {
    [0x1f, 0x8b, 8, 0, 0, 0, 0, 0, 2, 255]
}

/// Unpacks a block whose content has this CRC-32.
pub fn gunzip(stored: &[u8], crc: u32) -> Option<Vec<u8>> {
    if stored.len() < 18 || stored[..10] != gzip_header() {
        return None;
    }
    let (body, tail) = stored[10..].split_at(stored.len() - 18);
    let out = miniz_oxide::inflate::decompress_to_vec_with_limit(body, MAX_BLOCK).ok()?;
    let size = u32::from_le_bytes(tail[4..].try_into().ok()?) as usize;
    (size == out.len() && crc32(&out) == crc).then_some(out)
}

pub fn crc32(bytes: &[u8]) -> u32 {
    let table: [u32; 256] =
        std::array::from_fn(|i| (0..8).fold(i as u32, |c, _| if c & 1 == 1 { 0xedb8_8320 ^ (c >> 1) } else { c >> 1 }));
    !bytes.iter().fold(!0, |c, b| table[(c as u8 ^ b) as usize] ^ (c >> 8))
}

/// `(id at the source, number of the author, text)`
pub fn sentences(bytes: &[u8]) -> Option<Vec<(u32, u32, String)>> {
    serde_json::from_slice(bytes).ok()
}

/// An author of `users.bin`.
#[derive(Serialize, Deserialize, Clone, Debug, PartialEq, Eq, Hash)]
#[serde(untagged)]
pub enum Author {
    Name(String),
    /// Name, number of the author's page, and place of the licence in `licenses`. An author whose sentences have two
    /// licences has two entries.
    Page(String, u32, usize),
}

pub fn users(bytes: &[u8]) -> Option<Vec<Author>> {
    serde_json::from_slice(bytes).ok()
}

/// A block of the word index: a list of words, then the postings of each.
pub struct Block<'a> {
    words: Vec<(String, usize, usize)>,
    postings: &'a [u8],
}

impl<'a> Block<'a> {
    pub fn parse(bytes: &'a [u8]) -> Option<Block<'a>> {
        let head = u32::from_le_bytes(bytes.get(..4)?.try_into().ok()?) as usize;
        let (words, postings) = bytes[4..].split_at_checked(head)?;
        Some(Block { words: serde_json::from_slice(words).ok()?, postings })
    }

    /// None when the block is damaged, `Some(None)` when the word is not in it.
    pub fn find(&self, word: &str) -> Option<Option<Postings<'a>>> {
        let Ok(i) = self.words.binary_search_by(|x| x.0.as_str().cmp(word)) else { return Some(None) };
        let (_, start, length) = self.words[i];
        let bytes = self.postings.get(start..start.checked_add(length)?)?;
        Some(Some(Postings { bytes: bytes.iter(), sentence: 0, damaged: false }))
    }

    /// Reads every posting once: in range, in order, and in words that are in order.
    pub fn is_sound(&self, sentences: u32) -> bool {
        self.words.windows(2).all(|w| w[0].0 < w[1].0)
            && self.words.iter().all(|(word, ..)| {
                let Some(Some(mut postings)) = self.find(word) else { return false };
                let mut before = None;
                let ordered = postings.by_ref().all(|p| {
                    let ok = p.sentence < sentences && before < Some((p.sentence, p.at));
                    before = Some((p.sentence, p.at));
                    ok
                });
                ordered && !postings.damaged && before.is_some()
            })
    }
}

/// One place where a word stands.
pub struct Posting {
    pub sentence: u32,
    /// Position in the sentence, counted in words from 0.
    pub at: u32,
    /// Words that follow in the sentence, counted up to `MAX_TRAILING_WILDCARDS`.
    pub after: u32,
}

/// In order of sentence and position.
pub struct Postings<'a> {
    bytes: std::slice::Iter<'a, u8>,
    sentence: u32,
    /// Set when the bytes end or overflow in the middle of a posting.
    pub damaged: bool,
}

impl Postings<'_> {
    /// Stored size, which is a good enough measure of how common the word is.
    pub fn len(&self) -> usize {
        self.bytes.len()
    }

    pub fn is_empty(&self) -> bool {
        self.len() == 0
    }

    fn read(&mut self) -> Option<Posting> {
        self.sentence = self.sentence.checked_add(read_varint(&mut self.bytes)?)?;
        let place = read_varint(&mut self.bytes)?;
        Some(Posting { sentence: self.sentence, at: place >> 2, after: place & 3 })
    }
}

impl Iterator for Postings<'_> {
    type Item = Posting;
    fn next(&mut self) -> Option<Posting> {
        if self.damaged || self.is_empty() {
            return None;
        }
        let posting = self.read();
        self.damaged = posting.is_none();
        posting
    }
}

/// Writes the posting of word `at` in a sentence of `words` words. `distance` is how far this sentence is from the
/// sentence of the posting before it.
pub fn posting(out: &mut Vec<u8>, distance: u32, at: usize, words: usize) {
    let after = (words - 1 - at).min(crate::MAX_TRAILING_WILDCARDS);
    varint(out, distance);
    varint(out, (at << 2 | after) as u32);
}

fn varint(out: &mut Vec<u8>, mut n: u32) {
    while n > 127 {
        out.push(n as u8 | 128);
        n >>= 7;
    }
    out.push(n as u8);
}

fn read_varint(bytes: &mut std::slice::Iter<u8>) -> Option<u32> {
    let mut n = 0u32;
    for shift in (0..35).step_by(7) {
        let byte = *bytes.next()? as u32;
        n |= (byte & 127) << shift;
        if byte < 128 {
            return Some(n);
        }
    }
    None
}
