"""Tests for sources/modern_english_usage.py. The articles are short ones written in the style of the book."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import modern_english_usage as meu  # noqa: E402

KNOWN = set("""afford afforest affray affright aforesaid agenda aggrandize aggrandizement ashen aside askance askant aspic
assay essay assist journey joust just jubilee roof rondo roomful root rope tooth usage waggish merry jocose jocular johnny
crawfish crayfish crayon cream alarum aitch-bone tease tooth that needle shall will should would chemist chymist antistrophe viva""".split())


def entries(*texts):
    """The entries of some paragraphs. A paragraph that begins with "+" is not indented."""
    return list(meu.entries([(30, not t.startswith("+"), t.lstrip("+")) for t in texts], KNOWN))


def one(text):
    found = entries(text)
    assert len(found) == 1, found
    return found[0]


class Headword(unittest.TestCase):
    def test_one_word_and_its_text(self):
        self.assertEqual((["afford"], {"w": "afford", "s": [{"d": "The prepositions after this are of & to."}]}),
                         one("afford. The prepositions after this are of & to."))

    def test_a_sentence_that_goes_on_after_the_word(self):
        for text in ("aside does not mean on each side.", "aside, as an adverb, is old.", "aside is a false form; the word is odd.",
                     "aside makes asides; see Mute e."):
            keys, e = one(text)
            self.assertEqual((["aside"], "aside"), (keys, e["w"]))
            self.assertEqual(text, "aside" + e["s"][0]["d"][5:])

    def test_several_words(self):
        self.assertEqual(["askance", "askant"], one("askance, askant. See Needless variants.")[0])
        self.assertEqual(["Romanes", "Romany"], one("Romanes, Romany, (gypsy language). Pronounce as spelt.")[0])

    def test_a_phrase(self):
        self.assertEqual(["agent provocateur"], one("agent provocateur. See French words.")[0])

    def test_part_of_speech(self):
        for text, pos in (("journey, n. Two forms exist.", "noun"), ("assay, essay, vbs. A difference exists.", "verb"), ("rope adv. As a slang word.", "adverb"),
                          ("rope, verbs. Two of them.", "verb"), ("rope, nn. & w. The first is older.", "noun & verb"), ("rope, rel. pron. It is odd.", "pronoun")):
            _, e = one(text)
            self.assertEqual(pos, e["p"], text)
            self.assertRegex(e["s"][0]["d"], "^(Two|A diff|As a|The first|It is)")

    def test_part_of_speech_before_a_colon(self):
        keys, e = one("rope, adv.: its placing & misplacing. I read it.")
        self.assertEqual((["rope"], "adverb", "Its placing & misplacing. I read it."), (keys, e["p"], e["s"][0]["d"]))

    def test_words_in_brackets_are_no_headwords(self):
        self.assertEqual(["cream"], one("cream (bracket, table, &c.). Accent the first.")[0])
        self.assertEqual(["cream"], one("cream &c. The singular noun is common.")[0])

    def test_a_first_word_of_the_text_is_no_part_of_the_headword(self):
        for text, words in (("needle. A n. in a haystack.", ["needle"]), ("shall & will. Their use is odd.", ["shall", "will"]),
                            ("chemist &c., chymist. See there.", ["chemist", "chymist"]), ("antistrophePros. See there.", ["antistrophe"]),
                            ("viva1. See there.", ["viva"]), ("relev6. See French words.", ["relev\u00e9"])):
            keys, e = one(text)
            self.assertEqual((words, words[0]), (keys, e["w"]), text)
        self.assertEqual("M.P.", one("M.P. See Period.")[1]["w"])

    def test_letters_in_brackets_give_two_words(self):
        self.assertEqual(["aggrandizement", "aggrandize"], one("aggrandize(ment). The accent of the verb is on the first.")[0])

    def test_part_of_a_word(self):
        self.assertEqual(["crayfish", "crawfish"], one("crayfish, craw-. The first is British.")[0])

    def test_titles_of_general_articles(self):
        keys, e = one("SPLIT INFINITIVE. Many people care about it.")
        self.assertEqual((["split infinitive"], "Split infinitive"), (keys, e["w"]))
        self.assertEqual("-ular", one("-ULAR. Adjectives with this ending are a trap.")[1]["w"])
        self.assertEqual("ropes", one("ROPES. The chaos among writers.")[1]["w"])
        self.assertEqual("Ropes", one("Ropes of which many are used. There are some.")[1]["w"])

    def test_words_of_other_letters_are_examples(self):
        self.assertEqual(["cream"], one("cream, bracket, table, &c. Accent the first.")[0])


class Articles(unittest.TestCase):
    def test_paragraphs_belong_to_the_article_before(self):
        found = entries("jocose, jocular. These words differ.", "1. The first is common.", "merry (opp. sad) implies good spirits",
                        "+& laughter.", "Johnny. So spelt.")
        self.assertEqual([("jocose", ["These words differ.", "The first is common.",
                                      "Merry (as opposed to sad) implies good spirits & laughter."]), ("Johnny", ["So spelt."])],
                         [(e["w"], [s["d"] for s in e["s"]]) for _, e in found])

    def test_a_title_in_capitals_begins_an_article_wherever_it_stands(self):
        found = entries("aitch-bone. A remark.", "-AL NOUNS. When a noun in -al is given, its use is odd.", "The second remark.", "ALARUM NOTES", "alarum. A word.",
                        "FUSED PARTICIPLE is a name given to a construction.")
        self.assertEqual([("aitch-bone", 1), ("-al nouns", 3), ("alarum", 1), ("Fused participle", 1)], [(e["w"], len(e["s"])) for _, e in found])

    def test_a_title_that_goes_on_in_small_letters(self):
        found = entries("tease. A word.", "Technical terms of rhetoric, grammar, logic, prosody, diplomacy, literature, &c., with explanations.", "tooth. A word.")
        self.assertEqual(["tease", "Technical terms", "tooth"], [e["w"] for _, e in found])

    def test_the_heading_of_a_page_goes(self):
        found = entries("-AL NOUNS. The words are these: rope,", "+-AL NOUNS 143 -AL NOUNS quicken, redden.")
        self.assertEqual(["The words are these: rope, quicken, redden."], [s["d"] for s in found[0][1]["s"]])

    def test_an_article_a_little_out_of_order(self):
        found = entries("affray. A word.", "assay. See there.", "aspic. The second.", "assist. A word.")
        self.assertEqual(["affray", "assay", "aspic", "assist"], [e["w"] for _, e in found])

    def test_a_paragraph_that_repeats_the_title_goes_on(self):
        found = entries("INVERSION. By this is meant much.", "Inversion, then, is common.", "Inversion is odd.", "invert. A word.")
        self.assertEqual([("inversion", 3), ("invert", 1)], [(e["w"], len(e["s"])) for _, e in found])

    def test_paragraphs_that_begin_alike_are_no_list(self):
        found = entries(*self.MAIN, *["Used for a thing: this one."] * 9, *self.AFTER)
        self.assertEqual([("tease", 10), ("teem", 1)], [(e["w"], len(e["s"])) for _, e in found][12:14])
        found = entries(*self.MAIN, *["that, conj. One use."] * 6, *self.AFTER[1:])
        self.assertEqual(6, sum(e["w"] == "that" for _, e in found))

    def test_short_articles_on_one_line(self):
        found = entries("rondo. Pl. -os; see -o(e)s 6. roof. PI. -fs; see -ve(d). roomful. PI. -ls. rope. Pronounce as in German.")
        self.assertEqual(["rondo", "roof", "roomful", "rope"], [e["w"] for _, e in found])
        self.assertEqual(["roof", "rope"], [e["w"] for _, e in entries("roof. PI. -ia. rope makes -bable; see MUTE E.")])
        for text, words in (("merry. Two forms. needle, noun vb. For inflexions see there.", ["merry"]), ("roof. See French words. rooms. Three syllables. root, rope. -ty & -ness.", ["roof", "rooms", "root"]),
                            ("roof. A r. garden, r. rat. No hyphen; cf. L. rota. Roots. There.", ["roof"])):
            self.assertEqual(words, [e["w"] for _, e in entries(text, "tooth. A word.")][:-1], text)

    MAIN = [f"{w}. A remark on the word." for w in ("afford", "agenda", "ashen", "aside", "askance", "aspic", "assist", "crayfish",
                                                    "journey", "joust", "jubilee", "roof", "tease")]
    AFTER = [f"{w}. A dull word." for w in ("teem", "tooth", "topic", "usage", "vague")]
    TERMS = [f"{w}. Name of a figure of speech." for w in ("affray", "affright", "assay", "crayon", "cream", "jocose", "merry", "rope",
                                                           "usage", "waggish")]

    def test_a_list_inside_an_article_gives_entries_too(self):
        found = entries(*self.MAIN, "TECHNICAL TERMS. The following list explains some.", *self.TERMS, *self.AFTER)
        words = [e["w"] for _, e in found]
        self.assertEqual(["tease", "Technical terms", "affray", "affright", "assay"], words[12:17])
        self.assertEqual(["waggish", "teem", "tooth"], words[23:26])
        self.assertEqual(["technical terms"], found[14][1]["s"][0]["t"])

    def test_a_reference_to_a_list_is_replaced_by_the_article_there(self):
        found = entries("affray. See Technical terms.", *self.MAIN, "TECHNICAL TERMS. The following list explains some.", *self.TERMS, *self.AFTER)
        self.assertEqual(["Name of a figure of speech."], [e["s"][0]["d"] for _, e in found if e["w"] == "affray"])
        self.assertEqual(2, sum(e["w"] == "usage" for _, e in found))


class Text(unittest.TestCase):
    def test_initials_and_abbreviations(self):
        self.assertEqual("Aside as aside etc. compare rope.", one("aside. A. as a. &c. cf. rope.")[1]["s"][0]["d"])
        self.assertEqual("Tooth hurts as tooth; tooth-man.", one("tooth. /. hurts as /.; /.-man.")[1]["s"][0]["d"])
        self.assertEqual("Plural -ums; rope.", one("jubilee. PL -urns; rope.")[1]["s"][0]["d"])

    def test_words_that_are_partly_in_capitals(self):
        for read, meant in (("jocosE words", "jocose words"), ("USaGe", "USAGE"), ("JocosE", "Jocose"), ("NEEDLe", "NEEDLE"), ("TOOTh-roof", "TOOTH-roof"),
                            ("iS it", "is it"), ("the OED's word", "the OED's word"), ("MPs", "MPs"), ("unEnglish", "unEnglish"),
                            ("McKenna", "McKenna"), ("mAsEUR", "mAsEUR"), ("CoLLECTIVE usage", "CoLLECTIVE usage")):
            text = one(f"rope. A sentence with {read} in it.")[1]["s"][0]["d"]
            self.assertEqual(f"A sentence with {meant} in it.", text)

    def test_signs(self):
        for text, right in (("roof. The kicks db blows, 6b bombs, <& more, <fc others dbc. of it.", "The kicks & blows, & bombs, & more, & others etc. of it."),
                            ("roof. So common ' that Greece did not wish '; but ' really ' to.", "So common 'that Greece did not wish'; but 'really' to."),
                            ("roof. Encage: * i., var. of e.\\", "Encage: 'i., var. of e.'"), ("roof. He l died only a week ago \\ There it is.", "He 'died only a week ago'. There it is."), ("roof. In grammar; \u25a0 thing fastened on \\ A term.", "In grammar; 'thing fastened on'. A term."),
                            ("roof. Thing fastened on '. A term.", "Thing fastened on. A term."),
                            ("roof. The boys' hats aren't ' new '.", "The boys' hats aren't 'new'."), ("roof. All day {Actors act), by> bye*, well>.", "All day (Actors act), by, bye, well.")):
            self.assertEqual(right, one(text)[1]["s"][0]["d"])


if __name__ == "__main__":
    unittest.main()
