"""Tests for sources/chambers.py: the parser of Chambers's Twentieth Century Dictionary (1908)."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import chambers  # noqa: E402


def one(text):
    """The groups made of one paragraph of source text."""
    return chambers.parse_paragraph(text)


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)


def main_entry(text):
    return next(g["entry"] for g in one(text) if g["entry"] is not None)


class Transcription(unittest.TestCase):
    def test_macron_breve_dot_and_capitals(self):
        self.assertEqual(chambers.transcribe("ab-[=a]l'yen-[=a]t"), "ab-āl'yen-āt")
        self.assertEqual(chambers.transcribe("[=A]BATE"), "ĀBATE")
        self.assertEqual(chambers.transcribe("[)e]"), "ĕ")
        self.assertEqual(chambers.transcribe("[.e]r"), "ėr")
        self.assertEqual(chambers.transcribe("m[=oo]n"), "mōōn")

    def test_brackets_that_are_not_codes_are_kept(self):
        self.assertEqual(chambers.transcribe("[Fr. _bandon_]"), "[Fr. _bandon_]")


class Head(unittest.TestCase):
    def test_headword_respelling_and_part_of_speech(self):
        e = main_entry("ABACUS, ab'a-kus, _n._ a counting-frame or table.")
        self.assertEqual(e["w"], "abacus")
        self.assertEqual(e["p"], "noun")
        self.assertEqual(e["i"], "ab'a-kus")
        self.assertEqual(e["s"][0]["d"], "a counting-frame or table")

    def test_accent_marks_are_removed_from_headword(self):
        self.assertEqual(main_entry("ABAN'DON, a-ban'dun, _v.t._ to give up.")["w"], "abandon")

    def test_two_headwords_become_two_keys(self):
        keys, _ = next((k, e) for k, e in chambers.records_from_paragraphs(["ABATIS, ABATTIS, a'bat-is, _n._ a rampart."]))
        self.assertEqual(keys, ["abatis", "abattis"])

    def test_paragraph_without_part_of_speech(self):
        e = main_entry("SABINA (L.), a Sabine woman.")
        self.assertNotIn("p", e)
        self.assertEqual(e["s"][0]["d"], "a Sabine woman")

    def test_prefix_and_suffix_entries_get_their_part_of_speech(self):
        self.assertEqual(main_entry("HYPO-, HYPH-, (Gr.), under, as hypotenuse.")["p"], "prefix")
        self.assertEqual(main_entry("-ON, -EON, noun suffix, as capon.")["p"], "suffix")

    def test_alternative_phrase_with_or_is_not_given_a_sense(self):
        groups = one("PURSE, purs, _n._ a bag.--A LIGHT, or EMPTY, PURSE, lack of money; A HEAVY, or LONG, PURSE, wealth.")
        self.assertFalse(any(g["keys"][0] in ("a light", "or empty") for g in groups if g["entry"]))

    def test_references_in_etymology_are_lower_case(self):
        e = main_entry("GUEBRE, g[=e]'b[.e]r, _n._ a follower. [Pers. _gabr_; see GIAOUR.]")
        self.assertEqual(e["o"], "Pers. gabr; see giaour.")

    def test_feminine_form_in_italics_is_a_key(self):
        groups = one("HERDSMAN, herdz'man, _n._ one who keeps cattle.--_fem._ HERDS'WOMAN.")
        self.assertEqual(len(groups), 1)
        self.assertIn("herdswoman", groups[0]["keys"])

    def test_plain_part_of_speech_with_colon_starts_a_derived_word(self):
        groups = one("SULTAN, s[=u]l'tan, _n._ a ruler.--adj: SULTAN'IC.")
        self.assertIn("sultanic", groups[0]["keys"])
        groups = one("SULTAN, s[=u]l'tan, _n._ a ruler.--adj: SULTAN'IC, of a sultan.")
        self.assertEqual(groups[1]["keys"], ["sultanic"])
        self.assertEqual(groups[1]["entry"]["p"], "adjective")

    def test_suffix_form_in_head_gives_derived_key(self):
        groups = one("AARONIC, -AL, [=a]-ron'ik, -al, _adj._ pertaining to Aaron.")
        keys = groups[0]["keys"]
        self.assertEqual(keys, ["aaronic", "aaronical"])

    def test_single_letter_headword_with_lower_case_text(self):
        e = main_entry("W the twenty-third letter of our alphabet.")
        self.assertEqual(e["w"], "w")
        self.assertEqual(e["s"][0]["d"], "the twenty-third letter of our alphabet")

    def test_accented_headword(self):
        self.assertEqual(main_entry("ÉTUDE, [=a]-tüd', _n._ a composition.")["w"], "étude")

    def test_running_text_that_is_not_an_entry_is_skipped(self):
        self.assertEqual(one("Under \"Road\":--\"plumb-level\", printed as \"plum-level\" in original."), [])


class Senses(unittest.TestCase):
    def test_colon_separates_senses(self):
        e = main_entry("ABANDON, a-ban'dun, _v.t._ to give up: to desert: to yield (one's self).")
        self.assertEqual([s["d"] for s in e["s"]], ["to give up", "to desert", "to yield (one's self)"])

    def test_part_of_speech_verb_gives_transitive_label(self):
        e = main_entry("ABASE, a-b[=a]s', _v.t._ to cast down.")
        self.assertEqual(e["p"], "verb")
        self.assertEqual(e["s"][0]["t"], ["transitive"])

    def test_intransitive_label(self):
        e = main_entry("ABATE, a-b[=a]t', _v.i._ to grow less.")
        self.assertEqual(e["s"][0]["t"], ["intransitive"])

    def test_leading_source_label_is_written_out(self):
        e = main_entry("SCOPIOUS, sk[=o]'pi-us, _adj._ (_obs._) spacious.")
        self.assertEqual(e["s"][0]["t"], ["obsolete"])
        self.assertEqual(e["s"][0]["d"], "spacious")

    def test_label_applies_to_its_own_sense_only(self):
        e = main_entry("BIRR, bir, _n._ impetus: (_bot._) a plant: stress.")
        self.assertNotIn("t", e["s"][0])
        self.assertEqual(e["s"][1]["t"], ["botany"])

    def test_plural_and_other_written_out_labels(self):
        e = main_entry("PAGE, p[=a]j, _n._ (_pl._) young shoots: (_golf_) a hole.")
        self.assertEqual(e["s"][0]["t"], ["plural"])
        self.assertEqual(e["s"][0]["d"], "young shoots")

    def test_inline_illustration_is_removed(self):
        e = main_entry("ANVIL, an'vil, _n._ an iron block [Illustration] on which metal is beaten.")
        self.assertEqual(e["s"][0]["d"], "an iron block on which metal is beaten")

    def test_shakespeare_keeps_capital(self):
        e = main_entry("TOGE, t[=o]j, _n._ (_Shak._) a robe.")
        self.assertEqual(e["s"][0]["t"], ["Shakespeare"])

    def test_no_underscores_or_codes_in_text(self):
        e = main_entry("ABANDON, a-ban'dun, _v.t._ to yield (with _to_) freely.")
        self.assertEqual(e["s"][0]["d"], "to yield (with to) freely")

    def test_caps_references_become_lower_case(self):
        e = main_entry("SCAR'LET, skar'let, _n._ a colour (see SCARLET-FEVER).")
        self.assertEqual(e["s"][0]["d"], "a colour (see scarlet-fever)")

    def test_double_dash_inside_definition_is_en_dash(self):
        e = main_entry("ROD, rod, _n._ a bar--a stick.")
        self.assertEqual(e["s"][0]["d"], "a bar\u2013a stick")

    def test_definition_is_clipped_to_1500_characters(self):
        e = main_entry("LONG, long, _n._ " + "word " * 500 + ".")
        self.assertLessEqual(len(e["s"][0]["d"]), 1500)

    def test_etymology_is_origin_with_from_for_double_dash(self):
        e = main_entry("ABACUS, ab'a-kus, _n._ a board. [L.--Gr. _abax_, a board.]")
        self.assertEqual(e["o"], "L. from Gr. abax, a board.")
        self.assertEqual(e["s"][0]["d"], "a board")

    def test_multiple_parts_of_speech_use_the_first(self):
        e = main_entry("ABAFT, a-baft', _adv._ and _prep._ behind.")
        self.assertEqual(e["p"], "adverb")

    def test_plain_ampersand_c_is_etc(self):
        e = main_entry("ABACK, a-bak', _adv._ and so on, &c.")
        self.assertEqual(e["s"][0]["d"], "and so on, etc")


class Derived(unittest.TestCase):
    def test_derived_word_with_definition_is_own_entry(self):
        groups = one("ABANDON, a-ban'dun, _v.t._ to give up.--_n._ ABAN'DONMENT, act of abandoning.")
        derived = [g for g in groups if g["keys"] == ["abandonment"]]
        self.assertEqual(len(derived), 1)
        self.assertEqual(derived[0]["entry"]["p"], "noun")
        self.assertEqual(derived[0]["entry"]["s"][0]["d"], "act of abandoning")

    def test_derived_word_without_definition_is_key_of_main_entry(self):
        groups = one("ABATE, a-b[=a]t', _v.t._ to lessen.--_pl._ ABAT'ES.")
        self.assertIn("abates", groups[0]["keys"])
        self.assertEqual(len(groups), 1)

    def test_plural_group_gives_several_entries(self):
        groups = one("ABATE, a-b[=a]t', _v.t._ to lessen.--_adjs._ ABAT'ABLE, capable of abating; ABAT'ED, beaten down.")
        words = [g["keys"][0] for g in groups if g["entry"] is not None]
        self.assertEqual(words, ["abate", "abatable", "abated"])
        self.assertEqual(groups[-1]["entry"]["p"], "adjective")

    def test_phrase_with_definition_is_phrase_entry(self):
        groups = one("ABACK, a-bak', _adv._ at a loss.--TAKEN ABACK, taken by surprise.")
        phrase = next(g["entry"] for g in groups if g["keys"] == ["taken aback"])
        self.assertEqual(phrase["p"], "phrase")
        self.assertEqual(phrase["s"][0]["d"], "taken by surprise")

    def test_sense_group_with_new_part_of_speech_keeps_headword(self):
        groups = one("STAIN, stan, _v.t._ to colour.--_n._ a mark: a blemish.")
        self.assertEqual(groups[1]["keys"], ["stain"])
        self.assertEqual(groups[1]["entry"]["p"], "noun")

    def test_also_gives_key(self):
        groups = one("ABACUS, ab'a-kus, _n._ a board.--Also ABACIS'CUS.")
        self.assertEqual(groups[0]["keys"], ["abacus", "abaciscus"])

    def test_phrases_separated_by_semicolons_in_one_segment(self):
        groups = one("TEAR, tar, _v.t._ to rend.--TEAR AND WEAR (see WEAR); TEAR ONE'S SELF AWAY, to wrench oneself.")
        self.assertIn("tear and wear", groups[0]["keys"])
        away = next(g for g in groups if g["keys"] == ["tear one's self away"])
        self.assertEqual(away["entry"]["p"], "phrase")


class Cross(unittest.TestCase):
    def test_see_reference_becomes_key_of_target(self):
        recs = list(chambers.records_from_paragraphs([
            "ABACOT. See BYCOCKET.",
            "BYCOCKET, bi'kok-et, _n._ a hat.",
        ]))
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0][0], ["bycocket", "abacot"])

    def test_same_as_reference_with_part_of_speech(self):
        recs = list(chambers.records_from_paragraphs([
            "ABALIENATE, ab-[=a]l'yen-[=a]t, _v.t._ Same as ALIENATE.",
            "ALIENATE, [=a]l'yen-[=a]t, _v.t._ to transfer.",
        ]))
        self.assertEqual(recs[0][0], ["alienate", "abalienate"])

    def test_equals_sign_gives_alias(self):
        recs = list(chambers.records_from_paragraphs([
            "SABER=_Sabre_ (q.v.).",
            "SABRE, s[=a]'ber, _n._ a sword.",
        ]))
        self.assertEqual(recs[0][0], ["sabre", "saber"])

    def test_same_as_after_a_pronunciation_without_part_of_speech(self):
        recs = list(chambers.records_from_paragraphs([
            "SALIQUE, salik, or sa-l[=e]k'. Same as SALIC (see SALIAN).",
            "SALIC, s[=a]'lik, _adj._ Salian.",
        ]))
        self.assertEqual(recs[0][0], ["salic", "salique"])

    def test_see_with_an_italic_word(self):
        recs = list(chambers.records_from_paragraphs(["ADA. See _Edith_.", "EDITH, ed'ith, _n._ a woman's name."]))
        self.assertEqual(recs[0][0], ["edith", "ada"])

    def test_see_with_a_word_in_lower_or_mixed_case(self):
        recs = list(chambers.records_from_paragraphs([
            "WHANG. See Hoang.",
            "HOANG, h[=o]-ang', _n._ a river.",
        ]))
        self.assertEqual(recs[0][0], ["hoang", "whang"])

    def test_respelling_followed_by_comma_without_part_of_speech(self):
        e = main_entry("VAGROM, vāgrom, (_Shak._) Dogberry's spelling.")
        self.assertNotIn("vāgrom", e["s"][0]["d"])

    def test_reference_without_target_is_dropped(self):
        self.assertEqual(list(chambers.records_from_paragraphs(["ABACOT. See NOWHERE."])), [])


class Continuation(unittest.TestCase):
    def test_etymology_split_by_an_illustration_is_joined(self):
        recs = list(chambers.records_from_paragraphs([
            "ALPHABET, al'fa-bet, _n._ the letters of a language. [Gr. _alpha_, _beta_,",
            "[Illustration]",
            "ALPHABET.]",
        ]))
        self.assertEqual(len(recs), 1)
        self.assertIn("Gr. alpha, beta,", recs[0][1]["o"])


class Repairs(unittest.TestCase):
    def test_double_dash_after_a_parenthesis_the_source_never_closed_still_splits(self):
        groups = one("BAILIFF, b[=a]l'if, _n._ formerly an officer (e.g. High-bailiff, also the bailly: an agent.--_n._ BAIL'IWICK, the jurisdiction. [O. Fr.]")
        self.assertEqual([g["keys"][0] for g in groups], ["bailiff", "bailiwick"])

    def test_double_dash_inside_parentheses_is_a_dash_unless_it_starts_a_part_of_speech(self):
        groups = one("ANCOME, ang'kum, _n._ (_prov._--Scot. _income_) a small swelling.")
        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["entry"]["s"][0]["d"], "(prov.\u2013Scot. income) a small swelling")

    def test_headword_does_not_take_a_double_dash(self):
        groups = one("BISHOP--'Your Lordship,' the form of address in writing.")
        self.assertEqual(groups[0]["keys"], ["bishop"])
        self.assertFalse(groups[0]["entry"]["s"][0]["d"].startswith("\u2013"))

    def test_derived_word_does_not_take_the_etymology_of_the_paragraph(self):
        groups = one("TAKE, t[=a]k, _v.t._ to seize.--TAKE UP, to lift. [M. E. _taken_.]")
        derived = next(g for g in groups if g["keys"] == ["take up"])
        self.assertNotIn("o", derived["entry"])
        self.assertEqual(groups[0]["entry"]["o"], "M. E. taken.")

    def test_superscript_braces_are_removed(self):
        e = main_entry("EXPONENT, ek-s[=o]'nent, _n._ the power, as 5^{_x_} = 800.")
        self.assertEqual(e["s"][0]["d"], "the power, as 5^x = 800")

    def test_asterisk_symbol_is_written_out(self):
        e = main_entry("STAR, st[=a]r, _n._ a mark marked thus *.")
        self.assertEqual(e["s"][0]["d"], "a mark marked thus asterisk")

    def test_less_than_sign_typo_is_a_comma(self):
        e = main_entry("NAZARETH, naz'a-reth, _n._ Jesus of Nazareth< King.")
        self.assertEqual(e["s"][0]["d"], "Jesus of Nazareth, King")


class Forms(unittest.TestCase):
    def test_italic_variant_before_part_of_speech_is_skipped(self):
        e = main_entry("SHAWM, SHALM, _shawm_, _n._ a musical instrument.")
        self.assertEqual(e["p"], "noun")
        self.assertEqual(e["s"][0]["d"], "a musical instrument")

    def test_participle_forms_are_keys_not_senses(self):
        groups = one("COMPLOT, kom'plot, _n._ a conspiracy.--_pr.p._ complot'ting; _pa.p._ complot'ted.")
        self.assertEqual(len(groups), 1)
        self.assertIn("complotting", groups[0]["keys"])
        self.assertIn("complotted", groups[0]["keys"])

    def test_colon_before_a_quote_mark_does_not_split_a_sense(self):
        e = main_entry("GOOD, good, _adj._ serious, as in 'good earnest:' not small.")
        self.assertEqual(len(e["s"]), 1)

    def test_accent_apostrophe_inside_a_definition_is_removed(self):
        e = main_entry("FORGO, f[=o]r-g[=o]', _v.t._ to go before, chiefly used in its _pr.p._ foreg[=o]'ing.")
        self.assertIn("foregō ing".replace(" ", ""), e["s"][0]["d"])
        self.assertIn("foregōing", e["s"][0]["d"])


class Examples(unittest.TestCase):
    def test_quoted_sentence_is_an_example(self):
        e = main_entry("BABBLE, bab'l, _v.i._ to talk foolishly (_Shak._) 'A babbled of green fields.'")
        self.assertEqual(e["s"][0]["d"], "to talk foolishly")
        self.assertEqual(e["s"][0]["t"], ["Shakespeare", "intransitive"])
        self.assertEqual(e["s"][0]["x"], ["A babbled of green fields."])

    def test_short_quote_or_quote_with_colon_is_not_an_example(self):
        e = main_entry("GOOD, good, _adj._ serious, as in 'good earnest:' not small, as in 'good deal'.")
        self.assertNotIn("x", e["s"][0])

    def test_at_most_two_examples_per_sense(self):
        e = main_entry("TEST, test, _n._ a trial. 'One is here.' 'Two is here.' 'Three is here.'")
        self.assertLessEqual(len(e["s"][0].get("x", [])), 2)


class Records(unittest.TestCase):
    def test_records_reads_folder_and_skips_front_matter(self):
        text = (
            "*** START OF THE PROJECT GUTENBERG EBOOK\r\n\r\n"
            "PREFACE.\r\n\r\nThis is the preface.\r\n\r\n"
            "CHAMBERS'S\r\nTWENTIETH CENTURY\r\nDICTIONARY.\r\n\r\n"
            "ABACUS, ab'a-kus, _n._ a counting-frame.\r\n\r\n"
            "*** END OF THE PROJECT GUTENBERG EBOOK\r\n"
        )
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "pg1.txt"), "w", encoding="utf-8", newline="") as f:
                f.write(text)
            recs = list(chambers.records(d))
        self.assertEqual([k for k, _ in recs], [["abacus"]])
        self.assertEqual(recs[0][1]["s"][0]["d"], "a counting-frame")

    def test_output_has_no_mark_up(self):
        recs = list(chambers.records_from_paragraphs([
            "ABACUS, ab'a-kus, _n._ a counting-frame (_archit._) or board. [L.--Gr. _abax_.]",
        ]))
        text = " ".join(_strings(recs))
        for bad in ("_", "[=", "--", "[", "]"):
            self.assertNotIn(bad, text)


class Fixes(unittest.TestCase):
    def test_respelling_with_italic_letters_is_pronunciation(self):
        e = main_entry("ALTOGETHER, awl-too-ge_th_'[.e]r, _adv._ wholly.")
        self.assertEqual(e["p"], "adverb")
        self.assertEqual(e["s"][0]["d"], "wholly")
        self.assertNotIn("_", e["i"])

    def test_respelling_with_brackets_is_pronunciation(self):
        e = main_entry("ARCH, \u00e4rch (\u00e4rk in _archangel_), _adj._ chief.")
        self.assertEqual(e["p"], "adjective")
        self.assertEqual(e["s"][0]["d"], "chief")

    def test_respelling_with_a_note_of_inflections_keeps_part_of_speech(self):
        e = main_entry("RICH, rich (_comp._ RICH'ER, _superl._ RICH'EST), _adj._ abounding in possessions: wealthy.")
        self.assertEqual(e["p"], "adjective")
        self.assertEqual(e["i"], "rich")
        self.assertEqual(e["s"][0]["d"], "abounding in possessions")

    def test_respelling_with_comma_or_second_headword_keeps_part_of_speech(self):
        e = main_entry("CURVILINEAR, kur-vi-lin'i-ar, CURVILINEAL, kur-vi-lin'i-al, _adj._ bounded by curved lines.")
        self.assertEqual(e["p"], "adjective")
        self.assertEqual(e["s"][0]["d"], "bounded by curved lines")
        e = main_entry("EUCLIDEAN, [=u]-klid'e-an, or [=u]-kli-d[=e]'an, _adj._ pertaining to Euclid.")
        self.assertEqual(e["p"], "adjective")

    def test_note_in_brackets_after_headword_is_not_a_definition(self):
        e = main_entry("CAR (old form CARR), kär, _n._ a vehicle moved on wheels.")
        self.assertEqual(e["p"], "noun")
        self.assertEqual(e["s"][0]["d"], "a vehicle moved on wheels")

    def test_also_with_italic_words_gives_keys(self):
        groups = one("MOORVA, m[=oo]r'va, _n._ an East Indian silky fibre for cordage.--Also _Marool_, _Bowstring-hemp_.")
        self.assertIn("marool", groups[0]["keys"])
        self.assertIn("bowstring-hemp", groups[0]["keys"])
        self.assertEqual(len(groups), 1)

    def test_double_dot_in_part_of_speech_is_a_typo_for_one_dot(self):
        e = main_entry("SCRUNCH, skrunsh, _v.t.._ to crunch: to crush.")
        self.assertEqual(e["p"], "verb")
        self.assertEqual(e["s"][0]["d"], "to crunch")
        self.assertEqual(e["s"][0]["t"], ["transitive"])

    def test_second_part_of_speech_after_respelling_is_not_a_sense(self):
        e = main_entry("ABAFT, a-baft', _adv._ and _prep._ on the aft part of a ship: behind.")
        self.assertEqual(e["p"], "adverb")
        self.assertEqual([s["d"] for s in e["s"]], ["on the aft part of a ship", "behind"])
        groups = one("EMPLASTER, em-plas't[.e]r, _n._ and _v._ same as PLASTER.")
        self.assertEqual(groups[0]["alias"], "plaster")
        self.assertEqual(groups[0]["keys"], ["emplaster"])

    def test_mark_after_headword_is_not_in_the_sense(self):
        e = main_entry("PANEM ET CIRCENSES! (L.), [give us] bread and circus-games! [the cry of the Roman populace].")
        self.assertFalse(e["s"][0]["d"].startswith("!"))
        self.assertEqual(e["s"][0]["t"], ["Latin"])

    def test_dotted_part_of_speech_in_plain_type_after_double_dash(self):
        groups = one("TRUNDLE, trun'dl, _n._ a wheel.--v.t to roll, as on wheels.")
        verb = next(g["entry"] for g in groups if g["entry"] is not None and g["entry"]["p"] == "verb")
        self.assertEqual(verb["s"][0]["d"], "to roll, as on wheels")

    def test_second_headword_with_its_own_respelling_is_a_key(self):
        e = one("GUARANTEE, gar-an-t[=e]', GUARANTY, gar'an-ti, _n._ a warrant or surety.")
        self.assertEqual(e[0]["keys"], ["guarantee", "guaranty"])
        self.assertEqual(e[0]["entry"]["i"], "gar-an-tē'")
        self.assertEqual(e[0]["entry"]["p"], "noun")

    def test_abbreviation_with_a_dash_is_one_headword(self):
        e = one("ATT.-GEN. Attorney-general.")
        self.assertEqual(e[0]["keys"], ["att.-gen."])
        self.assertEqual(e[0]["entry"]["s"][0]["d"], "Attorney-general")

    def test_part_of_speech_sense_after_derived_word_belongs_to_it(self):
        groups = one("SERPENT, s[.e]r'pent, _n._ a snake.--_adjs._ SER'PENTINE, winding: crooked.--_n._ a firework: "
                     "a mineral.--_v.i._ to wind.")
        noun = next(g["entry"] for g in groups if g["keys"] == ["serpentine"] and g["entry"]["p"] == "noun")
        self.assertEqual([s["d"] for s in noun["s"]], ["a firework", "a mineral"])
        verb = next(g["entry"] for g in groups if g["keys"] == ["serpentine"] and g["entry"]["p"] == "verb")
        self.assertEqual(verb["s"][0]["d"], "to wind")
        head = next(g["entry"] for g in groups if g["keys"][0] == "serpent")
        self.assertEqual([s["d"] for s in head["s"]], ["a snake"])

    def test_dash_item_replaces_last_part_of_hyphenated_word(self):
        groups = one("SHOP, shop, _n._ a building.--_ns._ SHOP'-BOY, -GIRL, a boy or girl employed in a shop.")
        derived = next(g for g in groups if "shop-girl" in g["keys"])
        self.assertIn("shop-boy", derived["keys"])
        self.assertEqual(derived["entry"]["s"][0]["d"], "a boy or girl employed in a shop")

    def test_dash_item_with_suffix_is_appended_to_plain_word(self):
        self.assertIn("aaronical", one("AARONIC, -AL, a-ron'ik, _adj._ of Aaron.")[0]["keys"])

    def test_possessive_apostrophe_is_kept_in_keys(self):
        groups = one("SERPENT, s[.e]r'pent, _n._ a snake.--SER'PENT'S-TONGUE, the adder's-tongue fern.")
        self.assertIn("serpent's-tongue", groups[-1]["keys"])
        self.assertEqual(groups[-1]["entry"]["s"][0]["d"], "the adder's-tongue fern")

    def test_possessive_apostrophe_is_kept_in_a_definition(self):
        e = main_entry("TAKE, tak, _v.t._ to hold: to keep ONE'S counsel.")
        self.assertEqual(e["s"][1]["d"], "to keep one's counsel")

    def test_fold_removes_stress_marks_but_not_possessive(self):
        self.assertEqual(chambers.fold("SER'PENT'S-TONGUE"), "serpent's-tongue")
        self.assertEqual(chambers.fold("ONE'S"), "one's")
        self.assertEqual(chambers.fold("BUR'DENOUS"), "burdenous")


if __name__ == "__main__":
    unittest.main()
