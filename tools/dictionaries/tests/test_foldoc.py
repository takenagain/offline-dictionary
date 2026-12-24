"""Tests for sources/foldoc.py, with made-up fixtures in the format of the DICT text of FOLDOC."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import foldoc  # noqa: E402


def parse(text):
    """The records the parser makes of `text`."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "foldoc.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        return list(foldoc.records(path))


def only(text):
    records = parse(text)
    assert len(records) == 1, records
    return records[0]


class Names(unittest.TestCase):
    def test_names_are_keys_and_the_first_is_the_headword(self):
        keys, e = only("Abstract Syntax Notation 1\nASN.1\nX.208\n\n   <programming> A notation for {data}.\n\n"
                       "   (1995-02-15)\n\n")
        self.assertEqual(keys, ["Abstract Syntax Notation 1", "ASN.1", "X.208"])
        self.assertEqual(e["w"], "Abstract Syntax Notation 1")

    def test_percent_list_wrapped_over_two_lines(self):
        keys, _ = only("Free On-line Dictionary%%%computer dictionary%%%computing\ndictionary%%%FOLDOC\n\n"
                       "   A thing.\n\n")
        self.assertEqual(keys, ["Free On-line Dictionary", "computer dictionary", "computing dictionary", "FOLDOC"])

    def test_same_name_in_two_blocks_gives_two_records(self):
        records = parse("cell\n\n   A {unit}.\n\ncell\n\n   Another meaning.\n\n")
        self.assertEqual([k for k, _ in records], [["cell"], ["cell"]])

    def test_database_entries_at_the_start_are_left_out(self):
        text = ("00-database-short\n     The dictionary (2025).\nThe original data is available.\n\n"
                "The original data was distributed. No\nadditional restrictions.\n\n"
                "Free On-line Dictionary of Computing%%%FOLDOC\n\n   <introduction> FOLDOC is a dictionary.\n\n"
                "   Copyright 1985 by Denis Howe.\n\n")
        keys, e = only(text)
        self.assertEqual(keys[0], "Free On-line Dictionary of Computing")
        self.assertEqual(e["s"], [{"d": "FOLDOC is a dictionary."}])

    def test_text_appended_after_the_dictionary_is_left_out(self):
        text = ("Thing\n\n   A thing.\n\n   (2015-01-21)\nDictionary.debian  \n\n  The following definitions.\n\n"
                "developer\n\n       <Debian> A member.\n\n")
        self.assertEqual([k for k, _ in parse(text)], [["Thing"]])


class Senses(unittest.TestCase):
    def test_plain_body_is_one_sense_with_paragraphs_joined(self):
        _, e = only("Plain\n\n   First paragraph of the {definition}.\n\n"
                    "   Second paragraph, with a {link (http://example.org/)}.\n\n")
        self.assertEqual(e["s"], [{"d": "First paragraph of the definition. Second paragraph, with a link."}])

    def test_labels_are_split_and_kept_in_lower_case_except_names(self):
        _, e = only("Thing\n\n   <programming, operating system> A thing.\n\n")
        self.assertEqual(e["s"][0]["t"], ["programming", "operating system"])

    def test_proper_name_label_keeps_capital(self):
        _, e = only("Maintainer\n\n   <Debian> A member of the Debian project.\n\n")
        self.assertEqual(e["s"][0]["t"], ["Debian"])

    def test_introduction_label_is_dropped_and_only_its_first_paragraph_kept(self):
        _, e = only("About\n\n   <introduction> First.\n\n   Second, about the site.\n\n")
        self.assertEqual(e["s"], [{"d": "First."}])

    def test_numbered_meanings_are_one_sense_each(self):
        _, e = only("Thing\n\n   1. <computer> A {machine}.\n\n   2. <language> A {notation}. It has two parts.\n\n"
                    "   (2007-10-22)\n\n")
        self.assertEqual(e["s"], [{"d": "A machine.", "t": ["computer"]},
                                  {"d": "A notation. It has two parts.", "t": ["language"]}])

    def test_number_inside_a_paragraph_starts_a_sense(self):
        _, e = only("bitblt\n\n   /bit'blit/ [{BLT}] 1. Any of a family of algorithms.\n\n"
                    "   2. {blit}, {BLT}.\n\n")
        self.assertEqual(e["i"], "/bit'blit/")
        self.assertEqual([s["d"] for s in e["s"]], ["[BLT] Any of a family of algorithms.", "blit, BLT."])

    def test_numbers_that_are_not_in_sequence_do_not_split(self):
        _, e = only("Version\n\n   Version 2.5 of the 3. party code.\n\n")
        self.assertEqual(e["s"], [{"d": "Version 2.5 of the 3. party code."}])

    def test_cross_reference_only_entry(self):
        _, e = only("Foo\n\n   {bar baz}\n\n")
        self.assertEqual(e["s"], [{"d": "See bar baz."}])

    def test_numbered_cross_references(self):
        _, e = only("application\n\n   1. {application program}.\n\n   2. {function application}.\n\n")
        self.assertEqual([s["d"] for s in e["s"]], ["See application program.", "See function application."])

    def test_no_part_of_speech_and_no_origin(self):
        _, e = only("Thing\n\n   A thing.\n\n")
        self.assertNotIn("p", e)
        self.assertNotIn("o", e)

    def test_definition_is_clipped_to_1500_characters(self):
        _, e = only("Long\n\n   " + " ".join(["word"] * 1000) + ".\n\n")
        d = e["s"][0]["d"]
        self.assertLessEqual(len(d), 1500)
        self.assertTrue(d.endswith("…"))


class Pronunciation(unittest.TestCase):
    def test_pronunciation_becomes_i_and_the_rest_is_the_definition(self):
        _, e = only("berklix\n\n   /berk'liks/ (From {Berkeley Unix}) {Berkeley Software Distribution}.\n\n")
        self.assertEqual(e["i"], "/berk'liks/")
        self.assertEqual(e["s"], [{"d": "(From Berkeley Unix) Berkeley Software Distribution."}])

    def test_schwa_star_is_written_as_schwa(self):
        _, e = only("kitten\n\n   /kit'*n/ A young cat.\n\n")
        self.assertEqual(e["i"], "/kit'ən/")

    def test_alternative_pronunciations_are_kept_together(self):
        _, e = only("beta\n\n   /bay't*/, /be't*/ or (Commonwealth) /bee't*/\n\n   See {beta test}.\n\n")
        self.assertEqual(e["i"], "/bay't*/, /be't*/ or (Commonwealth) /bee't*/".replace("*", "ə"))
        self.assertEqual(e["s"], [{"d": "See beta test."}])

    def test_path_is_not_a_pronunciation(self):
        _, e = only("devnull\n\n   /dev/null is a device.\n\n")
        self.assertNotIn("i", e)
        self.assertEqual(e["s"], [{"d": "/dev/null is a device."}])


class Markup(unittest.TestCase):
    def test_links_keep_the_word_and_drop_the_address(self):
        _, e = only("Links\n\n   See {word}, {Planet Sinclair (http://nvg.example/)} and the "
                    "{Jargon File} (http://jargon.example/) at (http://foo.example/) now.\n\n")
        self.assertEqual(e["s"], [{"d": "See word, Planet Sinclair and the Jargon File at now."}])

    def test_address_only_link_is_left_out_of_a_sentence(self):
        _, e = only("Site\n\n   Read the wiki at {(http://wiki.example/)}, and more.\n\n")
        self.assertEqual(e["s"], [{"d": "Read the wiki at, and more."}])

    def test_address_is_kept_when_it_is_all_there_is(self):
        _, e = only("Site\n\n   {(http://wiki.example/)}\n\n")
        self.assertEqual(e["s"], [{"d": "http://wiki.example/"}])

    def test_link_split_over_a_blank_line_is_joined(self):
        _, e = only("Dodgy\n\n   Read {Dodgy Coder\n\n(http://dodgy.example/)}.\n\n")
        self.assertEqual(e["s"], [{"d": "Read Dodgy Coder."}])

    def test_link_split_over_a_line_with_spaces_is_joined(self):
        _, e = only("Spec\n\n   {Specification\n   \n(https://spec.example/x)}.\n\n")
        self.assertEqual(e["s"], [{"d": "Specification."}])

    def test_unindented_line_inside_a_paragraph_is_text(self):
        _, e = only("Operand\n\n   Each {instruction}\n{operand}\n   that is a number.\n\n")
        self.assertEqual(e["s"], [{"d": "Each instruction operand that is a number."}])

    def test_source_note_keeps_its_text(self):
        _, e = only("Note\n\n   A thing.\n\n   [{Jargon File}]\n\n")
        self.assertEqual(e["s"], [{"d": "A thing. [Jargon File]"}])

    def test_emphasis_underscores_and_dashes(self):
        _, e = only("Marks\n\n   *not* a __computing__ term -- really; a 1 -- 2 case.\n\n")
        self.assertEqual(e["s"], [{"d": "not a computing term – really; a 1 – 2 case."}])

    def test_html_entities_are_decoded_and_e_mail_addresses_dropped(self):
        _, e = only("Mail\n\n   Written by Jo Doe <jo@example.org> &amp; &eacute;dited.\n\n")
        self.assertEqual(e["s"], [{"d": "Written by Jo Doe & édited."}])

    def test_brackets_left_empty_by_removed_addresses_are_dropped(self):
        _, e = only("Empty\n\n   A thing [http://x.example/] (http://y.example/) here.\n\n")
        self.assertEqual(e["s"], [{"d": "A thing here."}])


class Layout(unittest.TestCase):
    def test_code_paragraph_is_dropped_with_the_sentence_that_introduces_it(self):
        _, e = only("Foo\n\n   A thing.\n\n   An example:\n\n      int x = 1;\n      x++;\n\n   The end.\n\n")
        self.assertEqual(e["s"], [{"d": "A thing. The end."}])

    def test_entry_with_only_code_is_skipped(self):
        self.assertEqual(parse("Only code\n\n      int x;\n\n"), [])

    def test_tabs_and_wide_spaces_become_single_spaces(self):
        _, e = only("Tabs\n\n   A\tthing   with\tgaps.\n\n")
        self.assertEqual(e["s"], [{"d": "A thing with gaps."}])


class Rules(unittest.TestCase):
    def test_citation_is_kept_as_the_definition(self):
        _, e = only("Taxis\n\n   <language> [\"A Language Facility\", J. Mylopoulos et al, 1980].\n\n")
        self.assertEqual(e["s"], [{"d": "[\"A Language Facility\", J. Mylopoulos et al, 1980].", "t": ["language"]}])

    def test_editor_question_is_dropped_and_the_address_kept_instead(self):
        _, e = only("Digital\n\n   <cryptography>\n\n   {(http://rsa.example/faq.html)}.\n\n"
                    "   [Summary?]\n\n")
        self.assertEqual(e["s"], [{"d": "http://rsa.example/faq.html", "t": ["cryptography"]}])

    def test_label_closed_by_a_less_than_sign_is_still_a_label(self):
        _, e = only("Privacy\n\n   <messaging< (PEM) Mail which is private.\n\n")
        self.assertEqual(e["s"], [{"d": "(PEM) Mail which is private.", "t": ["messaging"]}])

    def test_label_before_pronunciation(self):
        _, e = only("Unix\n\n   <operating system> /yoo'niks/ (Or \"UNIX\") An operating system.\n\n")
        self.assertEqual(e["i"], "/yoo'niks/")
        self.assertEqual(e["s"], [{"d": "(Or \"UNIX\") An operating system.", "t": ["operating system"]}])

    def test_products_and_powers_are_written_as_signs(self):
        _, e = only("Maths\n\n   1*x^7 + 10 * 42, 2**x, (n * log n) and x*y, but VX*REXX and dub*l.\n\n")
        self.assertEqual(e["s"], [{"d": "1×x^7 + 10 × 42, 2^x, (n × log n) and x×y, but VX*REXX and dub*l."}])

    def test_arrows_and_comparisons(self):
        _, e = only("Arrows\n\n   f: D -> C, and a => b, with x <= y and y >= z.\n\n")
        self.assertEqual(e["s"], [{"d": "f: D → C, and a ⇒ b, with x ≤ y and y ≥ z."}])

    def test_clipped_definition_does_not_end_inside_a_bracket(self):
        text = "Long\n\n   " + "word " * 290 + "(inside a bracket that goes on " + "more " * 80 + "end).\n\n"
        _, e = only(text)
        d = e["s"][0]["d"]
        self.assertLessEqual(len(d), 1500)
        self.assertEqual(d.count("("), d.count(")"))


class Literal(unittest.TestCase):
    def test_braces_in_quotes_are_text_not_links(self):
        _, e = only("Quoted\n\n   Write a \"}\" or \"{\" in the code, see {word}.\n\n")
        self.assertEqual(e["s"], [{"d": "Write a \"}\" or \"{\" in the code, see word."}])

    def test_editor_question_inside_a_definition_is_left_out(self):
        _, e = only("Packet\n\n   <chip> (PPGA) The package used for {Intel}. [Description?]\n\n")
        self.assertEqual(e["s"], [{"d": "(PPGA) The package used for Intel.", "t": ["chip"]}])


class Formulas(unittest.TestCase):
    def test_a_displayed_formula_indented_by_four_is_kept(self):
        _, e = only("Equal\n\n   Functions are equal if\n\n    f x = g x  for all x.\n\n   Done.\n\n")
        self.assertEqual(e["s"], [{"d": "Functions are equal if f x = g x for all x. Done."}])

    def test_symbol_heavy_paragraph_indented_by_four_is_code(self):
        _, e = only("Symbols\n\n   A thing.\n\n    a# *# b# <= (a * b)#\n\n   More.\n\n")
        self.assertEqual(e["s"], [{"d": "A thing. More."}])


    def test_sentence_end_before_a_removed_address_is_not_doubled(self):
        _, e = only("Perf\n\n   Good {transaction processing} performance.\n\n   {(http://example.org/)}.\n\n")
        self.assertEqual(e["s"], [{"d": "Good transaction processing performance."}])


    def test_emoticon_is_text_but_an_e_mail_address_is_not(self):
        _, e = only("Bixie\n\n   The smiley is <@_@>, and by <jo@example.org> it is written.\n\n")
        self.assertEqual(e["s"], [{"d": "The smiley is <@_@>, and by it is written."}])


    def test_commas_left_by_removed_addresses_are_collapsed(self):
        _, e = only("Lists\n\n   Try {(http://a.example/)}, {(http://b.example/)}, or elsewhere.\n\n")
        self.assertEqual(e["s"], [{"d": "Try, or elsewhere."}])


if __name__ == "__main__":
    unittest.main()
