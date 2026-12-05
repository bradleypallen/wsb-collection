"""Tests for enrich/bibliography.py: the bibliography's publishers, places and authors as entities.

The publication statements it reads were split by rule and have not been reviewed, so the rules
that decide which strings are names are tested directly, and the output is checked against the
collection's own entity table.
"""
import csv

from rdflib import RDF, RDFS, URIRef

from enrich import bibliography as bib
from enrich.common import BF, BFLC, SKOS, load

DATA = "https://wsburroughs.link/data/"


def table(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---- reading an author statement
def test_an_author_written_surname_first_is_read_in_direct_order():
    assert bib.people("Trischka, Tony", "Trischka, Tony. World Turning. Cambridge, Mass.: Rounder Records, 1993.") \
        == (["Tony Trischka"], None)
    statement = "Charmoy, Cozette de and François Lagarde"
    assert bib.people(statement, statement + ". Poste Vaticane.") == (["Cozette de Charmoy", "François Lagarde"], None)


def test_a_name_the_rules_cut_at_a_full_stop_is_completed_from_the_heading():
    cut = "Schottlaender, Brian E"
    assert bib.people(cut, "Schottlaender, Brian E. C. Anything but Routine.")[0] == ["Brian E. C. Schottlaender"]
    assert bib.people(cut, "Schottlaender, Brian E. C., and Raymond Soto, comps. William S. Burroughs.")[0] \
        == ["Brian E. C. Schottlaender"]
    # An initial is given its full stop back, and the title is not mistaken for more initials.
    assert bib.people("Brite, Poppy Z", "Brite, Poppy Z. R.I.P. Springfield, Pa.: Gauntlet Press.")[0] == ["Poppy Z. Brite"]
    assert bib.people("Lees, A.J", "Lees, A.J. Mentored by a Madman.")[0] == ["A.J. Lees"]


def test_the_son_is_not_taken_for_the_father():
    names, _ = bib.people("Burroughs, William S", "Burroughs, William S. Jr. Cursed from Birth.")
    assert names == ["William S. Burroughs Jr."]
    assert bib.people("Burroughs, William S", "Burroughs, William S. “Abandoned Artifacts.”")[0] == ["William S. Burroughs"]


def test_a_second_name_cut_short_is_completed_only_into_a_name_already_known():
    label, heading = "Gatewood, Charles and William S", "Gatewood, Charles and William S. Burroughs. Sidetripping."
    assert bib.people(label, heading)[0] is None
    known = lambda name: name == "William S. Burroughs"  # noqa: E731
    assert bib.people(label, heading, known)[0] == ["Charles Gatewood", "William S. Burroughs"]
    # The next word printed is not a surname just because it follows.
    assert bib.people("Doe, Jane and John Q", "Doe, Jane and John Q. Poems. New York, 1970.", known)[0] is None


def test_an_author_the_heading_does_not_print_names_nobody():
    assert bib.people("Trischka, Tony", "Various Artists. 10%: File Under Burroughs.") \
        == (None, "not printed at the head of the entry")
    # The rules ran past the name into the title: the name is kept, the title is not.
    assert bib.people("Księżyk, Rafał. 23 Cięcia dla Williama S", "Księżyk, Rafał. 23 Cięcia dla Williama S. Burroughsa.")[0] \
        == ["Rafał Księżyk"]


# ---- places and publishers
def test_a_place_is_the_same_however_its_state_is_abbreviated():
    assert bib.place_key("Lawrence, Kans.") == bib.place_key("Lawrence, KS") == bib.place_key("Lawrence, Kansas")
    assert bib.place_key("Brooklyn, N.Y.") == bib.place_key("Brooklyn, New York") != bib.place_key("Brooklyn")
    assert bib.place_key("Portland, Ore.") != bib.place_key("Portland, Maine")
    assert bib.tidy_place("Bussum [Netherlands") == "Bussum, Netherlands"
    assert bib.tidy_place("Northridge, [UK") == "Northridge, UK"
    assert bib.tidy_place("[Berkeley") == "[Berkeley"


def test_a_statement_about_two_bodies_is_not_one_publisher():
    assert bib.publisher_reason("Grove Press") is None
    assert bib.publisher_reason("10/18") is None                       # a real imprint with no letters
    assert bib.publisher_reason("????") == "not a name"
    assert bib.publisher_reason("Axiom; distributed by Island Records") == "names more than one body"
    assert bib.publisher_reason("Printed at the Grenfell Press for Hanuman Books") == "names more than one body"


# ---- what the stage wrote
def test_the_bibliography_uses_the_collections_own_resources(out):
    g = load(out / "build" / "abr50.linked.ttl")
    edition = URIRef(DATA + "Instance/abr50-a1a")                       # Junkie, New York: Ace Books, 1953
    statement = g.value(edition, BF.provisionActivity)
    assert g.value(statement, BF.agent) == URIRef(DATA + "Agent/ace-books")
    assert g.value(statement, BF.place) == URIRef(DATA + "Place/new-york")
    assert str(g.value(statement, BFLC.simpleAgent)) == "Ace Books"   # as the citation has it
    work = URIRef(DATA + "Work/abr50-a1")
    assert g.value(g.value(work, BF.contribution), BF.agent) == URIRef(DATA + "Agent/william-s-burroughs")
    # Named the same in both layers, so the union has one label.
    collection = {r["uri"]: r["label"] for r in table(out / "reconciliation" / "entities.csv")}
    for uri in (DATA + "Agent/ace-books", DATA + "Place/new-york", DATA + "Agent/william-s-burroughs"):
        assert [str(o) for o in g.objects(URIRef(uri), RDFS.label)] == [collection[uri]]
    assert "Lawrence, Kans." in {str(o) for o in g.objects(URIRef(DATA + "Place/lawrence-kansas"), SKOS.altLabel)}


def test_a_name_the_bibliography_misprints_is_the_person_it_means(out):
    # One entry is headed "Burroughs, William S. and Alan Ginsberg". The alias list says who that
    # is, so there is one Allen Ginsberg, with the printed form kept beside his name.
    g = load(out / "build" / "abr50.linked.ttl")
    allen = URIRef(DATA + "Agent/allen-ginsberg")
    assert not list(g.predicate_objects(URIRef(DATA + "Agent/alan-ginsberg")))
    assert str(g.value(allen, RDFS.label)) == "Allen Ginsberg"
    assert "Alan Ginsberg" in {str(o) for o in g.objects(allen, SKOS.altLabel)}
    work = URIRef(DATA + "Work/abr50-e150")
    authors = {str(a).rsplit("/", 1)[-1] for c in g.objects(work, BF.contribution) for a in g.objects(c, BF.agent)}
    assert authors == {"william-s-burroughs", "allen-ginsberg"}
    # The citation is as printed, misprint and all.
    cited = str(g.value(work, URIRef("http://purl.org/dc/terms/bibliographicCitation")))
    assert cited.startswith("Burroughs, William S. and Alan Ginsberg. The Yage Letters.")
    assert "alan-ginsberg" not in {r["uri"].rsplit("/", 1)[-1] for r in table(out / "reconciliation" / "entities_abr50.csv")}
    # Only a full name is taken from the list: "Ginsberg" and "Miles" alone are conventions of
    # the collector's notes, and a bibliography heading that read so would not be assumed to be them.
    aliases = {r["as_written"]: r["name"] for r in table(out / "extractions" / "aliases.csv")}
    assert aliases["Alan Ginsberg"] == "Allen Ginsberg" and aliases["Ginsberg"] == "Allen Ginsberg"


def test_new_entities_do_not_take_an_address_the_collection_uses(out):
    rec = out / "reconciliation"
    new = table(rec / "entities_abr50.csv")
    held = {r["uri"] for name in ("entities.csv", "entities_evidence.csv") for r in table(rec / name)}
    assert len(new) > 800 and not held & {r["uri"] for r in new}
    assert len({r["uri"] for r in new}) == len(new)
    by_label = {(r["kind"], r["label"]): r for r in new}
    assert by_label[("person", "Tony Trischka")]["nodes"] == "1"       # not the 45 the rules gave him
    assert ("person", "William S. Burroughs Jr.") in by_label
    assert by_label[("publisher", "Sub Rosa")]["places"].startswith("Brussels")


def test_nothing_is_lost_and_every_entity_named_is_described(out):
    g = load(out / "build" / "abr50.linked.ttl")
    named = lambda cls: {s for s in g.subjects(RDF.type, cls) if isinstance(s, URIRef)}  # noqa: E731
    # 2,081 editions the bibliography lists, and the record of the bibliography itself (version 5.0).
    assert (len(named(BF.Work)), len(named(BF.Instance))) == (1600, 2082)
    assert len({s for s in named(BF.Instance) if "/Instance/abr50-" in str(s)}) == 2081
    used = {o for p in (BF.agent, BF.place, BF.role) for o in g.objects(None, p) if isinstance(o, URIRef)}
    assert used and all((u, RDFS.label, None) in g for u in used)
    assert all(str(u).startswith(DATA) for u in used)


def test_a_doubtful_string_stays_text_and_is_listed_with_its_reason(out):
    skipped = {(r["kind"], r["label"]): r for r in table(out / "reconciliation" / "abr50_skipped.csv")}
    assert skipped[("publisher", "Amsterdam")]["reason"].startswith("struck out by a reviewer")
    assert skipped[("publisher", "Printed at the Grenfell Press for Hanuman Books")]["reason"] == "names more than one body"
    assert skipped[("publisher", "????")]["reason"] == "not a name"
    g = load(out / "build" / "abr50.linked.ttl")
    # The string is still on the edition, on a blank node as before: D84b prints "Amsterdam: Amsterdam".
    statement = g.value(URIRef(DATA + "Instance/abr50-d84b"), BF.provisionActivity)
    assert str(g.value(g.value(statement, BF.agent), RDFS.label)) == "Amsterdam"
    assert g.value(statement, BF.place) == URIRef(DATA + "Place/amsterdam")


def test_strings_the_imprint_review_corrected_are_now_names(out):
    """What the rules had mis-split is put right in abr50.ttl by the review, not skipped here."""
    skipped = {r["label"] for r in table(out / "reconciliation" / "abr50_skipped.csv")}
    assert not skipped & {"Rat", "Carolina", "Concrete and Buckshot", "Grove Press; distributed by Random House"}
    g = load(out / "build" / "abr50.linked.ttl")
    assert not (URIRef(DATA + "Place/rat"), None, None) in g and not (URIRef(DATA + "Place/carolina"), None, None) in g
    place_of = lambda edition: g.value(g.value(URIRef(DATA + "Instance/" + edition), BF.provisionActivity), BF.place)  # noqa: E731
    assert place_of("abr50-i53") == URIRef(DATA + "Place/columbia-s-carolina")
    assert place_of("abr50-b26") == URIRef(DATA + "Place/tampa-florida")           # "Tampa, Fla." is Tampa, Florida
    publishers = {g.value(pa, BF.agent) for pa in g.objects(URIRef(DATA + "Instance/abr50-e74c"), BF.provisionActivity)}
    assert publishers == {URIRef(DATA + "Agent/howe-records"), URIRef(DATA + "Agent/mondo")}
    # A periodical issue has a date and no publisher or place.
    issue = g.value(URIRef(DATA + "Instance/abr50-c302"), BF.provisionActivity)
    assert g.value(issue, BF.agent) is None and g.value(issue, BF.place) is None and str(g.value(issue, BF.date)) == "1970"
