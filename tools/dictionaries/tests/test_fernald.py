import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sources import fernald  # noqa: E402
from sources.common import PARTS_OF_SPEECH  # noqa: E402

STARS = "       *       *       *       *       *"
FRONT = """The Project Gutenberg eBook of an imagined dictionary

PART I.

BOOKS OF REFERENCE.

    Crabb's "Imaginary Synonyms." [H.]

""" + STARS + """

FRONTGROUP.


Synonyms:

 fake,  sham.

Front matter that must not be read.

""" + STARS + """

PART I.

SYNONYMS, ANTONYMS AND PREPOSITIONS.


"""
BACK = """
""" + STARS + """

PART II.

QUESTIONS.

""" + STARS + """

QUESTIONGROUP.

Synonyms: not a group here.

*** END OF THE PROJECT GUTENBERG EBOOK ***
"""


def read(*groups):
    """Records of a fixture made of the given group texts, between the real front matter and PART II."""
    body = ("\n" + STARS + "\n\n").join(groups)
    text = FRONT + body + "\n" + BACK
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "pg.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return list(fernald.records(path))


def one(group):
    recs = read(group)
    if len(recs) != 1:
        raise AssertionError(f"{len(recs)} records for one group")
    return recs[0]


ABANDON = """ABANDON.


Synonyms:

 abdicate,     desert,       leave,       resign,
 cast off,     forego,       quit,        retire from,
 give up,      relinquish,   withdraw from.

_Abandon_ is a word of wide signification, applying to persons or things
of any kind; _abdicate_ and _resign_ apply to office.

_Quit_ carries an idea of suddenness.


Antonyms:

 adopt,     defend,    occupy,
 cherish,   hold,      pursue.
"""


class PartAndGroups(unittest.TestCase):
    def test_only_part_one_groups_are_read(self):
        recs = read(ABANDON)
        self.assertEqual([e["w"] for _, e in recs], ["abandon"])

    def test_one_record_per_group_and_headword_in_lower_case(self):
        keys, e = one(ABANDON)
        self.assertEqual(e["w"], "abandon")
        self.assertEqual(keys[0], "abandon")

    def test_homographs_give_two_records_with_their_part_of_speech(self):
        recs = read(
            "ABSTRACT, _v._\n\n\nSynonyms:\n\n epitomize,  summarize.\n\nTo _abstract_ is to take away.\n",
            "ABSTRACT, _n._\n\n\nSynonyms:\n\n abstraction,  summary.\n\nAn _abstract_ is a summary.\n",
        )
        self.assertEqual([(e["w"], e.get("p")) for _, e in recs], [("abstract", "verb"), ("abstract", "noun")])

    def test_part_of_speech_abbreviations_are_written_out(self):
        recs = read(
            "NOTWITHSTANDING, _conj._\n\n\nSynonyms:\n\n despite.\n\nFact.\n",
            "NOTWITHSTANDING, _prep._\n\n\nSynonyms:\n\n despite.\n\nFact.\n",
            "ADJ, _a._\n\n\nSynonyms:\n\n fit.\n\nFact.\n",
        )
        self.assertEqual([e.get("p") for _, e in recs], ["conjunction", "preposition", "adjective"])
        for _, e in recs:
            self.assertIn(e["p"], PARTS_OF_SPEECH)

    def test_no_part_of_speech_is_stated_when_the_header_has_none(self):
        _, e = one(ABANDON)
        self.assertNotIn("p", e)

    def test_stars_inside_the_front_matter_and_part_two_are_ignored(self):
        recs = read(ABANDON)
        words = [e["w"] for _, e in recs]
        self.assertNotIn("frontgroup", words)
        self.assertNotIn("background", words)
        self.assertNotIn("questiongroup", words)


    def test_the_teachers_suggestions_after_the_last_group_are_not_read(self):
        recs = read(ABANDON + "\n\nSUGGESTIONS TO THE TEACHER.\n\nThe teacher should study the subject.\n")
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0][1]["w"], "abandon")
        self.assertNotIn("teacher", " ".join(s["d"] for s in recs[0][1]["s"]))


class Synonyms(unittest.TestCase):
    def test_columns_read_across_and_down_and_phrases_are_kept(self):
        _, e = one(ABANDON)
        self.assertEqual(e["y"], ["abdicate", "cast off", "give up", "desert", "forego", "relinquish",
                                  "leave", "quit", "withdraw from", "resign", "retire from"])

    def test_keys_are_the_headword_then_every_synonym(self):
        keys, _ = one(ABANDON)
        self.assertEqual(keys[0], "abandon")
        self.assertEqual(keys[1:], ["abdicate", "cast off", "give up", "desert", "forego", "relinquish",
                                    "leave", "quit", "withdraw from", "resign", "retire from"])

    def test_a_column_that_is_shorter_in_the_last_row_and_ends_with_a_period(self):
        _, e = one("ABASE.\n\n\nSynonyms:\n\n bring low,  depress,    dishonor,   lower,\n"
                   " cast down,  discredit,  humble,     reduce,\n debase,     disgrace,   humiliate,  sink.\n"
                   " degrade,\n\nFact.\n")
        self.assertEqual(e["y"], ["bring low", "cast down", "debase", "degrade", "depress", "discredit",
                                  "disgrace", "dishonor", "humble", "humiliate", "lower", "reduce", "sink"])

    def test_alternatives_in_brackets_are_expanded_and_their_comma_does_not_split(self):
        _, e = one("CATCH.\n\n\nSynonyms:\n\n apprehend,  lay hold of (on, upon),\n clutch,     entrap.\n\nFact.\n")
        self.assertEqual(e["y"], ["apprehend", "clutch", "lay hold of", "lay hold on", "lay hold upon", "entrap"])

    def test_a_particle_in_brackets_is_added_and_a_word_in_brackets_is_a_second_item(self):
        _, e = one("ANNOUNCE.\n\n\nSynonyms:\n\n give notice (of),  cry (out).\n\nFact.\n\n\n"
                   "Antonyms:\n\n substance (material),  cover (up).\n")
        self.assertEqual(e["y"], ["give notice", "give notice of", "cry", "cry out"])
        self.assertEqual(e["a"], ["substance", "material", "cover", "cover up"])

    def test_a_word_with_letters_in_brackets_is_written_out_in_full(self):
        _, e = one("PAIN.\n\n\nSynonyms:\n\n wo(e),  ache.\n\nFact.\n")
        self.assertEqual(e["y"], ["woe", "ache"])

    def test_a_leading_or_or_and_is_not_an_item_and_a_quoted_phrase_loses_its_marks(self):
        _, e = one("APPEAR.\n\n\nSynonyms:\n\n seem.\n\nFact.\n\n\nAntonyms:\n\n"
                   " be certain, real, _or_ true,  \"boil down,\"  altho(ugh).\n")
        self.assertEqual(e["a"], ["be certain", "real", "true", "boil down", "although"])

    def test_antonyms_are_words_and_not_a_sense(self):
        _, e = one(ABANDON)
        self.assertEqual(e["a"], ["adopt", "cherish", "defend", "hold", "occupy", "pursue"])
        self.assertEqual(len(e["s"]), 2)

    def test_italics_are_removed_from_the_words(self):
        _, e = one("ABET.\n\n\nSynonyms:\n\n _aid_,  have the appearance _or_ semblance.\n\nHelp.\n")
        self.assertEqual(e["y"], ["aid", "have the appearance or semblance"])


class Senses(unittest.TestCase):
    def test_each_discussion_paragraph_is_a_sense_in_order(self):
        _, e = one(ABANDON)
        self.assertEqual([s["d"] for s in e["s"]][0],
                         "Abandon is a word of wide signification, applying to persons or things of any kind; "
                         "abdicate and resign apply to office.")
        self.assertEqual(e["s"][1]["d"], "Quit carries an idea of suddenness.")

    def test_italics_across_line_breaks_are_removed(self):
        _, e = one(ABANDON)
        self.assertNotIn("_", e["s"][0]["d"])

    def test_first_sense_has_no_extra_label(self):
        _, e = one(ABANDON)
        self.assertNotIn("t", e["s"][0])

    def test_a_footnote_is_a_sense_labelled_note_and_its_marker_is_removed(self):
        _, e = one("ACT.\n\n\nSynonyms:\n\n deed.\n\nAn act is a doing, _passion_,[A] repose.\n\n"
                   "[A] In philosophic sense.\n")
        self.assertEqual(e["s"][0]["d"], "An act is a doing, passion, repose.")
        self.assertEqual(e["s"][1], {"d": "In philosophic sense.", "t": ["note"]})

    def test_cross_reference_in_antonyms_becomes_last_sense(self):
        _, e = one("ABASE.\n\n\nSynonyms:\n\n debase,  humble.\n\nAbase refers to outward conditions.\n\n\n"
                   "Antonyms:\n\nSee synonyms for ABANDON; CHASTEN.\n")
        self.assertEqual(e["s"][-1]["d"], "See synonyms for abandon; chasten.")
        self.assertNotIn("a", e)

    def test_prose_antonyms_become_the_last_sense(self):
        _, e = one("HYPOCRITE.\n\n\nSynonyms:\n\n cheat,  impostor.\n\nA hypocrite acts a false part.\n\n\n"
                   "Antonyms:\n\nThe antonyms of _hypocrite_ are to be found only in phrases embodying\n"
                   "the adjectives candid, honest, sincere.\n")
        self.assertEqual(e["s"][-1]["d"], "The antonyms of hypocrite are to be found only in phrases embodying "
                                          "the adjectives candid, honest, sincere.")

    def test_cross_reference_where_the_synonyms_are_becomes_last_sense(self):
        _, e = one("PART, _v._\n\n\nSynonyms:\n\nCompare synonyms for PART, _n._\n\n\n"
                   "Prepositions:\n\nPart _into_ shares; part _in_ the middle.\n")
        self.assertNotIn("y", e)
        self.assertEqual(e["s"][-1]["d"], "Compare synonyms for part (noun).")

    def test_prepositions_are_one_sense_labelled_prepositions_before_the_cross_reference(self):
        _, e = one("ABATE.\n\n\nSynonyms:\n\n decline,  ebb.\n\nThe storm abates.\n\n\n"
                   "Antonyms:\n\n aggravate,  rage.\n\n\nPrepositions:\n\nAbate _in_ fury; abated _by_ law.\n")
        self.assertEqual(e["s"][-1]["d"], "Abate in fury; abated by law.")
        self.assertEqual(e["s"][-1]["t"], ["prepositions"])
        self.assertEqual(e["s"][0]["d"], "The storm abates.")

    def test_long_paragraph_is_divided_at_sentence_ends_and_nothing_is_lost(self):
        sentence = "This sentence is written to make the paragraph long enough for the limit of the reader. "
        para = sentence * 20
        _, e = one("ABBREV.\n\n\nSynonyms:\n\n short.\n\n" + para.strip() + "\n")
        self.assertGreater(len(e["s"]), 1)
        for s in e["s"]:
            self.assertLessEqual(len(s["d"]), 1500)
        self.assertEqual(" ".join(s["d"] for s in e["s"]), " ".join(para.split()))

    def test_a_division_never_falls_before_a_lower_case_word(self):
        sentence = "The king was crowned at the age of nine in the year that James II. abdicated his throne. "
        _, e = one("ABBREV.\n\n\nSynonyms:\n\n short.\n\n" + (sentence * 20).strip() + "\n")
        self.assertGreater(len(e["s"]), 1)
        for s in e["s"]:
            self.assertFalse(s["d"][0].islower())

    def test_a_division_never_falls_inside_brackets(self):
        sentence = "The word is explained at length in this place for the reader (Gr. one. two) and more. "
        _, e = one("ABBREV.\n\n\nSynonyms:\n\n short.\n\n" + (sentence * 30).strip() + "\n")
        self.assertGreater(len(e["s"]), 1)
        for s in e["s"]:
            self.assertEqual(s["d"].count("("), s["d"].count(")"))

    def test_definition_of_one_sentence_longer_than_the_limit_is_split_at_words(self):
        long_sentence = " ".join(["word"] * 400)
        _, e = one("ABBREV.\n\n\nSynonyms:\n\n short.\n\n" + long_sentence + ".\n")
        for s in e["s"]:
            self.assertLessEqual(len(s["d"]), 1500)
        self.assertEqual(" ".join(s["d"] for s in e["s"]), long_sentence + ".")


class Markup(unittest.TestCase):
    def test_reference_codes_are_removed_and_editorial_brackets_are_kept(self):
        _, e = one("ABSURD.\n\n\nSynonyms:\n\n silly.\n\n"
                   "He said he [Kant] employed it, as in _Vocab._ p. 530. [K.-F.] Such _Vocab._ [B. & S. '71.] "
                   "and the words l[=a]d [M.]\n")
        d = e["s"][0]["d"]
        self.assertIn("he [Kant] employed", d)
        self.assertNotIn("[K.-F.]", d)
        self.assertNotIn("[B. & S.", d)
        self.assertNotIn("[M.]", d)
        self.assertIn("lad", d)

    def test_an_apostrophe_before_a_year_is_a_closing_mark_and_a_single_quotation_opens_with_one(self):
        _, e = one("ABSURD.\n\n\nSynonyms:\n\n silly.\n\nIt was June 23, '34. The word 'wile' is old.\n")
        self.assertEqual(e["s"][0]["d"], "It was June 23, ’34. The word ‘wile’ is old.")

    def test_dash_and_lt_and_quotes_are_plain_text(self):
        _, e = one("ABSURD.\n\n\nSynonyms:\n\n silly.\n\n"
                   "It is \"the suchness\" of an _idea_--and F. _langage_ < L. _lingua_ says 'hello'.\n")
        d = e["s"][0]["d"]
        self.assertEqual(d, "It is “the suchness” of an idea–and F. langage from L. lingua says ‘hello’.")

    def test_all_capital_names_are_title_case_and_cross_references_are_lower_case(self):
        _, e = one("ABSURD.\n\n\nSynonyms:\n\n silly.\n\n"
                   "Quoted by GLADSTONE _Homeric_ p. 72. Compare CHAGRIN; HINDER. See HINDER.\n")
        self.assertEqual(e["s"][0]["d"], "Quoted by Gladstone Homeric p. 72. Compare chagrin; hinder. See hinder.")

    def test_a_headword_named_in_the_text_is_lower_case_and_a_name_is_title_case(self):
        recs = read("VENIAL.\n\n\nSynonyms:\n\n pardonable.\n\nA word VENAL is not this one, as MILTON said.\n",
                    "VENAL.\n\n\nSynonyms:\n\n bribable.\n\nFact.\n")
        self.assertEqual(recs[0][1]["s"][0]["d"], "A word venal is not this one, as Milton said.")

    def test_a_two_letter_headword_in_a_cross_reference_is_lower_case_and_an_abbreviation_stays(self):
        _, e = one("ATTAIN.\n\n\nSynonyms:\n\n gain.\n\nA man may attain it. Compare DO. Loath (AS. lath) is old.\n")
        self.assertEqual(e["s"][0]["d"], "A man may attain it. Compare do. Loath (AS. lath) is old.")

    def test_and_in_capitals_inside_a_name_is_a_connective(self):
        _, e = one("PRAISE.\n\n\nSynonyms:\n\n laud.\n\nSaid by A. W. AND J. C. HARE.\n")
        self.assertEqual(e["s"][0]["d"], "Said by A. W. and J. C. Hare.")

    def test_verse_attribution_is_joined_to_the_verse(self):
        _, e = one("DIE.\n\n\nSynonyms:\n\n perish.\n\nDie is applied to anything.\n\n"
                   "    Where the _dying_ night-lamp flickers.\n\n"
                   "                                      TENNYSON _Locksley Hall_ st. 40.\n")
        self.assertEqual(len(e["s"]), 1)
        self.assertEqual(e["s"][0]["d"], "Die is applied to anything. Where the dying night-lamp flickers. "
                                         "Tennyson Locksley Hall st. 40.")

    def test_part_of_speech_tags_in_the_discussion_become_words(self):
        _, e = one("ABSURD.\n\n\nSynonyms:\n\n silly.\n\nSee also synonyms for PROHIBIT, _n._ In the religious sense "
                   "compare the synonyms for CHANGE, _v._ In the sense.\n")
        self.assertEqual(e["s"][0]["d"], "See also synonyms for prohibit (noun). In the religious sense compare "
                                         "the synonyms for change (verb). In the sense.")

    def test_no_mark_up_is_left_in_any_text(self):
        keys, e = one(ABANDON)
        texts = [e["w"]] + e["y"] + e["a"] + [s["d"] for s in e["s"]]
        for t in texts:
            for bad in "_<>{}\\[]*":
                self.assertNotIn(bad, t)


class Failures(unittest.TestCase):
    def test_a_headword_that_is_not_in_capitals_is_an_error_not_a_silent_drop(self):
        with self.assertRaises(ValueError):
            read("Abandon.\n\n\nSynonyms:\n\n leave.\n\nFact.\n")


if __name__ == "__main__":
    unittest.main()
