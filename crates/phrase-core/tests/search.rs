use phrase_core::{Engine, Error, Hit, Step};
use std::collections::HashMap;

const SPEAKERS: &str = "eng\t5\tann\t\neng\t5\tbob\t\neng\t4\tlearner\t\neng\t5\t\\N\t\n";
const SENTENCES: &str = "\
1\teng\tEnjoy your time off.\tann\t\\N\t\\N
2\teng\tDid you enjoy your time off?\tann\t\\N\t\\N
3\teng\tI hope that they enjoy your.\tbob\t\\N\t\\N
4\teng\tThey said \u{201c}don\u{2019}t worry\u{201d} \u{1f600} to the caf\u{e9} owner.\tbob\t\\N\t\\N
5\teng\tNo one owns enjoy your time off.\t\\N\t\\N\t\\N
6\teng\tA learner wrote enjoy your time off.\tlearner\t\\N\t\\N
7\teng\tenjoy YOUR time off!\tbob\t\\N\t\\N
8\teng\tI know that that is what that means.\tann\t\\N\t\\N
9\teng\tPlease enjoy your long and quiet holiday by the sea.\tann\t\\N\t\\N
";

struct Rig {
    engine: Engine,
    files: HashMap<String, Vec<u8>>,
}

fn rig(block: usize) -> Rig {
    let pack = phrase_build::build_tatoeba(SENTENCES, SPEAKERS, "2026-12-26", block).unwrap();
    let files: HashMap<_, _> = pack.files.into_iter().collect();
    Rig { engine: Engine::open(&files["manifest.json"], 0).unwrap(), files }
}

impl Rig {
    fn page(&mut self, query: &str, limit: usize, offset: usize) -> Result<(usize, Vec<Hit>), Error> {
        for _ in 0..4 {
            match self.engine.search(query, limit, offset)? {
                Step::Need { need } => need.iter().try_for_each(|n| self.engine.put(n, &self.files[n]))?,
                Step::Done { total, hits, .. } => return Ok((total, hits)),
            }
        }
        panic!("{query} never got an answer");
    }

    fn ids(&mut self, query: &str) -> Vec<u32> {
        let (total, hits) = self.page(query, 50, 0).unwrap();
        assert_eq!(total, hits.len());
        let mut ids: Vec<u32> = hits.iter().map(|h| h.id).collect();
        ids.sort();
        ids
    }

    fn marked(&mut self, query: &str) -> Vec<String> {
        let (_, hits) = self.page(query, 50, 0).unwrap();
        hits.iter()
            .map(|h| {
                let units: Vec<u16> = h.text.encode_utf16().collect();
                String::from_utf16(&units[h.range[0] as usize..h.range[1] as usize]).unwrap()
            })
            .collect()
    }
}

#[test]
fn finds_a_phrase_whatever_its_case_and_punctuation() {
    // Small blocks too, so a phrase needs several of them.
    for block in [1, 200, 1 << 20] {
        let mut rig = rig(block);
        assert_eq!(rig.ids("enjoy your time off"), [1, 2]);
        assert_eq!(rig.ids("  ENJOY, your time-off! "), [1, 2]);
        assert_eq!(rig.ids("off time"), [0; 0]);
        assert_eq!(rig.ids("zebra"), [0; 0]);
    }
}

#[test]
fn leaves_out_repeats_learners_and_sentences_without_an_owner() {
    assert_eq!(rig(1 << 20).ids("your"), [1, 2, 3, 9]);
}

#[test]
fn a_wildcard_stands_for_exactly_one_word() {
    let mut rig = rig(200);
    assert_eq!(rig.ids("enjoy * time"), [1, 2]);
    assert_eq!(rig.ids("* enjoy your"), [2, 3, 9]);
    // Sentence 3 ends with "enjoy your", so there is no word for the wildcard.
    assert_eq!(rig.ids("enjoy your *"), [1, 2, 9]);
    assert_eq!(rig.ids("enjoy your * *"), [1, 2, 9]);
    assert_eq!(rig.ids("enjoy your * * *"), [9]);
    assert_eq!(rig.ids("off *"), [0; 0]);
    assert_eq!(rig.marked("quiet * by *"), ["quiet holiday by the"]);
}

#[test]
fn repeated_words_match_once_per_sentence_at_the_first_place() {
    let mut rig = rig(200);
    assert_eq!(rig.ids("that"), [3, 8]);
    assert_eq!(rig.marked("that that"), ["that that"]);
    assert_eq!(rig.marked("that means"), ["that means"]);
}

#[test]
fn marks_the_match_in_utf16_and_accepts_every_apostrophe_and_accent() {
    let mut rig = rig(200);
    for query in ["don't worry", "don\u{2019}t worry", "DON\u{02bc}T WORRY"] {
        assert_eq!(rig.marked(query), ["don\u{2019}t worry"]);
    }
    // The accent as a separate character, as macOS and PDF files give it.
    assert_eq!(rig.marked("cafe\u{301} owner"), ["caf\u{e9} owner"]);
    assert_eq!(rig.ids("cafe"), [0; 0]);
    let word = |text: &str| phrase_core::tokens(text)[0].word.clone();
    assert_eq!(word("Zu\u{308}rich"), "z\u{fc}rich");
    assert_eq!(word("CAFE\u{301}'S"), "caf\u{e9}'s");
    // No such letter in the table: the word still stays whole.
    assert_eq!(word("q\u{301}x"), "q\u{301}x");
}

#[test]
fn gives_author_source_and_licence() {
    let mut rig = rig(200);
    let (_, hits) = rig.page("time off", 1, 0).unwrap();
    assert_eq!((hits[0].author.as_str(), hits[0].source.as_str()), ("ann", "https://tatoeba.org/en/sentences/show/2"));
    let credit = &rig.engine.manifest().credit;
    assert_eq!(credit.license.license, "CC BY 2.0 FR");
    assert!(credit.license.license_url.starts_with("https://creativecommons.org/licenses/by/2.0/fr/"));
}

#[test]
fn pages_are_bounded_and_follow_each_other() {
    let many: String = (0..120).map(|i| format!("{i}\teng\tThis is example number {i} of many.\tann\t\\N\t\\N\n")).collect();
    let pack = phrase_build::build_tatoeba(&many, SPEAKERS, "2026-12-26", 500).unwrap();
    let files: HashMap<_, _> = pack.files.into_iter().collect();
    let mut rig = Rig { engine: Engine::open(&files["manifest.json"], 0).unwrap(), files };
    let mut seen = vec![];
    for offset in [0, 50, 100] {
        let (total, hits) = rig.page("example number", usize::MAX, offset).unwrap();
        assert_eq!(total, 120);
        assert!(hits.len() <= 50);
        seen.extend(hits.into_iter().map(|h| h.id));
    }
    seen.sort();
    assert_eq!(seen, (0..120).collect::<Vec<_>>());
    assert_eq!(rig.page("example number", 10, usize::MAX).unwrap(), (120, vec![]));
}

#[test]
fn the_first_page_is_not_all_by_one_author() {
    let busy: String = (0..20).map(|i| format!("{i}\teng\tHere is my sentence number {i} again.\tann\t\\N\t\\N\n")).collect();
    let pack = phrase_build::build_tatoeba(&(busy + "99\teng\tHere is my sentence number one only.\tbob\t\\N\t\\N\n"), SPEAKERS, "1", 500).unwrap();
    let files: HashMap<_, _> = pack.files.into_iter().collect();
    let mut rig = Rig { engine: Engine::open(&files["manifest.json"], 0).unwrap(), files };
    let (_, hits) = rig.page("sentence number", 2, 0).unwrap();
    assert_eq!(hits.iter().map(|h| h.author.as_str()).collect::<Vec<_>>(), ["ann", "bob"]);
}

#[test]
fn refuses_a_question_that_is_empty_or_too_large() {
    let mut rig = rig(200);
    let long = "a".repeat(201);
    let many = "a ".repeat(13);
    for query in ["", "  ", "*", "* *", "?!", &long, &many, "off * * * *"] {
        assert!(matches!(rig.page(query, 10, 0), Err(Error::Query(_))), "{query:?}");
    }
}

#[test]
fn refuses_damaged_and_foreign_blocks_and_still_answers() {
    let mut rig = rig(200);
    let other = phrase_build::build_tatoeba(&SENTENCES.replace("quiet", "noisy"), SPEAKERS, "2027-01-02", 200).unwrap();
    let other: HashMap<_, _> = other.files.into_iter().collect();
    let names: Vec<String> = rig.engine.manifest().blocks.keys().cloned().collect();
    let mut foreign = 0;
    for name in &names {
        let good = rig.files[name].clone();
        rig.engine.check(name, &good).unwrap();
        let mut flipped = good.clone();
        flipped[good.len() / 2] ^= 1;
        for bad in [&good[..good.len() - 9], &flipped, &[]] {
            assert!(matches!(rig.engine.check(name, bad), Err(Error::Pack(_))), "{name}");
            assert!(matches!(rig.engine.put(name, bad), Err(Error::Pack(_))), "{name}");
        }
        // Sound in itself, but from another version of the pack, as a half-finished sync leaves it.
        if other.get(name).is_some_and(|b| *b != good) {
            foreign += 1;
            assert!(rig.engine.put(name, &other[name]).is_err(), "{name}");
        }
    }
    assert!(foreign > 0);
    assert!(rig.engine.put("../../notes.md", b"x").is_err());
    assert_eq!(rig.ids("enjoy your time off"), [1, 2]);
}

#[test]
fn refuses_a_manifest_that_does_not_add_up() {
    let good = String::from_utf8(rig(200).files["manifest.json"].clone()).unwrap();
    assert!(Engine::open(good.as_bytes(), 0).is_ok());
    for (from, to) in [
        ("\"format\":1", "\"format\":2"),
        ("\"id\":\"tatoeba-en\"", "\"id\":\"../x\""),
        ("\"version\":\"2026-12-26\"", "\"version\":\"\""),
        ("https://tatoeba.org", "javascript:alert"),
        ("\"s0.bin\"", "\"../s0.bin\""),
        ("\"firstSentences\":[0", "\"firstSentences\":[1"),
        ("\"sentences\":6", "\"sentences\":0"),
    ] {
        let bad = good.replace(from, to);
        assert_ne!(bad, good, "{from}");
        assert!(matches!(Engine::open(bad.as_bytes(), 0), Err(Error::Pack(_))), "{to}");
    }
    assert!(Engine::open(b"{", 0).is_err());
}

#[test]
fn forgets_blocks_beyond_the_budget() {
    let mut rig = rig(200);
    rig.ids("enjoy your time off");
    assert_eq!(rig.engine.cached_bytes(), 0);
}

#[test]
fn the_same_input_gives_the_same_pack() {
    let build = || phrase_build::build_tatoeba(SENTENCES, SPEAKERS, "2026-12-26", 200).unwrap().files;
    assert!(build() == build());
}

const POSTS: &str = "\
7\tCan I enjoy my time off before the project ends?\tCat\t70\tCC BY-SA 3.0
7\tMy manager says that nobody may take time off now.\tCat\t70\tCC BY-SA 3.0
9\tYou should ask for time off in writing next week.\tCat\t70\tCC BY-SA 4.0
12\tPlease enjoy your long and quiet holiday by the sea!\tDan\t80\tCC BY-SA 4.0
15\tMy manager says that nobody may take time off, now.\tDan\t80\tCC BY-SA 4.0
";

#[test]
fn a_pack_with_author_pages_credits_each_sentence_on_its_own() {
    let known = ["please enjoy your long and quiet holiday by the sea".to_string()].into();
    let pack = phrase_build::build_workplace(POSTS, &known, "2024-04-06", 200).unwrap();
    // One sentence is in the other pack already, and one has the same words as another.
    assert_eq!(pack.manifest.sentences, 3);
    let files: HashMap<_, _> = pack.files.into_iter().collect();
    let mut rig = Rig { engine: Engine::open(&files["manifest.json"], 0).unwrap(), files };
    let (total, hits) = rig.page("time off", 10, 0).unwrap();
    let credits: Vec<_> = hits.iter().map(|h| (h.source.as_str(), h.license.as_ref().unwrap().license_url.as_str())).collect();
    let (three, four) = ("https://creativecommons.org/licenses/by-sa/3.0/", "https://creativecommons.org/licenses/by-sa/4.0/");
    let post = |n| format!("https://workplace.stackexchange.com/a/{n}");
    assert_eq!((total, credits), (3, vec![(post(7).as_str(), three), (post(7).as_str(), three), (post(9).as_str(), four)]));
    assert!(hits.iter().all(|h| h.author == "Cat" && h.profile.as_deref() == Some("https://workplace.stackexchange.com/users/70")));

    // An author entry must fit the manifest: a licence that it lists, and a page only when there is an address for it.
    let text = String::from_utf8(rig.files["manifest.json"].clone()).unwrap();
    for (from, to) in [
        ("\"authorUrl\":\"https://workplace.stackexchange.com/users/\",", ""),
        ("https://workplace.stackexchange.com/users/", "javascript:"),
        ("https://creativecommons.org/licenses/by-sa/4.0/", "http://example.com/"),
    ] {
        assert_ne!(text.replace(from, to), text);
        assert!(Engine::open(text.replace(from, to).as_bytes(), 0).is_err(), "{to}");
    }
    let one_license = text.replace(",{\"license\":\"CC BY-SA 4.0\",\"licenseUrl\":\"https://creativecommons.org/licenses/by-sa/4.0/\"}", "");
    assert_ne!(one_license, text);
    assert!(Engine::open(one_license.as_bytes(), 0).unwrap().check("users.bin", &rig.files["users.bin"]).is_err());
}

#[test]
fn a_post_without_a_known_licence_stops_the_build() {
    let posts = POSTS.replace("CC BY-SA 3.0", "CC BY-SA 2.5");
    assert!(phrase_build::build_workplace(&posts, &[].into(), "2024-04-06", 200).is_err());
}
