//! phrase-build <eng_sentences_detailed.tsv> <eng_user_languages.tsv> <version> <new folder>

use std::{env, fs, path::Path, process::ExitCode};

fn run() -> Result<(), String> {
    let args: Vec<String> = env::args().skip(1).collect();
    let [sentences, speakers, version, out] = args.as_slice() else {
        return Err("usage: phrase-build <eng_sentences_detailed.tsv> <eng_user_languages.tsv> <version> <new folder>".into());
    };
    let read = |path: &String| fs::read_to_string(path).map_err(|e| format!("{path}: {e}"));
    let pack = phrase_build::build(&read(sentences)?, &read(speakers)?, version, phrase_build::BLOCK)?;
    fs::create_dir(out).map_err(|e| format!("{out}: {e}"))?;
    for (name, bytes) in &pack.files {
        fs::write(Path::new(out).join(name), bytes).map_err(|e| format!("{name}: {e}"))?;
    }
    let m = &pack.manifest;
    println!("{} {}: {} sentences, {} blocks, {:.1} MB", m.id, m.version, m.sentences, m.blocks.len(), m.bytes as f64 / 1e6);
    Ok(())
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
