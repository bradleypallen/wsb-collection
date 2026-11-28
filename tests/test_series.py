"""Tests for enrich/series.py: limitation series read from the bibliography's notes, and the
copies tied to them.

A series gets a public address, so the rules that read one are tested on the forms they must
read and, more to the point, on the forms they must leave alone.
"""
import csv
import json
from pathlib import Path

from rdflib import RDF, URIRef

from enrich import series
from enrich.common import BF, WSBV, load

REPO = Path(__file__).resolve().parents[1]
DATA = "https://wsburroughs.link/data/"


def read(note):
    return [(r["size"], r["scheme"], r["signed"]) for r in series.read_note(note)]


# ---- reading a note
def test_a_plain_limitation_statement_is_one_series():
    note = "Includes 125 numbered copies signed by Burroughs, issued in publisher’s printed slipcase with pullout ribbon."
    assert read(note) == [(125, "arabic numerals", True)]
    assert series.read_note(note)[0]["quote"] == "125 numbered copies signed"
    assert read("Limited to 999 hand-numbered copies.") == [(999, "arabic numerals", False)]
    assert read("“This edition consists of 26 lettered copies.”—Colophon.") == [(26, "letters", False)]


def test_two_series_stated_together_are_two_series():
    assert read("Limited to 125 numbered and 26 lettered copies, signed by Burroughs.") \
        == [(125, "arabic numerals", False), (26, "letters", True)]
    assert read("Limited to 500 copies signed by Burroughs, 49 of which are numbered and 26 of which are lettered.") \
        == [(49, "arabic numerals", False), (26, "letters", False)]
    both = "Includes 50 copies, numbered 1–50, and 10 hors commerce copies, lettered A–J, signed by Burroughs."
    assert [r[:2] for r in read(both)] == [(50, "arabic numerals"), (10, "letters")]


def test_the_range_printed_says_how_the_copies_are_marked():
    assert read("Limited to 25 copies numbered I–XXV, signed by de Charmoy and Lagarde.")[0][:2] == (25, "roman numerals")
    assert read("4 copies hors commerce; 10 copies numbered [sic] A-J, hardbound.")[0][:2] == (10, "letters")
    assert read("Limited to 4,000 copies, numbered 12,001-16,000.")[0][:2] == (4000, "arabic numerals")


def test_the_count_that_is_numbered_is_the_one_read():
    # 500 copies, of which 23 are numbered: the series is the 23.
    assert read("Limited to 500 copies, of which the first 23 are numbered.") == [(23, "arabic numerals", False)]
    assert read("1st printing limited to 1,000 copies, including 100 numbered copies signed by Burroughs.") \
        == [(100, "arabic numerals", True)]


def test_what_is_not_a_series_of_copies_is_left_alone():
    assert read("Limited to 500 copies. [PBA, 233]") == []                                   # a size, no numbering
    assert read("Per BeatBooks 36, none of the 350 copies were actually numbered.") == []    # it did not happen
    assert read("“There were to have been 100 signed and numbered copies, but the numbered limitation ended at 49.”") == []
    assert read("“…126 lettered and numbered copies signed by the introducer.”—Colophon.") == []   # two kinds, one count
    assert read("Includes 40 copies with a numbered, signed serigraph by contributor Gil J. Wolman.") == []
    assert read("Generic AGFA C-60 cassette with hand-lettered labels.") == []
    assert read("First numbered issue.") == []


def test_a_reading_stands_only_on_its_passage():
    note = "Includes 100 numbered copies signed by both interviewers."
    reading = series.read_note(note)[0]
    assert series.grounded(reading, note) is None
    assert series.grounded(dict(reading, size=150), note) == "the count is not in the passage"
    assert series.grounded(dict(reading, scheme="letters"), note) == "the passage does not say how the copies are marked"
    assert series.grounded(dict(reading, offset=3), note) == "the passage is not in the note at its offset"


# ---- what the stage wrote
def test_every_series_quotes_a_note_its_edition_carries(out):
    book = load(out / "build" / "abr50.linked.ttl")
    rows = [json.loads(line) for line in (out / "extractions" / "series.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) > 100 and len({r["id"] for r in rows}) == len(rows)
    for r in rows:
        assert r["note"][r["offset"]:r["offset"] + len(r["quote"])] == r["quote"], r["id"]
        notes = {str(book.value(n, RDF.value)) for n in book.objects(URIRef(DATA + "Instance/" + r["edition"]), BF.note)}
        assert r["note"] in notes, r["id"]
        assert str(r["size"]) in r["quote"].replace(",", "") or any(w in r["quote"].lower() for w in series.WORDS), r["id"]


def test_a_copy_is_tied_to_the_one_series_its_own_note_picks_out(out):
    g = load(out / "series.ttl")
    series_of = lambda item: g.value(URIRef(DATA + "Item/" + item), WSBV.inSeries)  # noqa: E731
    # Shoaf's guide: letter Z of 26, and number 40 of 174, in one edition.
    assert series_of("collecting-william-s-burrough-1") == URIRef(DATA + "Series/abr50-i14a.lettered-26")
    assert series_of("collecting-william-s-burrough-2") == URIRef(DATA + "Series/abr50-i14a.numbered-174")
    record = URIRef(DATA + "Evidence/collecting-william-s-burrough-1/series-1")
    assert (record, RDF.type, WSBV.SeriesAssignment) in g and str(g.value(record, WSBV.sourceQuote)) == "letter Z of 26"
    # The Retreat Diaries note is in a form the rules do not read, so its copy is tied to nothing.
    assert series_of("the-retreat-diaries-1") is None
    # "one of 160" gives no number: the copy says its size, not which copy it is.
    assert series_of("ghost-of-chance-1") is None


def test_every_tie_agrees_with_the_copys_own_fact_and_edition(out):
    g, data = load(out / "series.ttl"), load(REPO / "data.ttl")
    facts = {}
    for line in (out / "extractions" / "accepted.jsonl").read_text(encoding="utf-8").splitlines():
        fact = json.loads(line)
        if fact["facet"] == "limitation" and fact["value"].get("series_size"):
            facts[fact["item"]] = fact["value"]
    ties = list(g.subject_objects(WSBV.inSeries))
    assert len(ties) > 30
    for item, node in ties:
        value = facts[str(item).rsplit("/", 1)[-1]]
        assert int(g.value(node, WSBV.seriesSize)) == value["series_size"]
        assert str(g.value(node, WSBV.designationScheme)) == series.DESIGNATION[value["designation_type"]]
        assert g.value(node, WSBV.subdivisionOf) == data.value(item, BF.itemOf)
    with open(out / "extractions" / "series_assignments.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert sum(1 for r in rows if r["series"]) == len(ties) and all(r["series"] or r["reason"] for r in rows)


def test_a_reading_struck_out_by_a_reviewer_is_not_minted(out):
    refuted = json.loads((out / "extractions" / "series_refuted.json").read_text(encoding="utf-8"))
    g = load(out / "series.ttl")
    assert refuted and not any((URIRef(DATA + "Series/" + ident), None, None) in g for ident in refuted)
    record = (out / "extractions" / "series_rejected.jsonl").read_text(encoding="utf-8")
    dropped = [json.loads(line) for line in record.splitlines()]
    assert sum(1 for r in dropped if r["reason"].startswith("struck out by a reviewer")) == len(refuted)
    # A note that mentions numbered copies and yields nothing is listed, not lost.
    assert any(r["reason"].startswith("mentions numbered or lettered") for r in dropped)
