"""Tests for sources/gcide.py. Fixtures are made up in the format of the GCIDE files."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sources import gcide  # noqa: E402

ABBREVIATIONS = gcide.parse_abbreviations(
    "Bot.          ----------    Botany, botanical\n"
    "Mar.          ----------    Maritime\n"
    "Naut.         ----------    Nautical\n"
    "Zo\\'94l.      ----------    Zo\\'94logy\n"
    "Polit.        ----------    Political\n"
    "Prov. Eng.    ----------    Provincial English\n"
    "Scot.         ----------    Scotland\n"
    "Eng.          ----------    England, English\n"
    "R. C. Ch.     ----------    Roman Catholic Church\n"
    "Rom. Antiq.   ----------    Roman Aniquities\n"
    "Cant.         ----------    Canticles (Song of Solomon)\n"
)
SOURCE = "[<source>1913 Webster</source>]"


def parse(text):
    return list(gcide.parse_text(text, ABBREVIATIONS))


def only(text):
    records = parse(text)
    assert len(records) == 1, records
    return records[0]


class Entities(unittest.TestCase):
    def test_entities_and_escapes_become_unicode(self):
        _, e = only("<p><ent>Caf</ent><br/ <pos>n.</pos> <sn>1.</sn> <def>Caf\\'94 <acr/b <ait/x <br/ <?/ "
                    "<nosuch/ end.</def></p>")
        self.assertEqual(e["s"][0]["d"], "Cafö ăb ax end.")

    def test_unreadable_character_placeholder_is_left_out(self):
        _, e = only("<p><ent>Abc</ent><br/ <ety>[L. <?/ and <ets>x</ets>.]</ety> <sn>1.</sn> "
                    "<def>To <?/ go.</def></p>")
        self.assertEqual(e["o"], "L. and x.")
        self.assertEqual(e["s"][0]["d"], "To go.")

    def test_comments_are_removed(self):
        _, e = only("<p><ent>A</ent><br/ <sn>1.</sn> <def>A <-- p. 12 --> B.</def></p>")
        self.assertEqual(e["s"][0]["d"], "A B.")

    def test_unclosed_tags_end_with_their_paragraph(self):
        records = parse("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>To go.<p><ent>Abd</ent><br/ <def>To stay.</def></p>")
        self.assertEqual([keys for keys, _ in records], [["Abc"], ["Abd"]])


class Keys(unittest.TestCase):
    def test_entries_keys_variants_and_derived_words(self):
        records = parse(
            "<p><ent>Blorf</ent><br/\n<ent>Blorfing</ent><br/\n<hw>Blorf</hw> <pos>v. t.</pos> "
            "<altsp>[Written also <asp>blorph</asp>.]</altsp> <sn>1.</sn> <def>To blorf.</def></p>\n"
            "<p><wordforms><wf>Blorf*ly</wf>, <pos>adv.</pos></wordforms><br/ [<source>x</source>]</p>")
        keys, e = records[0]
        self.assertEqual(keys, ["Blorf", "Blorfing", "blorph", "Blorfly"])
        self.assertEqual(e["w"], "Blorf")


class PartOfSpeech(unittest.TestCase):
    def test_parts_of_speech_and_transitivity(self):
        _, e = only("<p><ent>Blorf</ent><br/ <pos>v. t.</pos> <sn>1.</sn> <def>To blorf.</def></p>")
        self.assertEqual(e["p"], "verb")
        self.assertEqual(e["s"][0]["t"], ["transitive"])
        _, e = only("<p><ent>Run</ent><br/ <pos>v. i.</pos> <sn>1.</sn> <def>To run.</def></p>")
        self.assertEqual(e["s"][0]["t"], ["intransitive"])
        _, e = only("<p><ent>Run</ent><br/ <pos>v. t. & i.</pos> <sn>1.</sn> <def>To run.</def></p>")
        self.assertEqual((e["p"], "t" in e["s"][0]), ("verb", False))

    def test_plural_and_combined_parts_of_speech(self):
        _, e = only("<p><ent>Blorfs</ent><br/ <pos>n. pl.</pos> <def>Blorfs.</def></p>")
        self.assertEqual(e["p"], "plural noun")
        _, e = only("<p><ent>Blorfy</ent><br/ <pos>a. & n.</pos> <def>Blorfy.</def></p>")
        self.assertEqual(e["p"], "adjective")
        _, e = only("<p><ent>Blorfx</ent><br/ <pos>zz.</pos> <def>Blorfx.</def></p>")
        self.assertNotIn("p", e)


class Senses(unittest.TestCase):
    def test_numbered_and_lettered_senses_with_context_and_quotation(self):
        _, e = only(
            "<p><ent>Run</ent><br/ <pos>v. i.</pos> <sn>2.</sn> Of voluntary action: <sd>(a)</sd> "
            "<def>To go swiftly.</def><br/ " + SOURCE + "</p>\n"
            "<p><q>He ran <qex>fast</qex>.</q> <rj><qau>Chaucer.</qau></rj><br/ " + SOURCE + "</p>\n"
            "<p><sd>(b)</sd> <def>To flee.</def> <mark>[R.]</mark><br/ " + SOURCE + "</p>")
        self.assertEqual(e["s"][0], {"d": "To go swiftly.", "t": ["intransitive", "of voluntary action"],
                                     "x": ["He ran fast. (Chaucer)"]})
        self.assertEqual(e["s"][1], {"d": "To flee.", "t": ["intransitive", "of voluntary action", "rare"]})

    def test_labels_are_written_out_and_belong_to_the_right_sense(self):
        _, e = only(
            "<p><ent>Blorf</ent><br/ <sn>1.</sn> <fld>(Bot.)</fld> <def>A plant.</def> <sn>2.</sn> "
            "<mark>[Obs.]</mark> <def>An old thing.</def> <sn>3.</sn> <def>X.</def> "
            "<mark>[Prov. Eng.]</mark> " + SOURCE + "</p>")
        self.assertEqual([s.get("t") for s in e["s"]], [["botany"], ["obsolete"], ["provincial English"]])

    def test_maritime_law_label_from_two_abbreviations(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <fld>(Mar. Law)</fld> <def>At sea.</def></p>")
        self.assertEqual(e["s"][0]["t"], ["maritime law"])

    def test_examples_at_most_two_and_loose_quotations(self):
        _, e = only(
            "<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>Forsaken.</def> <ldquo/Your streams.<rdquo/ "
            "<rj><au>Thomson.</au></rj><br/ " + SOURCE + "</p>\n"
            "<p><q>One.</q> <rj><qau>A.</qau></rj></p>\n"
            "<p><q>Two.</q> <rj><qau>B.</qau></rj></p>\n"
            "<p><q>Three.</q> <rj><qau>C.</qau></rj></p>")
        self.assertEqual(e["s"][0]["x"], ["Your streams. (Thomson)", "One. (A)"])

    def test_example_phrases_inside_a_definition(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go <as>as, to <ex>go</ex> home</as>.</def></p>")
        self.assertEqual(e["s"][0]["d"], "To go.")
        self.assertEqual(e["s"][0]["x"], ["as, to go home"])


class SynonymsAndUsage(unittest.TestCase):
    def test_synonyms_antonyms_altnames_and_usage(self):
        _, e = only(
            "<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To <altname>quit</altname>.</def> "
            "<syn><b>Syn. --</b> Desert; forsake; quit.</syn> -- <usage>Forsake implies a break.</usage> "
            "<ant>Keep</ant>.</p>")
        self.assertEqual(e["y"], ["Desert", "forsake", "quit"])
        self.assertEqual(e["a"], ["Keep"])
        self.assertEqual(e["s"][0], {"d": "To quit.", "y": ["quit"]})
        self.assertEqual(e["s"][1], {"d": "Forsake implies a break.", "t": ["usage"]})


class Phrases(unittest.TestCase):
    def test_collocations_with_definitions_become_entries(self):
        records = parse(
            "<p><ent>Run</ent><br/ <pos>v. i.</pos> <sn>1.</sn> <def>To move.</def><br/ <cs>"
            "<col><b>As things run</b></col>, <cd>according to the usual order.</cd> -- "
            "<col><b>To let run</b></col> <fld>(Naut.)</fld>, <cd>to allow to pass.</cd></cs></p>")
        self.assertEqual([keys for keys, _ in records], [["Run"], ["As things run"], ["To let run"]])
        self.assertEqual(records[2][1], {"w": "To let run", "s": [{"d": "to allow to pass.", "t": ["nautical"]}]})

    def test_headword_placeholder_in_collocations(self):
        records = parse("<p><ent>Abandon</ent><br/ <sn>1.</sn> <def>To quit.</def><br/ <cs>"
                        "<col><b>\\'f7 ship</b></col>, <cd>to leave a vessel.</cd></cs></p>")
        self.assertEqual(records[1][0], ["Abandon ship"])


class SecondParts(unittest.TestCase):
    def test_def2_is_a_record_of_its_own(self):
        records = parse("<p><ent>Lamellar</ent><br/ <hw>Lam\"el*lar</hw> <pos>a.</pos> <def>Flat.</def> -- "
                        "<def2><hw>Lam\"el*lar*ly</hw>, <pos>adv.</pos> <def>In thin plates.</def></def2></p>")
        self.assertEqual(records[0][0], ["Lamellar"])
        self.assertEqual(records[0][1]["p"], "adjective")
        self.assertEqual(records[1][0], ["Lamellarly"])
        self.assertEqual(records[1][1]["p"], "adverb")
        self.assertEqual(records[1][1]["s"], [{"d": "In thin plates."}])


class Pronunciation(unittest.TestCase):
    def test_pronunciation_without_brackets_and_origin_without_brackets(self):
        _, e = only("<p><ent>Abandon</ent><br/ <hw>A*ban\"don</hw> <pr>(<adot/*b<acr/nd\")</pr>, <pos>v. t.</pos> "
                    "<ety>[Contracted from <ets>abandon</ets>.]</ety> <sn>1.</sn> <def>To quit.</def></p>")
        self.assertEqual(e["i"], "ȧ·bănd")
        self.assertEqual(e["o"], "Contracted from abandon.")

    def test_placeholder_pronunciation_is_left_out(self):
        _, e = only("<p><ent>Abc</ent><br/ <pr>(<?/)</pr>, <sn>1.</sn> <def>To go.</def></p>")
        self.assertNotIn("i", e)


class Dropped(unittest.TestCase):
    def test_editorial_and_source_markup_is_left_out(self):
        _, e = only("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>To go.</def> <note>Long text.</note> "
                    "<wns>[wns=1]</wns> <img> " + SOURCE + "</p>")
        self.assertEqual(e["s"], [{"d": "To go."}])


class Limits(unittest.TestCase):
    def test_definition_and_example_limits(self):
        long = "word " * 400
        _, e = only("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>" + long + "</def> <q>" + long + "</q> "
                    "<rj><qau>X.</qau></rj></p>")
        self.assertLessEqual(len(e["s"][0]["d"]), 1500)
        self.assertLessEqual(len(e["s"][0]["x"][0]), 250)


class Folder(unittest.TestCase):
    def test_records_reads_the_letter_files_and_the_abbreviations(self):
        with tempfile.TemporaryDirectory() as folder:
            with open(os.path.join(folder, "abbrevn.lst"), "w", encoding="latin-1") as f:
                f.write(ABBREVIATIONS_FILE)
            with open(os.path.join(folder, "CIDE.A"), "w", encoding="latin-1") as f:
                f.write("<p><ent>Abc</ent><br/ <pos>n.</pos> <fld>(Bot.)</fld> <def>A plant.</def></p>\n")
            with open(os.path.join(folder, "README"), "w", encoding="latin-1") as f:
                f.write("not a letter file")
            records = list(gcide.records(folder))
        self.assertEqual(records, [(["Abc"], {"w": "Abc", "p": "noun", "s": [{"d": "A plant.", "t": ["botany"]}]})])


class Regressions(unittest.TestCase):
    def test_collocations_that_run_over_a_paragraph_break_keep_their_labels(self):
        records = parse(
            "<p><ent>Love</ent><br/ <sn>1.</sn> <def>To like.</def><br/ <cs><p>"
            "<col><b>Love bird</b></col> <fld>(Zool.)</fld>, <cd>a parrot.</cd> -- <col><b>Love apple</b></col>, "
            "<cd>a fruit.</cd></cs></p>")
        self.assertEqual([keys for keys, _ in records], [["Love"], ["Love bird"], ["Love apple"]])
        self.assertEqual(records[0][1]["s"], [{"d": "To like."}])
        self.assertEqual(records[1][1]["s"], [{"d": "a parrot.", "t": ["zoology"]}])

    def test_notes_with_paragraph_tags_and_links_are_left_out(self):
        _, e = only("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>To go, see <a href=\"http://x.org/y\">it</a>.</def> "
                    "<note><p>Long note.</p></note> <sn>2.</sn> <def>To stay.</def></p>")
        self.assertEqual([s["d"] for s in e["s"]], ["To go, see it.", "To stay."])

    def test_origin_and_pronunciation_limits_and_references(self):
        _, e = only("<p><ent>Abc</ent><br/ <pr>(ar<ecr/s<ocr/, 277)</pr> <ety>[" + "L. " * 300 + "]</ety> "
                    "<sn>1.</sn> <def>To go.</def></p>")
        self.assertLessEqual(len(e["o"]), 500)
        self.assertNotIn("277", e["i"])


class LabelsWritten(unittest.TestCase):
    def label_of(self, fld):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> " + fld + " <def>A.</def></p>")
        return e["s"][0].get("t", [])

    def test_abbreviations_of_several_words_and_joined_labels(self):
        self.assertEqual(self.label_of("<fld>(Prov. Eng.)</fld>"), ["provincial English"])
        self.assertEqual(self.label_of("<mark>[Obs. or R.]</mark>"), ["obsolete or rare"])
        self.assertEqual(self.label_of("<fld>(Prov. Eng. & Scot.)</fld>"), ["provincial English and Scottish"])
        self.assertEqual(self.label_of("<fld>(R. C. Ch.)</fld>"), ["Roman Catholic church"])

    def test_words_without_a_dot_are_not_abbreviations(self):
        self.assertEqual(self.label_of("<fld>(Polit. Cant)</fld>"), ["political cant"])
        self.assertEqual(self.label_of("<mark>[Archaic Cant]</mark>"), ["archaic cant"])
        self.assertEqual(self.label_of("<fld>(Cant)</fld>"), ["cant"])

    def test_typo_of_the_abbreviation_file_is_corrected(self):
        self.assertEqual(self.label_of("<fld>(Rom. Antiq.)</fld>"), ["Roman antiquities"])

    def test_comma_inside_a_label_is_kept(self):
        self.assertEqual(self.label_of("<mark>[Local, U. S.]</mark>"), ["local, United States"])


class UsageAndSynonyms(unittest.TestCase):
    def test_usage_block_without_its_leading_dash(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def><br/ <syn><b>Syn.</b> -- Walk.</syn> "
                    "-- <usage>-- Blorf, Glorf.</usage></p>")
        self.assertEqual(e["s"][-1], {"d": "Blorf, Glorf.", "t": ["usage"]})

    def test_infinitive_mark_and_parenthesised_notes_in_synonyms(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def> "
                    "<syn><b>Syn. --</b> To give up; yield; tonic (vs. atonic).</syn></p>")
        self.assertEqual(e["y"], ["give up", "yield", "tonic"])

    def test_headword_in_its_own_synonym_list_is_left_out(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def> <syn><b>Syn.</b> -- Blorf, Glorf.</syn></p>")
        self.assertEqual(e["y"], ["Glorf"])

    def test_see_before_a_synonym_is_left_out(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def> <syn><b>Syn.</b> -- See Put.</syn></p>")
        self.assertEqual(e["y"], ["Put"])

    def test_chemical_names_in_a_synonym_list_are_not_split(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def> <syn><b>Syn. --</b> Epinephrine; "
                    "3,4-dihydroxy-1-[1-hydroxy-2-(methylamino)-ethyl]benzene.</syn></p>")
        self.assertEqual(e["y"], ["Epinephrine", "3,4-dihydroxy-1-[1-hydroxy-2-(methylamino)-ethyl]benzene"])

    def test_discussion_inside_a_synonym_list_becomes_the_last_sense(self):
        _, e = only("<p><ent>Blorf</ent><br/ <sn>1.</sn> <def>To go.</def> <syn><b>Syn.</b> -- To Abase, Debase. "
                    "These words agree in lowering. Debase has reference to <er>style</er>.</syn></p>")
        self.assertEqual(e["y"], ["Abase", "Debase"])
        self.assertEqual(e["s"][-1], {"d": "These words agree in lowering. Debase has reference to style.",
                                      "t": ["usage"]})


class DefinitionsOutsideEntries(unittest.TestCase):
    def test_definitions_with_the_collocation_tag_outside_a_phrase(self):
        records = parse("<p><ent>Palm off</ent><br/ <pos>v. t.</pos> <sd>(a)</sd> <cd>To dispose of fraudulently.</cd> "
                        "<sd>(b)</sd> <cd>To induce acceptance.</cd><br/ " + SOURCE + "</p>")
        self.assertEqual(records, [(["Palm off"], {"w": "Palm off", "p": "verb", "s": [
            {"d": "To dispose of fraudulently.", "t": ["transitive"]},
            {"d": "To induce acceptance.", "t": ["transitive"]}]})])



class Cleaning(unittest.TestCase):
    def test_separator_left_by_a_removed_label_is_dropped(self):
        _, e = only("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>An immovable packing; <fld>(Med.)</fld>, a lodgment.</def>"
                    "</p>")
        self.assertEqual(e["s"][0]["d"], "An immovable packing, a lodgment.")

    def test_definition_without_a_final_mark_ends_with_a_full_stop(self):
        _, e = only("<p><ent>Abc</ent><br/ <sn>1.</sn> <def>A cover; <as>as, a mask</as></def></p>")
        self.assertEqual(e["s"][0]["d"], "A cover.")

    def test_root_reference_number_is_left_out_of_the_origin(self):
        _, e = only("<p><ent>Abc</ent><br/ <ety>[AS. <ets>sew</ets>. <root/ 156. See <er>Sew</er>.]</ety> "
                    "<sn>1.</sn> <def>To go.</def></p>")
        self.assertEqual(e["o"], "AS. sew. See Sew.")


ABBREVIATIONS_FILE = (
    "Bot.          ----------    Botany, botanical\n"
    "Mar.          ----------    Maritime\n"
    "Naut.         ----------    Nautical\n"
)

if __name__ == "__main__":
    unittest.main()
