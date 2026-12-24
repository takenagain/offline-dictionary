"""Tests for build_reference.py. Needs orjson: uv run --with orjson python -m unittest discover tools/dictionaries/tests"""
import json
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import build_packs  # noqa: E402
import build_reference  # noqa: E402
from sources.common import entry, sense  # noqa: E402


def explained(word, meaning="a meaning"):
    return entry(word, [sense(meaning)])


class ByKey(unittest.TestCase):
    def test_the_entry_stands_under_its_first_key_and_the_other_keys_lead_to_it(self):
        abandon = explained("abandon")
        self.assertEqual({"abandon": {"e": [abandon]}, "abandonment": {"f": ["abandon"]}},
                         build_reference.by_key([(["Abandon", "abandonment"], abandon)]))

    def test_entries_with_the_same_word_stay_in_the_order_of_the_book(self):
        first, second = explained("post", "a pole"), explained("Post", "the mail")
        self.assertEqual({"post": {"e": [first, second]}}, build_reference.by_key([(["post"], first), (["Post"], second)]))

    def test_a_word_can_have_an_entry_and_lead_to_another_one(self):
        clock, clockwise = explained("clock"), explained("clockwise")
        got = build_reference.by_key([(["clock", "clockwise"], clock), (["clockwise"], clockwise)])
        self.assertEqual({"e": [clockwise], "f": ["clock"]}, got["clockwise"])

    def test_an_entry_does_not_lead_to_itself(self):
        rod = explained("Aaron's rod")
        self.assertEqual({"aaron's rod": {"e": [rod]}}, build_reference.by_key([(["Aaron's rod", "Aaron’s rod"], rod)]))

    def test_a_word_leads_to_an_entry_only_once(self):
        gaol = explained("gaol")
        self.assertEqual(["gaol"], build_reference.by_key([(["gaol", "jail"], gaol), (["gaol", "jail"], gaol)])["jail"]["f"])


class WithForms(unittest.TestCase):
    def test_an_inflected_form_leads_to_the_words_that_the_dictionary_has(self):
        recs = {"run": {"e": [explained("run")]}}
        build_reference.add_forms(recs, [("ran", ["run", "rin"]), ("oxen", ["ox"])])
        self.assertEqual({"f": ["run"]}, recs["ran"])
        self.assertNotIn("oxen", recs)

    def test_a_form_of_another_spelling_leads_to_the_entry_itself(self):
        recs = {"colour": {"e": [explained("colour")]}, "color": {"f": ["colour"]}}
        build_reference.add_forms(recs, [("colors", ["color"])])
        self.assertEqual({"f": ["colour"]}, recs["colors"])

    def test_the_references_of_the_dictionary_come_first(self):
        recs = {"see": {"e": [explained("see")]}, "saw": {"e": [explained("saw")], "f": ["sawyer"]}, "sawyer": {"e": [explained("sawyer")]}}
        build_reference.add_forms(recs, [("saw", ["see", "sawyer", "saw"])])
        self.assertEqual(["sawyer", "see"], recs["saw"]["f"])

    def test_a_word_leads_to_six_entries_at_most(self):
        lemmas = [f"word{n}" for n in range(8)]
        recs = {word: {"e": [explained(word)]} for word in lemmas}
        build_reference.add_forms(recs, [("form", lemmas)])
        self.assertEqual(lemmas[:6], recs["form"]["f"])


class WithClosedSpellings(unittest.TestCase):
    KNOWN = {"goodbye", "good-bye", "bedrock", "email client", "getatable", "ness", "recover", "color"}

    def closed(self, recs):
        build_reference.add_closed(recs, self.KNOWN)
        return recs

    def test_the_spelling_of_today_leads_to_the_one_of_the_book(self):
        recs = self.closed({key: {"e": [explained(key)]} for key in ("good-bye", "bed rock", "e-mail client", "get-at-able")})
        self.assertEqual({"goodbye": ["good-bye"], "bedrock": ["bed rock"], "email client": ["e-mail client"], "getatable": ["get-at-able"]},
                         {key: rec["f"] for key, rec in recs.items() if "f" in rec})

    def test_a_word_that_the_book_has_stays_as_it_is(self):
        recs = self.closed({"re-cover": {"e": [explained("re-cover")]}, "recover": {"e": [explained("recover")]}})
        self.assertNotIn("f", recs["recover"])

    def test_only_known_words_and_no_parts_of_words(self):
        self.assertEqual({"-ness", "blue funk"}, set(self.closed({"-ness": {"e": [explained("-ness")]}, "blue funk": {"e": [explained("blue funk")]}})))

    def test_a_reference_leads_to_the_entry_itself(self):
        self.assertEqual({"f": ["colour"]}, self.closed({"colour": {"e": [explained("colour")]}, "col-or": {"f": ["colour"]}})["color"])


class ReadPack(unittest.TestCase):
    def test_keys_and_forms_of_a_pack(self):
        with tempfile.TemporaryDirectory() as out:
            recs = {"run": {"e": [explained("run")]}, "ran": {"f": ["run"]}}
            build_packs.write_pack(recs, {"id": "wiktionary-en", "version": "1"}, out, "https://example.org")
            pack = os.path.join(out, "unpacked", "wiktionary-en")
            self.assertEqual([("ran", ["run"]), ("run", [])], list(build_reference.keys_and_lemmas(pack)))


class Build(unittest.TestCase):
    ROGET = "#1. Existence.-- N. existence, being, entity.\n     V. exist, be; have being.\n"

    def test_a_pack_and_its_line_in_the_catalogue(self):
        with tempfile.TemporaryDirectory() as folder:
            sources, out = os.path.join(folder, "sources"), os.path.join(folder, "out")
            os.makedirs(os.path.join(sources, "roget-1911"))
            with open(os.path.join(sources, "roget-1911", "roget13a.txt"), "w", encoding="utf-8") as f:
                f.write(self.ROGET)
            made = build_reference.build(["roget-1911"], sources, [("entities", ["entity"]), ("entity", []), ("havebeing", [])], out, "https://example.org/x", "2026-12-24")
            self.assertEqual(["roget-1911"], [pack["id"] for pack in made])
            self.assertEqual("https://example.org/x/roget-1911.zip", made[0]["url"])
            self.assertEqual("2026-12-24", made[0]["version"])
            self.assertEqual("Public domain", made[0]["license"])
            self.assertNotIn("module", made[0])
            with zipfile.ZipFile(os.path.join(out, "roget-1911.zip")) as z:
                self.assertEqual(["b0000.json.gz", "manifest.json"], sorted(z.namelist()))
                self.assertEqual("en", json.loads(z.read("manifest.json"))["language"])
            pack = dict(build_reference.keys_and_lemmas(os.path.join(out, "unpacked", "roget-1911")))
            self.assertEqual(["entity"], pack["entities"])
            self.assertIn("existence", pack)
            self.assertEqual(["have being"], pack["havebeing"])

    def test_every_pack_names_its_parser_and_its_credit(self):
        for pack, about in build_reference.PACKS.items():
            self.assertRegex(pack, r"^[a-z0-9-]+$")
            self.assertTrue(os.path.exists(os.path.join(os.path.dirname(build_reference.__file__), "sources", about["module"] + ".py")), pack)
            for field in ("name", "license", "attribution", "sourceUrl"):
                self.assertTrue(about[field], f"{pack}: {field}")


class Catalogue(unittest.TestCase):
    def test_the_reference_dictionaries_come_after_the_packs_of_the_month(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "reference.json")
            with open(path, "w", encoding="utf-8") as f:
                json.dump([{"id": "gcide"}, {"id": "roget-1911"}], f)
            self.assertEqual({"format": 1, "packs": [{"id": "wordnet-en"}, {"id": "gcide"}, {"id": "roget-1911"}]},
                             build_packs.catalogue([{"id": "wordnet-en"}], path))


if __name__ == "__main__":
    unittest.main()
