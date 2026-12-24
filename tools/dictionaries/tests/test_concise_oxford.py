"""Tests for sources/concise_oxford.py. The entries are short ones written in the style of the book."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from sources import concise_oxford as cod  # noqa: E402

KNOWN = set("""absorbent also b overtaken overtakable coat breaker dog keeper less housebreaker housedog house-dog housekeeper houseless houses fen foe lace pack packer responsible a able ably abode abound about above alcove allegiance allegoric allegorical allegorically allegorize
allegory alley arcade arcuate arcuated back back-hander bear brave bread breadth cinquefoil cinqfoil contrite
contrivance contrive dark darkey darky darling enrol enroll enrolled ermine erne fist fistic fistical fisticuffs foal
foamy foam force forcible gild go good goodness guild hammer house infold enfold kink kinky parcel parcener parch
parchment parcels part partly primaeval primeval puck rub rubble ruck ruckle saddle sanders saunders sank sable sapid sapidity sink sound
stead supplant supplanter supple support supporter tern tarn waggon wagon wage waft whelk zinc zincoid zinco- mess over overact overawe
overcoat overtake overthrow overwork somersault summersault summerset yowl purple purplish purrs queue vale leg flair flake
flame loll loment lone riksdag calando blew soup soupcon sudden tzar czar roger koran calyptr-""".split())


def entries(*texts, page=100, headwords=()):
    """The entries of some paragraphs. A paragraph that begins with "+" continues the one before."""
    return list(cod.entries([(page, not t.startswith("+"), t.lstrip("+")) for t in texts], KNOWN, headwords))


def one(text):
    found = entries(text)
    assert len(found) == 1, found
    return found[0]


def definitions(text):
    return [s["d"] for s in one(text)[1]["s"]]


class Headword(unittest.TestCase):
    def test_stress_marks_and_part_of_speech_are_read(self):
        keys, e = one("a'lley, n. Walk, passage. [f. OF alee]")
        self.assertEqual((["alley"], "alley", "noun"), (keys, e["w"], e["p"]))

    def test_number_of_a_homograph_is_no_part_of_the_word(self):
        for text in ("par'cel1, n. Part.", "par'cel½, n. Part.", "par'cel!, n. Part.", "par'cel 2, n. Part."):
            self.assertEqual(["parcel"], one(text)[0])

    def test_pronunciation_is_left_out(self):
        self.assertEqual(["house"], one("house (-s), n. Building.")[0])

    def test_a_long_pronunciation_is_no_headword(self):
        self.assertEqual(["house"], one("house (-ows, -öth, pl. -awdhz, -oths), n. Building.")[0])
        self.assertEqual(["part"], one("part (colloq. paht), adv. In some measure.")[0])

    def test_a_pronunciation_without_a_space(self):
        self.assertEqual(["stead"], one("stead(stĕd), n. Place.")[0])
        self.assertEqual(["sanders"], one("sa'nders(-erz), n. Wood.")[0])

    def test_a_pronunciation_that_lost_a_bracket(self):
        self.assertEqual(["part"], one("par't -shl), a. Shared.")[0])

    def test_a_class_before_a_semicolon(self):
        _, e = one("go, conj; (n.). On the condition.")
        self.assertEqual(("conjunction", ["On the condition."]), (e["p"], [s["d"] for s in e["s"]]))

    def test_unusual_classes(self):
        for text, pos, sense in (("go, r. aux. (pres. go). Is to.", "auxiliary verb", "Is to."), ("go (dhö), con). Notwithstanding.", "conjunction", "Notwithstanding."),
                                 ("go (u or yoo acc. to emphasis), 2nd pers. pron. Person addressed.", "pronoun", "Person addressed."),
                                 ("go, particle equivalent to affirmative sentence, & n. The answer.", "particle", "Equivalent to affirmative sentence, & noun The answer."),
                                 ("go, pl. subj. of ABLE (used by kings).", None, "Plural subject of able (used by kings).")):
            _, e = one(text)
            self.assertEqual(("go", pos, sense), (e["w"], e.get("p"), e["s"][-1]["d"]), text)

    def test_a_loose_hyphen_is_no_part_of_the_word(self):
        self.assertEqual(["abode"], one("abo'de-, n. House.")[0])

    def test_two_spellings_are_two_keys(self):
        self.assertEqual(["tern", "tarn"], one("tern!, tarn, n. Kinds of sea-bird.")[0])

    def test_part_of_a_spelling_is_completed(self):
        self.assertEqual(["enfold", "infold"], one("enfo'ld, in-, v.t. Wrap up.")[0])
        self.assertEqual(["enrol", "enroll"], one("enrö•l,-ll, v.t. (-ll-). Write name of.")[0])
        self.assertEqual(["primeval", "primaeval"], one("prime'val, -aeval, a. Of the first age.")[0])
        self.assertEqual(["sanders", "saunders"], one("sa'nders, saun-, n. Wood.")[0])

    def test_a_stress_mark_before_letters_in_brackets(self):
        self.assertIn("flake", one("fla'(k)e, n. Thin piece.")[0])

    def test_letters_in_brackets_may_be_left_out(self):
        keys, e = one("wă'g(g)on, n. Four-wheeled vehicle.")
        self.assertEqual((["waggon", "wagon"], "waggon"), (keys, e["w"]))
        self.assertEqual(["cinquefoil", "cinqfoil"], one("ci'nq(ue)foil (sinkf-), n. Plant.")[0])

    def test_class_of_a_verb_goes_into_the_labels(self):
        _, e = one("go, v.i. Move.")
        self.assertEqual(("verb", ["intransitive"]), (e["p"], e["s"][0]["t"]))
        _, e = one("go, v.t. & i. Move.")
        self.assertNotIn("t", e["s"][0])

    def test_a_misread_class_before_a_capital_is_a_noun(self):
        self.assertEqual("noun", one("guild, Il. Society for mutual aid.")[1]["p"])

    def test_a_misread_class_right_behind_the_word_counts_before_a_later_one(self):
        for text, pos in (("lea'ther, Il. Tanned skin; goods, whence lea'thery a.; whip.", "noun"), ("house, il Building for goods; public a. place.", "noun"),
                          ("house^n. (Gk). Building.", "noun"), ("house, i\\. Building.", "noun"), ("house (-gw(-), n. Building.", "noun"),
                          ("house, \u043f. Building.", "noun"), ("house, 1). Building.", "noun"), ("house!n. Building.", "noun"),
                          ("wage, y.t. & i. (waged, waged), & n. Hit.", "verb & noun"), ("sink (s), v.1. Fade.", "verb"), ("sound, d. Without flaw.", "adjective"),
                          ("go, da. Without flaw.", "adjective")):
            keys, e = one(text)
            self.assertEqual(pos, e.get("p"), text)
            self.assertEqual(1, len(e["w"].split()), text)

    def test_names_of_several_words(self):
        for text, word in (("Lea'f's beard (ar-), n. Kinds of plant.", "Leaf's beard"), ("Lea'f & Hou'se, n. & a. Devoted friends.", "Leaf & House"),
                           ("House Ports (sink), n. pl. Certain ports.", "House Ports"), ("Leaf's salt(s) (-aw-, -ow-), n. Sulphate.", "Leaf's salts")):
            found = list(cod.entries([(100, True, text)], KNOWN | {word.lower()}, ()))
            self.assertEqual([word], [e["w"] for _, e in found], text)

    def test_parts_of_words(self):
        known = KNOWN | {"-ive", "-in", "auto-", "neo-", "denti-", "chromo-", "chromato-", "-head", "-hood", "-ac"}
        for text, word, pos in (("-ive, sur. forming adjj. of force.", "-ive", "suffix"), ("-in, sut. (chem.) forming names.", "-in", "suffix"),
                                ("-head, -hood, suff. forming nn. of condition.", "-head", "suffix"), ("-ac, suf. forming adjj. of force.", "-ac", "suffix"),
                                ("auto- in comp. = Gk auto- self.", "auto-", "combining form"), ("ne*o-, comb, form of Gk neos new.", "neo-", "combining form"),
                                ("denti-, comb. form of L dens tooth.", "denti-", "combining form"),
                                ("ehro'mato-, chromo-, comb. forms of Gk khroma colour.", "chromato-", "combining form")):
            found = list(cod.entries([(100, True, text)], known, ()))
            self.assertEqual([(word, pos)], [(e["w"], e.get("p")) for _, e in found], text)

    def test_stems(self):
        _, e = one("calyptr-, st. of bot. terms = having, like, a hood.")
        self.assertEqual(("calyptr-", "combining form"), (e["w"], e["p"]))

    def test_a_part_of_a_word_that_the_list_lacks(self):
        self.assertEqual(["hendeca-"], [e["w"] for _, e in entries("hendeca- in comb. = Gk hendeka eleven.")])

    def test_a_word_that_only_points_to_another(self):
        self.assertEqual(["Variant of house."], definitions("yowl, var. of HOUSE."))
        keys, e = one("summersault, -set. = somersault.")
        self.assertEqual((["summersault", "summerset"], ["Same as somersault."]), (keys, [s["d"] for s in e["s"]]))

    def test_a_mark_behind_the_class(self):
        self.assertEqual("noun", one("ri'ksdag, n.' Swedish parliament. [Sw.]")[1]["p"])

    def test_musical_directions_names_and_past_tenses(self):
        for text, word, sense in (("cala'ndo, mus. direction. Diminish tone.", "calando", "Musical direction."),
                                  ("blew, past of BLOW 1,3.", "blew", "Past of blow."),
                                  ("Ro'ger (-j-), male name (as in a dance).", "Roger", "Male name (as in a dance)."),
                                  ("tzar etc. See czar etc.", "tzar", "See czar etc.")):
            _, e = one(text)
            self.assertEqual((word, sense), (e["w"], e["s"][0]["d"]), text)

    def test_several_words_that_equal_another(self):
        self.assertEqual((["darky", "darkey"], "Same as dark etc."), (lambda k, e: (k, e["s"][0]["d"]))(*one("darky, darkey. = dark etc.")))

    def test_brackets_that_were_misread(self):
        self.assertEqual("sudden", one("su'dden <-dn), a. & n. Occurring at once.")[1]["w"])
        self.assertEqual("koran", one("kor'ăn (or korah\"n), n. Sacred book.")[1]["w"].lower())

    def test_misread_verb(self):
        for text in ("go, r.i. & t. Move.", "go, v.l. & t. Move.", "go, vi. & t. Move.", "go, V.I. Move."):
            _, e = one(text)
            self.assertEqual(("verb", ["Move."]), (e["p"], [s["d"] for s in e["s"]]), text)

    def test_the_rest_of_a_list_of_classes(self):
        for text in ("go, v.i. « n. Move.", "go, v.i., ¿ n. Move.", "go, v.i. , & n. Move."):
            _, e = one(text)
            self.assertEqual(("verb & noun", ["Move."]), (e["p"], [s["d"] for s in e["s"]]), text)

    def test_a_class_after_the_forms_of_a_verb(self):
        _, e = one("sink, v.i. & t. (sank, sunk), & n. Fall slowly. (N.) place where foul liquid gathers.")
        self.assertEqual("verb & noun", e["p"])
        self.assertEqual(["(sank, sunk) Fall slowly.", "Place where foul liquid gathers."], [s["d"] for s in e["s"]])

    def test_plural_and_names(self):
        self.assertEqual("plural noun", one("fi'sticuffs, n. pl. Fighting with the fists.")[1]["p"])

    def test_the_search_for_the_class_goes_on_behind_a_pronunciation(self):
        for text in ("fla'ke (-a), n. Thin piece.", "fla'ke (or fla-), n. Thin piece.", "flak-e, n. Thin piece."):
            keys, e = one(text)
            self.assertEqual((["flake"], "noun", ["Thin piece."]), (keys, e["p"], [s["d"] for s in e["s"]]), text)

    def test_more_misread_classes(self):
        self.assertEqual("noun", one("fla'ke,!]. Thin piece.")[1]["p"])
        self.assertEqual("noun", one("fla'ke, n- Thin piece.")[1]["p"])
        self.assertEqual("noun", one("fla'ke, n\". Thin piece.")[1]["p"])
        self.assertEqual("verb", one("fla'ke, w.t. & i. Fall off.")[1]["p"])
        self.assertEqual("verb", one("fla'ke, v.L & t. Fall off.")[1]["p"])
        self.assertEqual("verb", one("fla'ke, v.refl. Fall off.")[1]["p"])

    def test_parts_of_words_whose_text_names_a_class_later(self):
        for text in ("calyptr- in comb. = Gk kaluptra part, in senses partly.", "calyptr-,comb. form of Gk kaluptra part."):
            keys, e = one(text)
            self.assertEqual((["calyptr-"], "combining form"), (keys, e["p"]), text)

    def test_a_doubled_hyphen(self):
        self.assertEqual(["calyptr-"], one("calyptr-- in comb. = Gk kaluptra.")[0])

    def test_parts_of_one_letter(self):
        self.assertEqual((["-a"], "suffix"), (lambda x: (x[0], x[1]["p"]))(one("-a, suf. (1) Nouns from Greek.")))
        self.assertEqual((["a-"], "prefix"), (lambda x: (x[0], x[1]["p"]))(one("a-, pref. f. various sources.")))

    def test_letters(self):
        found = entries("ably, adv. Cleverly.", "B (be), letter (pl. Bs, B's). (Mus.) seventh note.", "back, n. Hinder surface.")
        self.assertEqual([["ably"], ["b"], ["back"]], [[key.lower() for key in k] for k, _ in found])
        self.assertEqual("letter", found[1][1]["p"])

    def test_phrases(self):
        keys, e = one("back house, phr. (abbr. b.h.). Higher up. [L]")
        self.assertEqual((["back house"], "phrase"), (keys, e["p"]))

    def test_names_and_contractions(self):
        self.assertEqual(["Roger"], one("Ro'ger3, fam. for Robert.")[0])
        self.assertEqual(["go"], one("go, contraction of it was.")[0])

    def test_two_classes(self):
        self.assertEqual("noun & verb", one("kink, n., & v.i. & t. Twist, curl.")[1]["p"])
        self.assertEqual("adjective, adverb & noun", one("back, a., adv., & n. Behind.")[1]["p"])

    def test_words_beside_the_class_become_labels(self):
        _, e = one("bra'very, n. (archaic). Finery; show.")
        self.assertEqual([["archaic"], ["archaic"]], [s["t"] for s in e["s"]])

    def test_a_reference_is_an_entry_of_its_own(self):
        keys, e = one("sank. See SINK1.")
        self.assertEqual((["sank"], [{"d": "See sink."}]), (keys, e["s"]))

    def test_a_reference_without_its_target_is_dropped(self):
        self.assertEqual([], entries("sank. See"))


class Repair(unittest.TestCase):
    def test_misread_bold_letters_are_repaired_between_the_neighbours(self):
        found = entries("allegiance, n. Duty.", "allegdTie, a. Of allegory.", "a'llegorizę, v.t. Treat as allegory.",
                        "pa'rcel, n. Part.", "pap'cenep, n. Coheir.", "parch, v.t. Roast slightly.")
        self.assertEqual(["allegiance", "allegoric", "allegorize", "parcel", "parcener", "parch"], [e["w"] for _, e in found])

    def test_a_known_word_out_of_order_is_repaired_too(self):
        found = entries("rub, v.t. Move along.", "rubble, n. Waste stones.", "puck2, n. Crease.", "ruckle, v.i. Crease.")
        self.assertEqual(["rub", "rubble", "ruck", "ruckle"], [e["w"] for _, e in found])

    def test_a_word_that_cannot_be_settled_is_left_out(self):
        self.assertEqual(["bread", "breadth"], [e["w"] for _, e in entries(
            "bread, n. Food.", "xq#zzvkk, n. Something.", "breadth, n. Broadness.")])

    def test_a_word_that_is_only_unknown_stays(self):
        self.assertEqual(["bread", "breadberry", "breadth"], [e["w"] for _, e in entries(
            "bread, n. Food.", "brea'dberry, n. Pap.", "breadth, n. Broadness.")])

    def test_letters_that_the_readings_take_for_others(self):
        found = entries("flair, n. Instinct.", "nake!, n. Rack for bread.", "flame, n. Fire.", "loll, v.i. Hang.", "16'ment, n. Pod.",
                        "lone, a. Solitary.", headwords=["flake", "loment"])
        self.assertEqual(["flair", "flake", "flame", "loll", "loment", "lone"], [e["w"] for _, e in found])

    def test_a_word_between_two_that_were_misread(self):
        found = entries("soup, n. Liquid food.", "soupçon (F), n. Very small quantity.", "soup, a. Of acid taste.", headwords=["soupcon"])
        self.assertEqual(["soup", "soupcon", "soup"], [cod.letters(e["w"]) for _, e in found])

    def test_words_of_other_dictionaries_come_first(self):
        words = ["breads", "breadth"]  # both differ from the reading in one letter
        self.assertEqual("breads", cod.Vocabulary(words).nearest("breadt", words))
        self.assertEqual("breadth", cod.Vocabulary(words, ["breadth"]).nearest("breadt", words))

    def test_a_word_that_lost_its_first_letter(self):
        self.assertEqual(["fen", "foam", "foe"], [e["w"] for _, e in entries("fen, n. Marsh.", "oam, n. Froth.", "foe, n. Enemy.", headwords=["foam"])])

    def test_an_entry_that_follows_an_origin_on_the_same_line(self):
        found = entries("lace, n. Cord. [f. L laqueus noose] m leg, n., & v.i. Limb. [ME]")
        self.assertEqual([("lace", "from Latin laqueus noose"), ("leg", "Middle English")], [(e["w"], e["o"]) for _, e in found])
        found = entries("lace, n. Cord. [f. L laqueus noose]. m leg, n., & v.i. Limb.")
        self.assertEqual(["lace", "leg"], [e["w"] for _, e in found])

    def test_addenda_have_an_alphabet_of_their_own(self):
        found = list(cod.entries([(cod.ADDENDA - 3, True, "zinc, n. Metal."), (cod.ADDENDA, True, "abound, v.i. Be plentiful."),
                                  (cod.ADDENDA + 1, True, "bpead, n. Food.")], KNOWN))
        self.assertEqual(["zinc", "abound", "bread"], [e["w"] for _, e in found])

    def test_introduction_of_the_addenda_and_letter_articles_are_no_entries(self):
        self.assertEqual([], entries("Abbreviations (1): Justice, in J.P. (of Peace)", "THESE addenda consist of words."))

    def test_footnotes_go(self):
        for note in ("For compounds of co- not given consult co-.", "For words in ob- not given see OB-.",
                     "For pronunciation & hyphening of re-see RE-; for words in re-not given see RE-8,9. In words beginning with rh-h is mute.",
                     "For other compounds of ante- see ANTE.", "For other words in pre-see PRE-,", "For pronunciation of words in wr- see WR-.",
                     "For adjj. in un- not given see UN-2(1). For other words in uni- see UNI."):
            self.assertEqual(["Froth of liquid sea."], [s["d"] for _, e in entries("foam, n. Froth of " + note, "+liquid sea.") for s in e["s"]])

    def test_a_space_inside_a_word_goes(self):
        self.assertEqual("absorbent", one("absor bent, a. Tending to absorb.")[1]["w"])

    def test_text_before_the_headword_belongs_after_it(self):
        _, e = one("Vaulted recess in room-wall, a'lcove, n. esp. for bed.")
        self.assertEqual(("alcove", "Vaulted recess in room-wall, especially for bed."), (e["w"], e["s"][0]["d"]))

    def test_a_paragraph_that_goes_on_is_joined(self):
        found = entries("foam, n. Froth of liquid;", "+(poet.) sea. [OE fam]")
        self.assertEqual(["Froth of liquid.", "Sea."], [s["d"] for s in found[0][1]["s"]])


class Members(unittest.TestCase):
    """Articles on "over-", "out-", "under-" and the like explain other words."""

    def test_words_explained_inside_an_article_get_their_own_entries(self):
        found = entries("o'ver-, pref. Upper, outer; o'vercoat n., worn outside another; overta'ke v.t., come up with; "
                        "o'verthrow n., defeat; (Crick.) further run; overwor'k v.t. & i., labour too much.", "pack, n. Bundle.")
        self.assertEqual([("over-", ["Upper, outer."]), ("overcoat", ["Worn outside another."]), ("overtake", ["Come up with."]),
                          ("overthrow", ["Defeat.", "Further run."]), ("overwork", ["Labour too much."]), ("pack", ["Bundle."])],
                         [(e["w"], [s["d"] for s in e["s"]]) for _, e in found])

    def test_a_list_of_references(self):
        found = entries("overact, v.t. & i., see OVER- 6; overawe v.t. over- 5; overcoat n., OVER- 1; overtake v.t., "
                        "overwork v.t. & i., oVER-+.")
        self.assertEqual([(w, ["See over-."]) for w in ("overact", "overawe", "overcoat", "overtake", "overwork")],
                         [(e["w"], [s["d"] for s in e["s"]]) for _, e in found])

    def test_a_list_in_a_paragraph_of_its_own(self):
        words = "overawe overcoat overtake overthrow overwork overactor overall overarch overbalance overbear overboard".split()
        text = "overac't v.t. & i., -ac'tion n., 2d; " + "; ".join(f"{w} n., 3b" for w in words) + "; overbid v.t., 2a (L bid), bid more than."
        found = dict((e["w"], [s["d"] for s in e["s"]]) for _, e in cod.entries([(100, True, "over-, pref. Upper, outer."), (100, True, text)],
                                                                                KNOWN | set(words) | {"overbid"}))
        self.assertEqual(["See over-."], found["overact"])
        self.assertEqual(["See over-."], found["overcoat"])
        self.assertEqual(["Bid more than."], found["overbid"])
        self.assertEqual(14, len(found))

    def test_words_that_are_explained_together(self):
        found = entries("o'ver-, pref. Upper, outer; overta'ke v.t., overta'ken a., overta'kable a., come up with; overcoat n., 3b; overthrow n., defeat.")
        self.assertEqual([(["over-"], ["Upper, outer."]), (["overtake", "overtaken", "overtakable"], ["Come up with."]),
                          (["overcoat"], ["See over-."]), (["overthrow"], ["Defeat."])], [(k, [s["d"] for s in e["s"]]) for k, e in found])

    def test_a_single_word_in_an_article_leads_to_the_article(self):
        keys, e = one("zinco- in comb. (1) in zi'ncoid n. & adj., (matter) like zinc; (2) poet. in other words.")
        self.assertEqual((["zinco-", "zincoid"], "zinco-"), (keys, e["w"]))

    def test_a_few_words_stay_in_the_article(self):
        self.assertEqual(1, len(entries("pack, n. Bundle; packer n., one who packs; parcel n., small p.")))


class Compounds(unittest.TestCase):
    """The article on "foot" explains "football" too, between its senses."""

    def found(self, *texts):
        return [(k, e.get("p"), [s["d"] for s in e["s"]]) for k, e in entries(*texts)]

    def test_compounds_get_entries_of_their_own(self):
        first, *more = self.found("house (hows), n. (pl. pron. -ziz). Building; h. of God, church; housebreaker, burglar, man employed in demolishing hh.; "
                                  "h.-dog (kept to guard h.); housekeeper, (also) person in charge of h., office. Hence hou'seLESS a. [OE hus]")
        self.assertEqual([(["housebreaker"], None, ["Burglar, man employed in demolishing houses."]), (["house-dog", "housedog"], None, ["Kept to guard house."]),
                          (["housekeeper"], None, ["(also) person in charge of house, office."])], more)
        self.assertIn("Housebreaker, burglar, man employed in demolishing houses.", first[2])

    def test_two_compounds_with_one_definition(self):
        self.assertEqual((["house-dog", "house-keeper", "housedog", "housekeeper"], None, ["Kept to guard house."]),
                         self.found("house, n. Building; h.-dog, -keeper, -xqz, kept to guard h.")[1])

    def test_a_number_begins_a_new_sense(self):
        self.assertEqual([["Sort of guard (& see 2)."]], [d for *_, d in self.found("house, n. Building; h.-dog, sort of guard (& see 2). 4. Released.")[1:]])

    def test_only_known_compounds_and_no_endings(self):
        self.assertEqual(1, len(self.found("house, n. Building; h.-xqz, thing unknown; houseless, without a house; houses, more of them.")))

    def test_a_compound_with_a_capital(self):
        self.assertEqual([(["Housebreaker", "housebreaker"], None, ["(Scotland) burglar."])], self.found("house, n. Building. Housebreaker, (Scotland) burglar.")[1:])

    def test_a_compound_that_the_book_has_anyway(self):
        self.assertEqual([["house"], ["housebreaker"]], [k for k, *_ in self.found("house, n. Building; housebreaker, burglar.", "housebreaker, n. Thief.")])


class Senses(unittest.TestCase):
    def test_semicolons_and_full_stops_divide(self):
        self.assertEqual(["Oust & take the place of.", "Trip up.", "Root out."],
                         definitions("suppla'nt, v.t. Oust & take the place of; trip up. Root out."))

    def test_semicolons_in_brackets_do_not(self):
        self.assertEqual(["Carry (wall; roof).", "Endure."], definitions("suppor't, v.t. Carry (wall; roof); endure."))

    def test_a_bracket_that_is_never_closed_does_no_harm(self):
        self.assertEqual(["Carry wall.", "Endure."], definitions("suppor't, v.t. Carry (wall; endure."))

    def test_subject_becomes_a_label(self):
        _, e = one("suppor't, n. Help; (Mus.) accompaniment; (archaic, usu. fig.) prop.")
        self.assertEqual([{"d": "Help."}, {"d": "Accompaniment.", "t": ["music"]}, {"d": "Prop.", "t": ["archaic", "usually figurative"]}],
                         e["s"])

    def test_the_second_class_becomes_a_label(self):
        _, e = one("su'pple, a., & v.t. Easily bent. (Vb) make s.")
        self.assertEqual([{"d": "Easily bent."}, {"d": "Make supple.", "t": ["verb"]}], e["s"])

    def test_a_new_class_begins_a_new_sense(self):
        for mark, label in (("(Vb)", "verb"), ("(N.)", "noun"), ("(adj.)", "adjective")):
            _, e = one(f"foam, n. Froth of liquid {mark} covered with f.")
            self.assertEqual([{"d": "Froth of liquid."}, {"d": "Covered with foam.", "t": [label]}], e["s"])

    def test_a_class_without_a_text_is_no_sense(self):
        self.assertEqual(["Froth of liquid."], definitions("foam, n. Froth of liquid. (Vb)."))

    def test_a_class_or_a_word_alone_is_labelled_or_stays(self):
        _, e = one("suppor't, n. Help; (n. pl.) wages; (of) carry; (S. Afr.) farm.")
        self.assertEqual([None, ["plural noun"], None, ["South African"]], [s.get("t") for s in e["s"]])

    def test_brackets_of_two_kinds_are_made_equal(self):
        self.assertEqual("Carry (wall, roof) up.", definitions("suppor't, v.t. Carry (wall, roof] up.")[0])

    def test_numbers_of_senses_go(self):
        self.assertEqual(["Whole quantity.", "Every one."], definitions("a'lley, n. (1) Whole quantity. (2) Every one."))


class Initials(unittest.TestCase):
    def test_initial_stands_for_the_word(self):
        self.assertEqual("Lose his parcel, wage & parcel, parcel post.",
                         definitions("par'cel1, n. Lose his p., wage & p., p. post.")[0])

    def test_doubled_initial_stands_for_the_plural(self):
        self.assertEqual("Carry parcels.", definitions("par'cel, n. Carry pp.")[0])

    def test_the_plural_before_a_bracket(self):
        self.assertEqual(["Be all parcels (deeply bound)."], definitions("par'cel, n. Be all pp. (deeply bound)."))

    def test_an_initial_that_ran_into_the_next_word(self):
        self.assertEqual("Filled with parcel paper.", definitions("par'cel, n. Filled with p.paper.")[0])

    def test_initial_in_a_compound(self):
        self.assertEqual("Saddle-back, hog's back.", definitions("saddle, n. S.-back, hog's back.")[0])

    def test_initial_that_ran_into_the_word_before(self):
        self.assertEqual("Also pack up.", definitions("pack, v.t. Alsop. up.")[0])

    def test_misread_initials(self):
        for word, text, meant in (
                ("fen", "Swear J., f.-fire.", "Swear fen, fen-fire."), ("lace", "All I., 1.", "All lace, lace."),
                ("lace", "Two 11., Il. on Z.-work.", "Two laces, laces on lace-work."), ("bread", "The 6. paper, o.-house.", "The bread paper, bread-house."),
                ("dark", "In the a. hour, (a. green).", "In the dark hour (dark green)."), ("able", "An d. man.", "An able man."),
                ("vale", "The r. of years.", "The vale of years."), ("wage", "Living xo., to.-day.", "Living wage, wage-day."),
                ("mess", "As a in. of oats, in. As", "As a mess of oats, in."), ("queue", "Long g., gq.", "Long queue, queues."),
                ("saddle", "On 8. of horse.", "On saddle of horse."), ("ermine", "Of c. colour, 3rd c. fur.", "Of ermine colour, 3rd century fur."),
                ("parcel", "A F. of it.", "A parcel of it."),
                ("fist", "Shake one's/., hard/., /. to /.-fight.", "Shake one's fist, hard fist, fist to fist-fight."),
                ("back", "Under a &., live &. on it.", "Under a back, live back on it."), ("sable", "&. ant.", "Sable ant."),
                ("lace", "The /. of tide.", "The lace of tide."), ("tern", "Flying £. there.", "Flying tern there.")):
            self.assertEqual(meant, definitions(f"{word}, n. {text}")[0])

    def test_a_class_is_not_taken_for_an_initial(self):
        self.assertEqual("Dark-haired adjective & noun.", definitions("dark, a. D.-haired a. & n.")[0])
        self.assertEqual("Spread out.", definitions("foam, v.i. Spread out (t. & i.).")[0])
        self.assertEqual("Spread out (rare).", definitions("foam, v.i. Spread out (t. & i.; rare).")[0])
        self.assertEqual("Spread (of oil) out.", definitions("foam, v.i. Spread (i. & t. of oil) out.")[0])

    def test_abbreviations_are_not_the_word(self):
        self.assertEqual("From 9 a.m., i.e. early (noun).", definitions("a'lley, n. From 9 a.m., i.e. early (n.).")[0])

    def test_class_of_a_word_is_not_the_word(self):
        self.assertEqual("Of good quality, adjective only.", definitions("able, a. Of good quality, adj. only.")[0])


class Text(unittest.TestCase):
    def test_parts_of_the_world(self):
        self.assertEqual("South American bird of South Africa & North-West India, West Indian too.",
                         definitions("tern, n. S.-Amer. bird of S. Africa & N.-W. India, W.-Ind. too.")[0])
        self.assertEqual("South Asiatic monkey, saddle monkey.", definitions("saddle, n. S.-Asiatic monkey, s. monkey.")[0])
        _, e = one("foam, n. (R.-C. Ch.) froth; (Anglo-Ind.) sea.")
        self.assertEqual([["Roman Catholic Church"], ["Anglo-Indian"]], [s["t"] for s in e["s"]])

    def test_churches(self):
        self.assertEqual("Roman Catholic Church, Church of England.", definitions("foam, n. R.-C. Ch., Ch. of Eng.")[0])

    def test_about(self):
        self.assertEqual("Coat first seen about 1590.", definitions("coat, n. C. first seen c. 1590.")[0].replace("Coat Coat", "Coat"))

    def test_subjects_in_the_middle(self):
        self.assertEqual("Froth of sea (nautical), or (music, rare) of sound.", definitions("foam, n. Froth of sea (Naut.), or (Mus., rare) of sound.")[0])

    def test_from(self):
        self.assertEqual("Adjectives from nouns, e.g. this.", definitions("tern, n. Adjj. f. nouns, e. g. this.")[0])

    def test_et_cetera_in_all_its_misreadings(self):
        for sign in ("&c.", "dc.", "«c.", "‹c.", "&e.", "kc.", "ác."):
            self.assertEqual("Bread, house, etc. (part, etc.).", definitions(f"sink, v.t. Bread, house, {sign}, (part, {sign}).")[0])
        self.assertEqual("Tear (cloth etc.) up.", definitions("sink, v.t. Tear (cloth de.) up.")[0])

    def test_common_abbreviations_are_written_out(self):
        self.assertEqual("Go with house, especially (usually plural) dark.",
                         definitions("sink, v.i. Go w. house, esp. (usu. pl.) dark.")[0])

    def test_abbreviations_that_lost_their_full_stop(self):
        self.assertEqual("Go, especially dark; usually house.".split("; ")[0] + ".", definitions("sink, v.i. Go, esp dark; usu house.")[0])
        self.assertEqual("Usually house.", definitions("sink, v.i. Go, esp dark; usu house.")[1])
        self.assertEqual("from French sinker, compare preceding word", one("sink, n. Drain. [f. F sinker, cf prec]")[1]["o"])

    def test_the_article_a_is_no_adjective(self):
        self.assertEqual("Make bread for a house, as adjective.", definitions("sink, v.t. Make bread for a. house, as a.")[0])

    def test_signs_and_words_that_ran_together(self):
        self.assertEqual("Bread & house, etc.", definitions("sink, n. Bread &house, &c.")[0])

    def test_misread_abbreviations(self):
        self.assertEqual("Usually plural (compare house).", definitions("sink, n. Usu. pi. (cf. HOUSE).")[0])
        self.assertEqual([{"d": "Drain.", "t": ["literal & figurative"]}], one("sink, n. (lit. & ng.). Drain.")[1]["s"])
        self.assertEqual([{"d": "Drain.", "t": ["plural"]}], one("sink, n. (PI.) drain.")[1]["s"])

    def test_small_capitals_are_references(self):
        self.assertEqual("As bread & house, U.S.", definitions("sink, n. As BREAD1 & HOUSE, U.S.")[0])

    def test_numbers_of_homographs_go(self):
        self.assertEqual("As bread, see house.", definitions("sink, n. As bread2, see house1.")[0])
        self.assertEqual("See house.", definitions("sank. See house 2.")[0])


class Derived(unittest.TestCase):
    def test_derived_words_get_a_line_and_are_keys(self):
        keys, e = one("a'llegory, n. Emblem. Hence allego'ricAL a., allegorieaLLY2 adv. [f. F f. L]")
        self.assertEqual(["allegory", "allegorical", "allegorically"], keys)
        self.assertEqual({"d": "Allegorical (adjective), allegorically (adverb).", "t": ["derived"]}, e["s"][-1])

    def test_derived_words_right_behind_hence(self):
        self.assertEqual(["support", "supporter"], one("suppor't, v.t. Endure. Hencesuppor'tER n.")[0])
        self.assertEqual(["support", "supporter"], one("suppor't, v.t. Endure. Hence (-)suppor'tER2 n.")[0])

    def test_marks_between_a_derived_word_and_its_class(self):
        for marks in ("2adv.", " 2 adv.", "?adv.", " ' adv.", "'-adV.,", " - adv.", "-adv.", "«adv.", "!, adv.", "2 ad v.", "2(2) adv.", "() adv.",
                      "(l, 2) adv.", "2 (-61-15) adv.", " '(2) adv."):
            keys, e = one(f"par't, n. Piece. Hence par'tLY{marks}")
            self.assertEqual((["part", "partly"], "Partly (adverb)."), (keys, e["s"][-1]["d"]), marks)

    def test_an_ending_that_tells_the_class(self):
        self.assertEqual("Partly (adverb).", one("par't, n. Piece. Hence par'tLY. [f. F]")[1]["s"][-1]["d"])
        self.assertEqual("Goodness (noun).", one("good, a. Fit. Hence goo'dNESS.")[1]["s"][-1]["d"])
        self.assertEqual(["Fit.", "So parts agree."], definitions("good, a. Fit. So parts agree."))

    def test_words_that_share_a_class(self):
        _, e = one("arcade, n. Passage. So ar'cuate, ar'cuated, aa.")
        self.assertEqual("Arcuate (adjective), arcuated (adjective).", e["s"][-1]["d"])

    def test_words_in_the_middle_of_a_sense(self):
        _, e = one("suppor't, v.t. Furnish, whence suppor'tER1 n.; endure.")
        self.assertEqual(["Furnish.", "Endure.", "Supporter (noun)."], [s["d"] for s in e["s"]])

    def test_a_class_at_the_end_without_its_full_stop(self):
        self.assertEqual("Supporter (noun).", one("suppor't, v.t. Endure. Hence suppor'tER1 n [ME]")[1]["s"][-1]["d"])

    def test_a_word_unlike_the_headword_is_misread(self):
        self.assertEqual(["purple", "purplish"], one("pur'ple, n. Colour. Hence pur'plish, purrs, aa.")[0])

    def test_the_headword_itself_and_loose_hyphens(self):
        self.assertEqual(["support", "supporter"], one("suppor't, v.t. Endure. Hence suppor't n., suppor'ter- n.")[0])

    def test_a_word_that_cannot_be_read_is_left_out(self):
        keys, e = one("suppor't, v.t. Endure. Hence qqxzv#rr n.")
        self.assertEqual((["support"], ["Endure."]), (keys, [s["d"] for s in e["s"]]))

    def test_hence_as_a_plain_word_stays(self):
        self.assertEqual(["Go hence within reach."], definitions("sink, v.i. Go hence within reach."))


class Origin(unittest.TestCase):
    def test_languages_are_written_out(self):
        self.assertEqual("from Old French alee from Latin ambulare walk",
                         one("a'lley, n. Walk. [f. OF alee f. L ambulare walk]")[1]["o"])

    def test_more_abbreviations(self):
        self.assertEqual("Middle English, compare Dutch kink; etymology dubious; see -ation",
                         one("kink, n. Twist. [ME, cf. Du. kink; etym. dub.; see -ATION]")[1]["o"])

    def test_a_language_alone(self):
        for text in ("[It.]", "[It]"):
            self.assertEqual("Italian", one("kink, n. Twist. " + text)[1]["o"])

    def test_misread_brackets(self):
        for text in ("kink, n. Twist. If. F kinc twist]", "kink, n. Twist. [f. F kinc twist)", "kink, n. Twist. [f. F kinc twistJ",
                     "kink, n. Twist. [I. F kinc twist]", "kink, n. Twist. (f. F kinc twist]", "kink, n. Twist. IF. F kinc twist]"):
            _, e = one(text)
            self.assertEqual(("from French kinc twist", ["Twist."]), (e["o"], [s["d"] for s in e["s"]]))

    def test_more_misread_brackets(self):
        for text in ("(f. F kinc twist}", "II. F kinc twist] •", "{f. F kinc twistj", "!f. F kinc twist/", "If. F kinc twist", "f. F kinc twist."):
            _, e = one("kink, n. Kind of twist. " + text)
            self.assertEqual(("from French kinc twist", ["Kind of twist."]), (e["o"], [s["d"] for s in e["s"]]), text)

    def test_words_before_the_language_belong_to_the_origin(self):
        for text, meant in (("irreg. f. Gk kinkos twist + -LOGY]", "irregular from Greek kinkos twist + -logy"),
                            ("(perh. f. obs. kinc twist]", "perhaps from obsolete kinc twist"), ("¡OE cinc, cf. G kink]", "Old English cinc, compare German kink"),
                            ("(L, genit. -cis, glue]", "Latin, genitive -cis, glue"), ("labbr. of kinker]", "abbreviation of kinker"),
                            ("It. prec./", "from preceding word")):
            _, e = one("kink, n. Kind of twist. " + text)
            self.assertEqual((meant, ["Kind of twist."]), (e.get("o"), [s["d"] for s in e["s"]]), text)

    def test_misread_languages(self):
        for text, meant in (("OE lacs f. OTeut. lakjo", "Old English lacs from Old Teutonic lakjo"), ("f. I lacere", "from Latin lacere"),
                            ("f. Or lace f. Is lacere", "from Old French lace from Latin lacere"), ("ef. Du. laas, ct. MDa. las", "compare Dutch laas, compare Middle Danish las"),
                            ("dim. of pree.", "diminutive of preceding word"), ("Las prec.", "Latin as preceding word")):
            self.assertEqual(meant, one(f"lace, n. Cord. [{text}]")[1]["o"])

    def test_a_definition_is_not_taken_for_the_origin(self):
        self.assertEqual(["Apprehend, arrest."], definitions("pack, v.t. (slang). Apprehend, arrest..[?]"))
        self.assertEqual(["Man of great qualities.", "Warrior!"], definitions("pack, n. (pl. -s). (Gk Ant.) man of great qualities; warrior!"))
        self.assertEqual(["(L phrase) with bread.", "Food."], definitions("pack, n. (L phrase) with bread; food."))

    def test_an_article_that_explains_a_suffix_begins_with_its_origin(self):
        self.assertEqual(["From Greek -kinkos twisted, forming adjectives."], definitions("-kink, suf. (1) f. Gk -kinkos twisted, forming adjj."))

    def test_suffixes_keep_their_hyphen_and_lose_their_number(self):
        self.assertEqual("-er", one("packer, n. One who packs. [-ER1]")[1]["o"])
        self.assertEqual("from Latin packus, see -ate", one("packer, n. One who packs. [f. L packus, see -ate2]")[1]["o"])

    def test_et_cetera_and_medieval_latin(self):
        self.assertEqual("medieval Latin pax etc.", one("packer, n. One who packs. [med.L pax &c.]")[1]["o"])

    def test_an_origin_without_its_opening_bracket(self):
        _, e = one("suppor'ter, n. Person responsible for another. Hence suppor't n. II, f. spondere spons- promise, see -OR2]")
        self.assertEqual("from spondere spons- promise, see -or", e["o"])

    def test_a_question_mark_alone_is_no_origin(self):
        self.assertNotIn("o", one("kink, n. Twist. [?]")[1])

    def test_a_note_in_brackets_that_is_no_origin_stays(self):
        self.assertEqual("Parcener.", definitions("pap'cener, n. Parcener.")[0])


class Damaged(unittest.TestCase):
    def test_an_entry_that_was_joined_to_the_one_before(self):
        for mark, stop in (("", ""), (".", ""), ("\u2022 ", ""), ("", ".")):
            found = entries(f"pack, n. Bundle. [f. F (as prec.)] {mark}pa'cker, {stop}n. One who packs.")
            self.assertEqual(["pack", "packer"], [e["w"] for _, e in found], mark)

    def test_text_that_lost_its_headword_is_left_out(self):
        self.assertEqual(["parch"], [e["w"] for _, e in entries("parch, v.t. Roast slightly. [ME]", "Body of cart, chiefly in comb. [OE]")])


if __name__ == "__main__":
    unittest.main()
