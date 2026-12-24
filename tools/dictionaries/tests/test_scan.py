"""Tests for sources/scan.py. All texts here were made for the tests."""
import gzip
import itertools
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import scan  # noqa: E402

ENGLISH = {"exclude", "shut", "out", "person", "thing", "from", "place", "building", "build", "stand", "point",
           "window", "exclusion", "of", "the", "gazelle", "africa", "in", "and", "blue", "green", "blue-green", "house",
           "arcuate", "bent", "like", "bow", "into", "notice", "come", "carved", "beam", "over", "door", "it", "is", "so", "not",
           "noi", "pree", "ling", "tron", "realization", "makes"}
KNOWN = scan.Words(ENGLISH)


def page(*blocks, places=()):
    """The XML of one page. A block is a list of paragraphs, a paragraph (indent, [(left, top, text), ...])."""
    out = ['<page width="2300" height="3500">']
    for paragraphs, place in itertools.zip_longest(blocks, places, fillvalue=(50, 100, 1100, 3400)):
        out.append('<block blockType="Text" l="{}" t="{}" r="{}" b="{}"><text>'.format(*place))
        for indent, lines in paragraphs:
            out.append(f'<par align="Justified"{f" startIndent={chr(34)}{indent}{chr(34)}" if indent else ""}>')
            for left, top, text in lines:
                chars = "".join(f'<charParams l="{left}" t="{top}" r="{left}" b="{top + 40}">{c}</charParams>'
                                for c in text.replace("&", "&amp;"))
                out.append(f'<line baseline="{top + 35}" l="{left}" t="{top}" r="1100" b="{top + 40}">'
                           f'<formatting lang="EnglishUnitedKingdom" fs="8.">{chars}</formatting></line>')
            out.append("</par>")
        out.append("</text></block>")
    out.append("</page>")
    return "\n".join(out)


class Vote(unittest.TestCase):
    def test_two_equal_readings_win(self):
        self.assertEqual("place of the house", scan.vote("plaee of the house", ["place of the house"] * 2, KNOWN))

    def test_known_word_wins_when_all_readings_differ(self):
        self.assertEqual("exclu'de, shut out", scan.vote("exelu'de, shut out", ["exclu'de, shut out", "exc1ude, shut out"], KNOWN))

    def test_reading_with_the_stress_mark_is_kept_for_a_headword(self):
        self.assertEqual("exclu'de, shut", scan.vote("exelu'de, shut", ["exclu'de, shut", "exclude, shut"], KNOWN))

    def test_first_reading_wins_when_no_word_is_known(self):
        self.assertEqual("[f. L arkto", scan.vote("[f. L arkto", ["[I. L arkio", "[l. L aikto"], KNOWN))

    def test_words_that_ran_together_are_separated(self):
        book = scan.Words(ENGLISH, ["come into notice"] * 100)
        self.assertEqual("come into notice", scan.vote("comeinto notice", ["come intonotice", "come into notice"], book))

    def test_a_space_that_most_readings_lack(self):
        book = scan.Words(ENGLISH, ["shut out the person"] * 90)
        self.assertEqual("shut out the person", scan.vote("shutout the person", ["shutout the person", "shut out the person"], book))

    def test_words_that_the_other_reading_lacks_stay(self):
        self.assertEqual("exclu'de2, v.t. Shut out of the house; stand",
                         scan.vote("exclu'de2, v.t. Shut out of the house ; stand", ["Shut out of the house; stand"] * 2, KNOWN))

    def test_a_ruined_line_changes_nothing(self):
        self.assertEqual("gazelle in Africa", scan.vote("gazelle in Africa", ["ga dhs onfr in At", "zz e"], KNOWN))

    def test_a_missing_reading_is_ignored(self):
        self.assertEqual("gazelle in Africa", scan.vote("gazelle in Africa", ["", ""], KNOWN))

    def test_a_word_that_the_book_uses_often_wins(self):
        book = scan.Words(ENGLISH, ["it is not so (as prec.)"] * 40)
        self.assertEqual("it is not so", scan.vote("it is not so", ["it is noi so"] * 2, book))
        self.assertEqual("(as prec.)", scan.vote("(as prec.)", ["(as pree.)"] * 2, book))
        self.assertEqual("(as prec.)", scan.vote("(as pree.)", ["(as prec.)"] * 2, book))

    def test_a_name_that_two_readings_have_is_not_turned_into_a_common_word(self):
        book = scan.Words(ENGLISH, ["the house"] * 100)
        self.assertEqual("Houon in Africa", scan.vote("Houon in Africa", ["Houon in Africa", "House in Africa"], book))

    def test_an_ending_is_a_word_of_its_own(self):
        book = scan.Words(ENGLISH, ["makes -lling"] * 40)
        self.assertEqual("makes -lling,", scan.vote("makes -lling,", ["makes -ling,"] * 2, book))

    def test_a_mark_of_stress_does_not_help_another_word(self):
        book = scan.Words([*ENGLISH, "flower", "nower"], ["flower"] * 160 + ["nower"] * 4)
        self.assertEqual("flower (-ow-)", scan.vote("flower (-ow-)", ["now'er (-ow-)"] * 2, book))

    def test_readings_of_the_same_word_stand_together(self):
        book = scan.Words([*ENGLISH, "horizontal", "horizontals"], ["horizontal"] * 3 + ["horizontals"] * 9)
        self.assertEqual("horizo'ntal, a.", scan.vote("horizontal, a.", ["horizo'ntal, a.", "horizontals, a."], book))
        mine, other = "horizo'ntal, a.", "horizontals, a."
        readings = [(mine, 5), ("horizontal, a.", 5), (other, 5), (other, 2)]
        self.assertEqual(mine, scan.agree(mine, other, readings, book))

    def test_letters_that_look_like_digits(self):
        book = scan.Words(ENGLISH, ["makes -ll- 1 2 3"] * 100)
        self.assertEqual("makes -ll-", scan.vote("makes -11-", ["makes -ll-"] * 2, book))

    def test_dashes_that_the_second_reading_drops(self):
        for other in ("the place:-the green house", "the place:the green house"):
            self.assertEqual("the place:—the green house", scan.vote("the place:—the green honse", [other] * 2, KNOWN))
        self.assertEqual("out of the win-", scan.vote("out of tke win-", ["out of the win"] * 2, KNOWN))

    def test_space_before_a_closing_mark_makes_no_difference(self):
        self.assertEqual("window; the house", scan.vote("window ; the honse", ["window; the house", "window; tho house"], KNOWN))


class Join(unittest.TestCase):
    def test_hyphen_of_a_divided_word_goes(self):
        self.assertEqual("building of the house", scan.join(["build-", "ing of", "the house"], KNOWN))

    def test_hyphen_of_a_compound_stays(self):
        self.assertEqual("blue-green window", scan.join(["blue-", "green window"], KNOWN))

    def test_stress_marks_do_not_hide_a_known_word(self):
        self.assertEqual("So exclu'sion of", scan.join(["So ex-", "clu'sion of"], KNOWN))

    def test_two_known_words_that_make_no_known_word_keep_the_hyphen(self):
        self.assertEqual("window-beam", scan.join(["window-", "beam"], KNOWN))

    def test_a_hyphen_before_a_capital_letter_was_a_dash(self):
        self.assertEqual("the place-It is", scan.join(["the place-", "It is"], KNOWN))

    def test_unknown_parts_are_joined(self):
        self.assertEqual("arkhitek", scan.join(["arkhi-", "tek"], KNOWN))


class Paragraphs(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write(self, pages, readings, scale=1.0):
        with gzip.open(os.path.join(self.folder.name, "abbyy.gz"), "wt", encoding="utf-8") as f:
            f.write("<document>\n" + "\n".join(pages) + "\n</document>\n")
        with open(os.path.join(self.folder.name, "vision.jsonl"), "w", encoding="utf-8") as f:
            for n, lines in readings:
                pieces = [[*(round(scale * x) for x in (left, top + 4, 1100, top + 44)), 1, text] for left, top, text in lines]
                f.write(json.dumps({"page": n, "w": 2300, "h": 3500, "raw": pieces, "corrected": pieces}) + "\n")

    def read(self):
        return list(scan.paragraphs(self.folder.name, ENGLISH))

    def test_indented_paragraph_starts_and_the_rest_continues(self):
        self.write([page([(0, [(500, 100, "EXCLAIM")]),
                          (0, [(50, 200, "and the house")]),
                          (22, [(72, 250, "exelu'de, shut out"), (50, 300, "from the win-"), (50, 350, "dow")])])],
                   [(1, [(500, 100, "EXCLAIM"), (50, 200, "and the house"), (72, 250, "exclu'de, shut out"),
                         (50, 300, "from the win-"), (50, 350, "dow")])])
        self.assertEqual([(1, False, "and the house"), (1, True, "exclu'de, shut out from the window")], self.read())

    def test_indented_line_inside_a_paragraph_starts_a_new_one(self):
        self.write([page([(22, [(72, 200, "arcuate, bent"), (50, 250, "like the bow"), (51, 300, "of the"), (73, 350, "beam, carved"),
                                (50, 400, "over the door"), (50, 450, "of the house")])])], [])
        self.assertEqual([(1, True, "arcuate, bent like the bow of the"), (1, True, "beam, carved over the door of the house")],
                         self.read())

    def test_columns_that_were_read_in_the_wrong_order(self):
        blocks = [(0, [(1100, 100, "303")])], [(0, [(50, 200, "the house of the")])], [(0, [(1200, 200, "and the door")])], \
                 [(0, [(50, 1800, "gazelle in Africa")])], [(0, [(1200, 1800, "over the beam")])], [(0, [(600, 3300, "For the place see")])]
        places = [(1100, 100, 1200, 140), (50, 200, 1120, 1790), (1200, 200, 2250, 1790), (50, 1800, 1120, 3200),
                  (1200, 1800, 2250, 3200), (600, 3300, 1700, 3360)]
        self.write([page(*blocks, places=places)], [])
        self.assertEqual("the house of the gazelle in Africa and the door over the beam For the place see",
                         " ".join(text for _, _, text in self.read()))

    def test_the_second_reading_used_a_picture_of_another_size(self):
        text = ["the house of the beam", "carved out of the window", "person of the place in Africa", "green door over the beam",
                "window like the bow", "gazelle in the blue place", "stand from the building", "notice the carved point"]
        lines = [(50, 200 + 50 * n, t) for n, t in enumerate(text)]
        self.write([page([(0, lines), (22, [(72, 600, "exelu'de, shut out")])])], [(1, [*lines, (72, 600, "exclu'de, shut out")])], scale=0.8)
        self.assertEqual((1, True, "exclu'de, shut out"), self.read()[-1])

    def test_a_word_divided_between_two_lines_is_read_as_one(self):
        self.write([page([(22, [(72, 200, "it is so, the realiza-"), (50, 250, "tion of the house in Africa")])])],
                   [(1, [(72, 200, "it is so, the realiza-"), (50, 250, "tron of the house in Africa")])])
        self.assertEqual([(1, True, "it is so, the realization of the house in Africa")], self.read())

    def test_pages_are_matched_by_their_words_when_one_file_has_extra_pages(self):
        first = [(72, 200, "house of the beam and the door"), (50, 250, "carved out of the window")]
        second = [(72, 200, "exelu'de, shut out the person"), (50, 250, "from the place in Africa")]
        self.write([page([(22, first)]), page([(22, first)]), page([(22, second)])],
                   [(1, first), (2, [(72, 200, "exclu'de, shut out the person"), (50, 250, "from the place in Africa")])])
        self.assertEqual([(1, True, "house of the beam and the door carved out of the window"),
                          (2, True, "exclu'de, shut out the person from the place in Africa")], self.read())


class OnLine(unittest.TestCase):
    LINE = scan.Line(100, 200, 700, 240, "vow'el, n. Each of the more open sounds")

    def test_the_pieces_at_the_height_of_a_line(self):
        pieces = [[330, 196, 700, 236, 1, "Each of the more open sounds"], [100, 198, 320, 236, 1, "vow'el, n."], [100, 250, 700, 290, 1, "uttered"]]
        self.assertEqual("vow'el, n. Each of the more open sounds", scan._on_line(self.LINE, pieces))

    def test_a_piece_that_runs_from_one_line_into_the_next_is_no_reading_of_either(self):
        pieces = [[90, 150, 700, 280, 1, "most obliging Each of the more open sounds"], [100, 198, 320, 236, 1, "vow'el, n."]]
        self.assertEqual("vow'el, n.", scan._on_line(self.LINE, pieces))


class SecondCopy(Paragraphs):
    """The folder "copy" holds the readings of another copy of the same book."""

    def write_copy(self, pages, readings):
        os.mkdir(os.path.join(self.folder.name, "copy"))
        name, self.folder.name = self.folder.name, os.path.join(self.folder.name, "copy")
        self.write(pages, readings)
        self.folder.name = name

    def test_parts_that_differ(self):
        for mine, other, readings, right in (
                ("the exelusion of the person", "the exclusion of the person", [], "the exclusion of the person"),
                ("the house of Kuon in Africa", "the house of Huon in Africa", ["the house of Huon in Africa"] * 2, "the house of Huon in Africa"),
                ("the house of Kuon in Africa", "the house of Huon in Africa", ["the house of Kuon in Africa"] * 2, "the house of Kuon in Africa"),
                ("the house of the", "the house of the person", [], "the house of the person"),
                ("the house of the person", "the house of the", [], "the house of the person"),
                ("beam, carved over the door", "beam, carved into the green place", [], "beam, carved over the door"),
                ("house in the place of the door", "house of the place of the door", ["house in the place of the door"],
                 "house in the place of the door")):
            self.assertEqual(right, scan.agree(mine, other, [(r, 5) for r in (mine, other, *readings)], KNOWN))

    REST = [(22, [(72, 600, "gazelle, person of the place"), (50, 650, "carved into the beam over the window")])]

    def test_lines_of_both_copies_are_compared(self):
        self.write([page([(22, [(72, 200, "exelu'de, shut out"), (50, 250, "from the huose")])], self.REST)], [])
        self.write_copy([page([(0, [(50, 200, "out of Africa")])]),
                         page([(22, [(80, 290, "exclu'de, shnt out"), (58, 340, "from the house")])], self.REST)], [])
        self.assertEqual([(1, True, "exclu'de, shut out from the house"),
                          (1, True, "gazelle, person of the place carved into the beam over the window")], self.read())

    def test_a_ruined_page_is_taken_from_the_copy(self):
        self.write([page([(22, [(72, 200, "exelwle, sbuz ont"), (50, 250, "fnom thc person"), (50, 300, "house of the beam")])], self.REST)], [])
        self.write_copy([page([(22, [(80, 290, "exclu'de, shut out"), (58, 340, "from the person")]), (22, [(80, 390, "house of the beam")])],
                              self.REST)], [])
        self.assertEqual(["exclu'de, shut out from the person", "house of the beam"], [text for _, _, text in self.read()][:2])

    def test_a_page_that_the_copy_lacks(self):
        self.write([page([(22, [(72, 200, "exelu'de, shut out"), (50, 250, "from the house")])])], [])
        self.write_copy([page([(22, [(80, 290, "blue-green gazelle"), (58, 340, "in Africa")])])], [])
        self.assertEqual([(1, True, "exelu'de, shut out from the house")], self.read())


class OtherText(unittest.TestCase):
    def test_a_reading_of_other_text_has_no_vote(self):
        known = scan.Words("grass herbage of which leaves and stalks".split())
        self.assertEqual("grass, n., & v.t. Herbage of which", scan.vote("grass, n., & v.t. Herbage of which",
                                                                       ["of leaves & stalks Herbage of which"] * 2, known))

    def test_a_short_part_of_other_text_has_no_vote(self):
        book = scan.Words("grass herbage of which leaves and stalks are blades".split(), ["of leaves are blades"] * 90)
        self.assertEqual("grass, n., & v.t. Herbage of which blades", scan.vote(
            "grass, n., & v.t. Herbage of which blades", ["of leaves & stalks are erbane of which blades"] * 2, book))


class Signs(unittest.TestCase):
    def test_signs_that_a_reading_made_up(self):
        for read, meant in (("fish « poultry", "fish & poultry"), ("ink <£• wash", "ink & wash"), ("marriage; £ being", "marriage; & being"),
                            ("worth £10, 50° or 5%", "worth £10, 50° or 5%"), ("poșsesșion, şyllable, femininıty", "possession, syllable, femininity"),
                            ("hooktip, •moth", "hooktip, -moth"), ("fields ■ waiting ~ now", "fields waiting now"), ("pre-emin‹ ence", "pre-emin ence"),
                            ("restfulLY≥ adv.", "restfulLY adv."), ("KNEE^hole#", "KNEEhole"), ("so•me", "so•me"), ("a = b + c", "a = b + c")):
            self.assertEqual(meant, scan.signs(read))


if __name__ == "__main__":
    unittest.main()
