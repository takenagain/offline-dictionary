//! phrase-build tatoeba <eng_sentences_detailed.tsv> <eng_user_languages.tsv> <version> <new folder>
//! phrase-build workplace <posts.tsv> <folder of the Tatoeba pack> <version> <new folder>

use phrase_core::{Engine, gunzip, sentences, tokens};
use std::{collections::HashSet, env, fs, path::Path, process::ExitCode};

const USAGE: &str = "usage: phrase-build tatoeba <eng_sentences_detailed.tsv> <eng_user_languages.tsv> <version> <new folder>
       phrase-build workplace <posts.tsv> <folder of the Tatoeba pack> <version> <new folder>";

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    let [source, input, second, version, out] = args.as_slice() else { return Err(USAGE.into()) };
    let read = |path: &String| fs::read_to_string(path).map_err(|e| format!("{path}: {e}"));
    let pack = match source.as_str() {
        "tatoeba" => phrase_build::build_tatoeba(&read(input)?, &read(second)?, version, phrase_build::BLOCK)?,
        "workplace" => phrase_build::build_workplace(&read(input)?, &known(Path::new(second))?, version, phrase_build::BLOCK)?,
        _ => return Err(USAGE.into()),
    };
    fs::create_dir(out).map_err(|e| format!("{out}: {e}"))?;
    for (name, bytes) in &pack.files {
        fs::write(Path::new(out).join(name), bytes).map_err(|e| format!("{name}: {e}"))?;
    }
    let m = &pack.manifest;
    println!("{} {}: {} sentences, {} blocks, {:.1} MB", m.id, m.version, m.sentences, m.blocks.len(), m.bytes as f64 / 1e6);
    Ok(())
}

/// The words of every sentence in a pack.
fn known(folder: &Path) -> Result<HashSet<String>, String> {
    let read = |name: &str| fs::read(folder.join(name)).map_err(|e| format!("{name}: {e}"));
    let engine = Engine::open(&read("manifest.json")?, 0).map_err(|e| e.to_string())?;
    let mut known = HashSet::new();
    for (name, crc) in engine.manifest().blocks.iter().filter(|(name, _)| name.starts_with('s')) {
        let rows = gunzip(&read(name)?, *crc).and_then(|bytes| sentences(&bytes)).ok_or_else(|| format!("{name} is damaged"))?;
        known.extend(rows.iter().map(|(.., text)| tokens(text).into_iter().map(|t| t.word).collect::<Vec<_>>().join(" ")));
    }
    Ok(known)
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(message) => {
            eprintln!("{message}");
            ExitCode::FAILURE
        }
    }
}
