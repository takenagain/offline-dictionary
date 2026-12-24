"""Tests for sources/roget.py. The fixtures are short texts made up in the layout of the source."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from sources import roget  # noqa: E402

EN = "\u2013"


def parse(text, crlf=False):
    """Write `text` to a temporary file and return the records of roget.records as a list."""
    if crlf:
        text = text.replace("\n", "\r\n")
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "roget.txt")
        with open(path, "wb") as f:
            f.write(text.encode("utf-8"))
        return list(roget.records(path))


def by_word(text):
    """Map (word, part of speech) to the entry, for fixtures in which every word is unique per part of speech."""
    return {(e["w"], e["p"]): e for _, e in parse(text)}


def words(text, crlf=False):
    return {e["w"] for _, e in parse(text, crlf)}


class Heads(unittest.TestCase):
    def test_head_and_part_of_speech_become_the_sense_name(self):
        found = by_word("     #1.  Existence.-- N. existence, being, entity;\n"
                        "     V. exist, be.\n")
        self.assertEqual(found[("existence", "noun")]["s"][0]["d"], "Existence")
        self.assertEqual(found[("exist", "verb")]["s"][0]["d"], "Existence")
        self.assertEqual(found[("exist", "verb")]["s"][0]["y"], ["be"])

    def test_head_names_with_brackets_single_dashes_and_numbers(self):
        text = ("     #10. [Want, or absence of relation.]  Irrelation. -- N. irrelation;\n"
                "     #38. Nonaddition. Subtraction. - N. subtraction;\n"
                "     #15 Difference. -- N. difference;\n"
                "     #14. [Noncoincidence.] Contrariety. N. contrariety;\n"
                "     #156. [Absence of assignable cause.] Chance. 2 -- N. chance;\n")
        names = {e["w"]: e["s"][0]["d"] for _, e in parse(text)}
        self.assertEqual(names["irrelation"], "Irrelation")
        self.assertEqual(names["subtraction"], "Nonaddition, Subtraction")
        self.assertEqual(names["difference"], "Difference")
        self.assertEqual(names["contrariety"], "Contrariety")
        self.assertEqual(names["chance"], "Chance 2")

    def test_head_without_dash_ends_at_its_first_sentence(self):
        found = by_word("     #388a Insulation, Fire extinction. insulation,\n"
                        "incombustible material; fire door.\n")
        self.assertEqual(found[("insulation", "noun")]["s"][0]["d"], "Insulation, Fire extinction")
        self.assertEqual(found[("incombustible material", "noun")]["s"][0]["d"], "Insulation, Fire extinction")

    def test_head_names_keep_one_full_stop_and_start_with_a_capital(self):
        names = [h["name"] for h in roget._heads("     #91. [Division.] bisection. -- N. bisection;\n"
                                                 "     #321. Density.. -- N. density;\n")]
        self.assertEqual(names, ["Bisection", "Density"])

    def test_head_names_lose_references_and_bars(self):
        names = [h["name"] for h in roget._heads("     #98. Five, &c. -- N. five;\n"
                                                 "     #99. Vegetability| -- N. plant.\n")]
        self.assertEqual(names, ["Five", "Vegetability"])

    def test_typed_references_are_removed_and_dollar_is_n_tilde(self):
        found = words("     #1. Ref. -- N. rankle &e. 919; daring &. v; trophy &,:c. 733; se$or, Do$a; "
                      "642, five.\n")
        self.assertEqual(found, {"rankle", "daring", "trophy", "se\u00f1or", "Do\u00f1a", "five"})

    def test_head_without_content_gives_no_entry(self):
        self.assertEqual(parse("     #587. Response -- N. &c., see Answer 462.\n"), [])

    def test_dash_after_head_name_and_part_of_speech_on_next_line(self):
        found = by_word("     #613. Habit. [includes commonness] --\n"
                        "N. habit, habitude; run, way.\n")
        self.assertEqual(found[("habit", "noun")]["s"][0]["d"], "Habit")


class PartsOfSpeech(unittest.TestCase):
    def test_markers_change_the_part_of_speech_of_the_paragraph(self):
        text = ("     #1. Mixed. -- N. noun;\n"
                "     V. verb;\n"
                "     Adj. adjective;\n"
                "     Adv. adverb;\n"
                "     Phr. phrase in a phrase;\n"
                "     Int. pish! pshaw!\n")
        pos = {e["p"] for _, e in parse(text)}
        self.assertEqual(pos, {"noun", "verb", "adjective", "adverb", "phrase", "interjection"})
        self.assertIn(("pish!", "interjection"), by_word(text))
        self.assertIn(("pshaw!", "interjection"), by_word(text))

    def test_marker_inside_a_paragraph_starts_a_new_part_of_speech(self):
        found = by_word("     #1. Set. -- V. set a copy. Phr. a set phrase; "
                        "slovenliness. Adj. squalor.\n")
        self.assertEqual(found[("set a copy", "verb")]["s"][0]["d"], "Set")
        self.assertEqual(found[("a set phrase", "phrase")]["s"][0]["d"], "Set")
        self.assertEqual(found[("squalor", "adjective")]["s"][0]["d"], "Set")

    def test_initials_before_a_marker_are_not_a_marker(self):
        self.assertIn(("love", "noun"), by_word("     #1. Set. -- N. love, D. V. ; affection.\n"))
        self.assertNotIn(("V.", "verb"), by_word("     #1. Set. -- N. love, D. V. ; affection.\n"))

    def test_repeated_running_head_is_skipped_and_keeps_the_part_of_speech(self):
        text = ("     #1. Good Man. -- N. good man.\n"
                "     V. desire; wish, wish for; be desirous &c. adj. have a longing &c. n.; hope &c. 858.\n"
                "     model, paragon.\n")
        found = by_word(text)
        self.assertEqual(set(found), {("good man", "noun"), ("model", "noun"), ("paragon", "noun")})

    def test_next_noun_paragraph_of_a_head_gets_dash_and_first_word(self):
        found = by_word("     #1. Existence. -- N. existence;\n"
                        "     reality, actuality; fact.\n")
        senses = found[("reality", "noun")]["s"]
        self.assertEqual(senses[0]["d"], f"Existence {EN} reality")
        self.assertEqual(found[("existence", "noun")]["s"][0]["d"], "Existence")

    def test_each_head_starts_again_with_a_noun(self):
        text = ("     #1. One. -- V. go;\n"
                "     #2. Two. -- stay.\n")
        self.assertIn(("stay", "noun"), by_word(text))


class Layout(unittest.TestCase):
    def test_wrapped_lines_join_and_hyphens_stay(self):
        found = words("     #6. Wrap. -- N. foreign-\nlanguage; well-\nfounded, twofold.\n")
        self.assertEqual(found, {"foreign-language", "well-founded", "twofold"})

    def test_page_marks_and_comments_are_not_text(self):
        text = ("<--  p.  1  -->\n\n"
                "     #3. Substantiality. -- N. person, being; <-- a note\n"
                "about it -->  thing.\n"
                "<-- p. 2 -->\n"
                "     more.\n")
        self.assertEqual(words(text), {"person", "being", "thing", "more"})

    def test_section_headings_and_text_without_head_are_skipped(self):
        text = ("%\n3. MORAL CONDITIONS\n%\n\n"
                "     V. desire; wish.\n\n"
                "     #5. Probity. -- N. probity, honesty.\n\n"
                "Sub Heading\n\n"
                "     2. CONSECUTIVE ORDER\n\n"
                "     #6. Next. -- N. next.\n")
        self.assertEqual(words(text), {"probity", "honesty", "next"})

    def test_windows_line_endings(self):
        found = words("     #1. Crlf. -- N. alpha, beta.\n     gamma.\n", crlf=True)
        self.assertEqual(found, {"alpha", "beta", "gamma"})


class Marks(unittest.TestCase):
    def test_references_are_removed(self):
        found = words("     #7. Refs. -- N. presence &c. (existence in space) 186; "
                      "coexistence &c. 120, actual &c. adj.;\n"
                      "     nothing &c. n.; be desirous &c. adj. have a longing &c. n.\n")
        self.assertEqual(found, {"presence", "coexistence", "actual", "nothing",
                                 "be desirous", "have a longing"})

    def test_bracket_marks_authors_and_comments_are_removed(self):
        found = words("     #8. Marks. -- N. ens[Lat], inexistence[obs3], nil[contr]; "
                      "{opp. 73} bubble[Fr]; ignis fatuus [Tempest].\n")
        self.assertEqual(found, {"ens", "inexistence", "nil", "bubble", "ignis fatuus"})

    def test_greek_keeps_the_word_and_obsolete_bars_and_references_go(self):
        found = words("     #8. Marks. -- N. <gr/nirvana/gr>, pish|, idle|!, radio &c. @2.3.1.6.8.; "
                      "co*ordination, Dago*, crackajack *.\n")
        self.assertEqual(found, {"nirvana", "pish", "idle", "radio", "co-ordination", "Dago",
                                 "crackajack"})

    def test_quotations_are_one_item_and_lose_padding(self):
        found = words('     #9. Quote. -- N. "thinkest thou, existence?", ergo sum; '
                      '" such stuff, as dreams " [Tempest], ergo.\n')
        self.assertEqual(found, {"thinkest thou, existence?", "ergo sum", "such stuff, as dreams", "ergo"})

    def test_full_stop_before_a_lower_case_word_ends_an_item(self):
        found = words("     #1. Gap. -- N. matter of no consequence. thing of naught; ens.\n")
        self.assertEqual(found, {"matter of no consequence", "thing of naught", "ens"})

    def test_exclamations_end_items(self):
        found = words("     #1. Pity. -- N. pity.\n"
                      "     Int. for pity's sake! mercy! \"quis, fando!\" [Vergil].\n")
        self.assertEqual(found, {"pity", "for pity's sake!", "mercy!", "quis, fando!"})

    def test_number_after_parenthesis_is_a_reference(self):
        self.assertEqual(words("     #1. Place. -- N. surroundings (situation) 183; environment.\n"),
                         {"surroundings", "environment"})

    def test_see_items_are_dropped(self):
        self.assertEqual(words("     #9. See. -- N. see Answer 462; word.\n"), {"word"})


class Synonyms(unittest.TestCase):
    def test_group_mates_come_first_then_the_rest_of_the_paragraph(self):
        found = by_word("     #10. Order. -- N. a, b; c, d; e.\n")
        self.assertEqual(found[("b", "noun")]["s"][0]["y"], ["a", "c", "d", "e"])
        self.assertEqual(found[("c", "noun")]["s"][0]["y"], ["d", "a", "b", "e"])

    def test_at_most_forty_synonyms(self):
        items = ", ".join("w" + "a" * i for i in range(1, 46))  # wa, waa, waaa, ...
        found = by_word(f"     #11. Many. -- N. {items}.\n")
        self.assertEqual(found[("wa", "noun")]["s"][0]["y"][:3], ["waa", "waaa", "waaaa"])
        self.assertEqual(len(found[("wa", "noun")]["s"][0]["y"]), 40)

    def test_items_longer_than_sixty_characters_are_not_entries_or_synonyms(self):
        long = "q" * 61
        found = by_word(f"     #12. Long. -- N. short, {long}, other.\n")
        self.assertNotIn((long, "noun"), found)
        self.assertEqual(found[("short", "noun")]["s"][0]["y"], ["other"])

    def test_same_word_in_one_paragraph_gives_one_sense(self):
        found = by_word("     #13. Twice. -- N. dup, dup; other.\n")
        self.assertEqual(len(found[("dup", "noun")]["s"]), 1)


class Labels(unittest.TestCase):
    def test_bracket_at_group_start_is_the_label_of_the_group(self):
        found = by_word("     #12. Labels. -- V. [transitive] initiate, launch; "
                        "[in a complete degree] entirely &c. (completely) 52, abundantly.\n")
        self.assertEqual(found[("initiate", "verb")]["s"][0]["t"], ["transitive"])
        self.assertEqual(found[("entirely", "verb")]["s"][0]["t"], ["in a complete degree"])
        self.assertEqual(found[("abundantly", "verb")]["s"][0]["t"], ["in a complete degree"])

    def test_bracket_after_a_word_labels_that_word(self):
        found = by_word("     #14. Coll. -- N. juice [coll.], gas.\n")
        self.assertEqual(found[("juice", "noun")]["s"][0]["t"], ["colloquial"])
        self.assertNotIn("t", found[("gas", "noun")]["s"][0])

    def test_gloss_is_not_an_entry(self):
        found = by_word("     #13. Gloss. -- N. [Science of existence], ontology.\n")
        self.assertEqual(set(found), {("ontology", "noun")})
        self.assertEqual(found[("ontology", "noun")]["s"][0]["t"], ["science of existence"])


class Entries(unittest.TestCase):
    def test_same_word_and_part_of_speech_merge_in_source_order(self):
        records = parse("     #1. A. -- N. reality.\n"
                        "     #2. B. -- N. reality, truth.\n")
        self.assertEqual([k for k, _ in records], [["reality"], ["truth"]])
        self.assertEqual([s["d"] for s in records[0][1]["s"]], ["A", "B"])

    def test_different_parts_of_speech_are_separate_entries(self):
        found = by_word("     #1. A. -- N. reality.\n     V. reality.\n")
        self.assertEqual(set(found), {("reality", "noun"), ("reality", "verb")})

    def test_entries_have_the_shape_of_the_pack_format(self):
        for keys, e in parse("     #1. A. -- N. reality; truth.\n"):
            self.assertEqual(keys, [e["w"]])
            self.assertIn("s", e)
            for s in e["s"]:
                self.assertTrue(s["d"])
                self.assertFalse(set(s) - {"d", "t", "x", "y", "a"})

    def test_dash_before_a_word_is_dropped(self):
        found = words("     #499. Imbecility. Folly -- N. want of -intelligence &c. 498, want of -\n"
                      "intellect &c. 450.\n")
        self.assertEqual(found, {"want of intelligence", "want of intellect"})


class Repairs(unittest.TestCase):
    def test_lower_case_v_starts_a_verb_paragraph(self):
        found = by_word("     #1. Gorge. -- N. gorge, throat;\n"
                        "     v. gormandize, gorge.\n")
        self.assertIn(("gormandize", "verb"), found)
        self.assertNotIn(("v", "noun"), found)

    def test_other_markers_in_lower_case_start_a_paragraph(self):
        found = by_word("     #1. Way. -- N. speedway; street.\n"
                        "     adv. how; in what way.\n")
        self.assertIn(("how", "adverb"), found)

    def test_capital_marker_after_a_reference_is_not_a_part_of_speech(self):
        found = by_word("     #1. Uncleanness. -- N. uncleanness &c. Adj. squalor; impurity;\n"
                        "     sty, pigsty, den.\n")
        self.assertIn(("squalor", "noun"), found)
        self.assertIn(("sty", "noun"), found)
        self.assertNotIn(("sty", "adjective"), found)

    def test_marker_after_a_bracket_and_full_stop_starts_a_part_of_speech(self):
        found = by_word("     #1. Tone. -- N. tone[Fr]. Adv. softly, quietly.\n")
        self.assertIn(("softly", "adverb"), found)
        self.assertNotIn(("softly", "noun"), found)

    def test_reference_with_comma_before_a_part_of_speech_is_removed(self):
        self.assertEqual(words("     #1. Print. -- V. engrave; lithograph &c., n.; print.\n"),
                         {"engrave", "lithograph", "print"})

    def test_full_stop_then_two_spaces_then_lower_case_ends_an_item(self):
        self.assertEqual(words("     #1. Gap. -- N. fool's cap.  check, ens.\n"), {"fool's cap", "check", "ens"})

    def test_reference_numbers_at_the_start_or_end_of_an_item_go(self):
        found = words("     #1. Ref. -- N. painting 556; shuffling 7c. v.; xenogenesis1[obs3]; go through 360x; "
                      "1 beneath notice; dark 421.\n")
        self.assertEqual(found, {"painting", "shuffling", "xenogenesis", "go through", "beneath notice", "dark"})

    def test_dash_standing_for_the_word_at_the_end_of_an_item_goes(self):
        self.assertEqual(words("     #1. Dash. -- V. bend -, apply mind; rise -, arise.\n"),
                         {"bend", "apply mind", "rise", "arise"})

    def test_a_quotation_loses_its_marks_as_a_whole_item(self):
        found = words('     #1. Quote. -- N. "a custom more honored in the breach", "to be or not to be".\n')
        self.assertEqual(found, {"a custom more honored in the breach", "to be or not to be"})

    def test_a_preposition_that_a_reference_leaves_twice_is_written_once(self):
        found = words("     #1. Rel. -- N. thereof; under the head of &c. (class) 75 of; relation.\n")
        self.assertIn("under the head of", found)
        self.assertNotIn("under the head of of", found)

    def test_see_is_a_reference_only_with_a_number_or_a_capital(self):
        self.assertEqual(words("     #1. Life. -- V. see the light, be born; see Answer 462; see double.\n"),
                         {"see the light", "be born", "see double"})

    def test_prefix_fragments_and_bare_references_are_not_items(self):
        self.assertEqual(words("     #1. Parts. -- N. high-, full-flavored; 5O8; 90la; leuco-|, phlegmatic.\n"),
                         {"full-flavored", "phlegmatic"})

    def test_footnote_digit_after_a_full_stop_goes(self):
        self.assertEqual(words("     #1. Note. -- N. misbeliever.1; heretic.\n"), {"misbeliever", "heretic"})

    def test_marker_after_a_reference_number_starts_a_part_of_speech(self):
        found = by_word("     #1. Ref. -- N. jointly &c. 43.\n"
                        "Phr. adde parvum erit.\n")
        self.assertIn(("adde parvum erit", "phrase"), found)
        self.assertNotIn(("Phr", "noun"), found)

    def test_run_together_reference_and_its_marker_are_removed(self):
        self.assertEqual(words("     #1. Ref. -- N. imagining &cv. v, imaginative; original.\n"),
                         {"imagining", "imaginative", "original"})

    def test_bracket_after_a_marker_is_skipped(self):
        found = by_word("     #1. Savor. -- N. savor, relish.\n"
                        "     Phr[It]. cela se laisse manger[Fr].\n")
        self.assertEqual(found[("cela se laisse manger", "phrase")]["s"][0]["d"], "Savor")


if __name__ == "__main__":
    unittest.main()
