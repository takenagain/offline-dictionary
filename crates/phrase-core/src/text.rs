pub struct Token {
    /// Lower case, with a straight apostrophe and one code point per accented Latin letter.
    pub word: String,
    /// Byte offsets in the text.
    pub start: usize,
    pub end: usize,
}

/// An accent as a separate character, the letters it goes on, and the same letters with it. macOS and PDF files give
/// accents this way. Complete for one accent on a-z; the full Unicode tables would double the size of the WASM file.
const ACCENTS: [(char, &str, &str); 15] = [
    ('\u{300}', "aeinouwy", "àèìǹòùẁỳ"),
    ('\u{301}', "acegiklmnoprsuwyz", "áćéǵíḱĺḿńóṕŕśúẃýź"),
    ('\u{302}', "aceghijosuwyz", "âĉêĝĥîĵôŝûŵŷẑ"),
    ('\u{303}', "aeinouvy", "ãẽĩñõũṽỹ"),
    ('\u{304}', "aegiouy", "āēḡīōūȳ"),
    ('\u{306}', "aegiou", "ăĕğĭŏŭ"),
    ('\u{307}', "abcdefghmnoprstwxyz", "ȧḃċḋėḟġḣṁṅȯṗṙṡṫẇẋẏż"),
    ('\u{308}', "aehiotuwxy", "äëḧïöẗüẅẍÿ"),
    ('\u{30a}', "auwy", "åůẘẙ"),
    ('\u{30b}', "ou", "őű"),
    ('\u{30c}', "acdeghijklnorstuz", "ǎčďěǧȟǐǰǩľňǒřšťǔž"),
    ('\u{323}', "abdehiklmnorstuvwyz", "ạḅḍẹḥịḳḷṃṇọṛṣṭụṿẉỵẓ"),
    ('\u{326}', "st", "șț"),
    ('\u{327}', "cdeghklnrst", "çḑȩģḩķļņŗşţ"),
    ('\u{328}', "aeiou", "ąęįǫų"),
];

fn with_accent(letter: char, accent: char) -> Option<char> {
    let (_, plain, accented) = ACCENTS.iter().find(|a| a.0 == accent)?;
    accented.chars().nth(plain.chars().position(|c| c == letter)?)
}

/// The builder and the search both use this, so they cannot disagree. Letters and digits make a word, and so does an
/// apostrophe between two of them; everything else separates words.
pub fn tokens(text: &str) -> Vec<Token> {
    let apostrophe = |c: char| matches!(c, '\'' | '\u{2018}' | '\u{2019}' | '\u{02bc}');
    let accent = |c: char| matches!(c, '\u{300}'..='\u{36f}');
    let mut out: Vec<Token> = vec![];
    let mut chars = text.char_indices().peekable();
    let mut open = false;
    while let Some((i, c)) = chars.next() {
        let inner = open && (accent(c) || apostrophe(c) && chars.peek().is_some_and(|x| x.1.is_alphanumeric()));
        if !inner && !c.is_alphanumeric() {
            open = false;
            continue;
        }
        if !open {
            out.push(Token { word: String::new(), start: i, end: i });
            open = true;
        }
        let Some(token) = out.last_mut() else { continue };
        token.end = i + c.len_utf8();
        if apostrophe(c) {
            token.word.push('\'');
        } else if let Some(letter) = token.word.chars().next_back().and_then(|l| with_accent(l, c)) {
            token.word.pop();
            token.word.push(letter);
        } else {
            token.word.extend(c.to_lowercase());
        }
    }
    out
}
