"""Tests for enrich/impressions.py: impressions, issues, states and variants read from the
bibliography's notes, and the copies tied to them.

Each gets a public address and a class that claims something about a book, so the reader is
tested on the forms it must read, on the forms it must leave alone, and on the rule that the
class follows the note's own word.
"""
import csv
import json
from pathlib import Path

from rdflib import RDF, RDFS, Literal, URIRef

from enrich import impressions
from enrich.common import BF, WSBV, load

REPO = Path(__file__).resolve().parents[1]
DATA = "https://wsburroughs.link/data/"


def read(note):
    return [(r["level"], r["ordinal"], r["date"], r["point"]) for r in impressions.read_note(note)]


def grounded(note):
    return [impressions.grounded(r, note) for r in impressions.read_note(note)]


# ---- printings
def test_a_numbered_printing_is_read_with_its_year_and_what_marks_it():
    assert read("2nd printing, 1965.") == [("impression", 2, "1965", None)]
    assert read("2nd printing, 1966. [BeatBooks 36]") == [("impression", 2, "1966", None)]
    assert read("2nd printing (1980) includes frontispiece photo not present in 1st printing.") \
        == [("impression", 2, "1980", "includes frontispiece photo not present in 1st printing")]
    assert read("First printing: 500 copies.") == [("impression", 1, None, "500 copies")]
    # The bibliography's aside is not what marks the printing.
    note = ("2nd printing [not to be confused with the “second issue” of the first printing (above)] issued without "
            "dustjacket or decorative border around title page, and with price (“18 francs”) printed on back cover.")
    assert read(note)[0][3].startswith("issued without dustjacket") and grounded(note) == [None]
    # A year in doubt is left in the point, not made a date.
    assert read("Third printing: [1973 or 1974?], also included perfect-bound variant binding.") \
        == [("impression", 3, None, "[1973 or 1974?], also included perfect-bound variant binding")]
    # Saying what a printing contains is not a point.
    assert read("1st printing comprised two “issues:”") == [("impression", 1, None, None)]


def test_a_run_of_printings_is_one_printing_each():
    note = "3rd–7th printings: lower-case Roman numeral printing enumeration on rear panel of dustjacket. [Shoaf 1]"
    got = read(note)
    assert [r[1] for r in got] == [3, 4, 5, 6, 7]
    assert {r[3] for r in got} == {"lower-case Roman numeral printing enumeration on rear panel of dustjacket"}
    assert grounded(note) == [None] * 5


def test_a_list_of_reprints_is_one_printing_a_year():
    assert read("Reprinted 1978, 1980, 1982, 1994.") == [("impression", None, y, None) for y in ("1978", "1980", "1982", "1994")]
    assert read("Reprinted in 1970 and 1973 (the latter with a different cover). [M&M]") \
        == [("impression", None, "1970", None), ("impression", None, "1973", "with a different cover")]
    # What stands in parentheses belongs to the year before it; "covers" to the years it joins.
    assert read("Reprinted in 1969, 1972, and 1974 (with different cover).")[2] == ("impression", None, "1974", "with different cover")
    assert read("Reprinted in 1969 and 1972 with different covers. [M&M]") \
        == [("impression", None, "1969", "with different covers"), ("impression", None, "1972", "with different covers")]
    note = "Reprinted in 1969 and 1972 with different covers (per M&M), in 1978, and in 1982 (per Shoaf 1)."
    assert [(r[2], r[3]) for r in read(note)] \
        == [("1969", "with different covers"), ("1972", "with different covers"), ("1978", None), ("1982", None)]
    assert read("Reprinted, 1985, 1991, 1995, and 2000 (with new cover, per Shoaf 2).")[3][3] == "with new cover"
    assert all(why is None for why in grounded(note))


def test_a_reprint_note_that_is_not_a_list_of_years_is_left_alone():
    for note in ("Reprinted several (17?) times.", "Reprinted July, 1991.",
                 "Reprinted several times, including in 2000 with an Introduction by Terry Southern.",
                 "“Reprinted from the International Times,” No. 3 (14−27 November 1966), above.—p. 8",
                 "Reprint of “Method Text” from Now, No. 3, above. [M&M]"):
        assert read(note) == [], note
    # A year in which it was printed more than once is reported, not read as one printing.
    note = "Reprinted 1965 (3 times: February, March, August), 1966, and 1970."
    assert [r[2] for r in read(note)] == ["1966", "1970"]
    assert impressions.read_reprints(note)[1] == ["1965"]


def test_a_printing_statement_quoted_from_the_book_is_not_a_later_printing():
    # The entry is that printing: A13c is the second printing, with an entry of its own.
    for note in ("“Second printing.”", "“First printing.”—Leaf [3].",
                 "Hardbound printing includes 100 numbered copies signed by Burroughs, in unprinted glassine dustjacket.",
                 "Cover emulates colors and design of 1st edition, 1st printing dustjacket; slipcase emulates color of 1st edition cover."):
        assert read(note) == [], note


# ---- issues, states, variants
def test_numbered_states_and_issues_are_read_a_clause_each():
    note = "1st state: .50¢ cover price; 2nd state: (Ace Star, 41841) and .60¢ cover price. [BeatBooks 51]"
    assert read(note) == [("state", 1, None, ".50¢ cover price"), ("state", 2, None, "(Ace Star, 41841) and .60¢ cover price")]
    assert [r["quote"] for r in impressions.read_note(note)] \
        == ["1st state: .50¢ cover price", "2nd state: (Ace Star, 41841) and .60¢ cover price"]
    assert read("1st state has red 2s./6p. price label [BeatBooks 36]; 2nd state was 3s [PBA 198].") \
        == [("state", 1, None, "has red 2s./6p. price label"), ("state", 2, None, "was 3s")]
    assert read("1st issue dj, publisher’s street address on rear panel: 64 University Place, New York 3, N.Y.") \
        == [("issue", 1, None, "dj, publisher’s street address on rear panel: 64 University Place, New York 3, N.Y.")]
    assert grounded(note) == [None, None]


def test_two_told_apart_are_not_put_in_order():
    got = read("Two states: one with copyright statement and date, one without.")
    assert got == [("state", None, None, "with copyright statement and date"), ("state", None, None, "without")]
    assert read("Two variants: one with red type on cover, one with brown type on cover.")[1] \
        == ("variant", None, None, "with brown type on cover")
    assert [r[0] for r in read("Two “issues” of first printing—one in brown cloth full binding with bronze spine lettering, "
                               "one in orange- brown cloth quarter binding with silver spine lettering. [Shoaf 1]")] == ["issue", "issue"]


def test_a_periodical_issue_is_not_an_issue_of_an_edition():
    for note in ("First dated issue [although #10 was not].", "Final issue.", "Cover: “Special Burroughs Issue.”",
                 "Edition of 20 copies in two issues of 10 each: the 1st issue unnumbered; the 2nd numbered.",
                 "Also issued separately in unfolded state, and in later state that lacks copyright statement. [M&M]"):
        assert read(note) == [], note


def test_the_bibliography_holding_a_word_at_arms_length_is_noticed():
    assert impressions.hedged(["1st printing comprised two “issues:”", "1st issue: Price printed."]) == {"issue"}
    assert impressions.hedged(["Some copies, however (so-called “second issue”), had a price change."]) == {"issue"}
    # A sentence quoted from elsewhere that merely contains the word is not a hedge.
    assert impressions.hedged(["“First issue jacket [printed] with no zip code on rear panel.” [PBA 327]",
                               "1st issue dj, publisher’s street address on rear panel: 64 University Place."]) == set()


def test_a_reading_must_stand_on_its_passage():
    note = "1st state: .50¢ cover price; 2nd state: (Ace Star, 41841) and .60¢ cover price. [BeatBooks 51]"
    r = impressions.read_note(note)[0]
    assert impressions.grounded(r, note) is None
    assert impressions.grounded(dict(r, offset=3), note) == "the passage is not in the note at its offset"
    assert impressions.grounded(dict(r, ordinal=2), note) == "the number is not in the passage"
    assert impressions.grounded(dict(r, point="60¢ cover price and a new number"), note) == "the point is not in the passage"
    assert impressions.grounded(dict(r, date="1964"), note) == "the date is not in the passage"
    assert impressions.grounded(dict(r, level="issue"), note) == "the note does not use the word for this level at or before the passage"


def test_what_a_copys_note_says_it_is():
    got = impressions.read_copy("New York, NY: Ace Books, 1964. First American, second state. Schottlaender A1c.")
    assert [(r["level"], r["ordinal"], r["quote"]) for r in got] == [("state", 2, "second state")]
    assert impressions.read_copy("New York: Grove Press, Inc., 1968. Second printing.")[0]["level"] == "impression"
    assert impressions.read_copy("Columbus, OH: Ohio State University Press, 2018.") == []
    assert impressions.read_copy("it is a 'later state' ...") == []


# ---- the layer, on the real bibliography
def test_the_class_follows_the_word_the_note_uses(out):
    g = load(out / "impressions.ttl")

    def types(local):
        return {str(t).rsplit("/", 1)[-1] for t in g.objects(URIRef(DATA + local), RDF.type)}

    assert types("State/abr50-a1c.1") == {"State"}
    assert types("Impression/abr50-a8a.2") == {"Impression"}
    assert types("Impression/abr50-a1c.1973") == {"Impression"}           # "Reprinted in 1970 and 1973"
    assert types("Issue/abr50-a5e.1974") == {"Issue"}                      # "Reissued in 1974"
    assert types("Issue/abr50-a10a.1") == {"Issue"}
    # A2a: the bibliography writes "issues" in quotation marks, so they are variants; its
    # second printing is something else again, as the note itself insists.
    assert types("Variant/abr50-a2a.2") == {"Variant"} and types("Issue/abr50-a2a.2") == set()
    assert types("Impression/abr50-a2a.2") == {"Impression"}
    assert types("Variant/abr50-a5a.2") == {"Variant"}                     # "so-called"
    assert types("Variant/abr50-c118.with-red-type-on-cover") == {"Variant"}
    # Nothing here is typed as an edition: bf:itemOf and the counts of editions are left alone.
    assert not any(t == BF.Instance for t in g.objects(None, RDF.type))


def test_each_one_names_its_edition_and_quotes_its_note(out):
    g = load(out / "impressions.ttl")
    book = load(REPO / "bibliography" / "abr50.ttl")
    state = URIRef(DATA + "State/abr50-a1c.1")
    assert g.value(state, RDFS.label) == Literal("Junkie (A1c): 1st state")
    assert g.value(state, WSBV.point) == Literal(".50¢ cover price") and int(g.value(state, WSBV.ordinal)) == 1
    assert g.value(URIRef(DATA + "Impression/abr50-a1c.1973"), BF.originDate) == Literal("1973")
    assert g.value(URIRef(DATA + "Impression/abr50-a1c.1973"), WSBV.ordinal) is None      # the note gives no number
    assert g.value(URIRef(DATA + "State/abr50-a9.without"), WSBV.ordinal) is None         # nor an order
    seen = 0
    for node, edition in g.subject_objects(WSBV.subdivisionOf):
        note, quote, offset = (g.value(node, p) for p in (WSBV.sourceNote, WSBV.sourceQuote, WSBV.sourceOffset))
        assert str(note)[int(offset):int(offset) + len(str(quote))] == str(quote), node
        assert any(str(book.value(n, RDF.value)) == str(note) for n in book.objects(edition, BF.note)), node
        point = g.value(node, WSBV.point)
        assert point is None or str(point) in str(quote), node
        seen += 1
    assert seen > 150


def test_readings_of_irregular_notes_go_through_the_same_check(out):
    kept = [json.loads(line) for line in (out / "extractions" / "impressions.jsonl").read_text(encoding="utf-8").splitlines()]
    by = {r["id"]: r for r in kept}
    assert by["Issue/abr50-a2b.1"]["by"] == "model" and by["State/abr50-a1c.1"]["by"] == "rule"
    assert by["Variant/abr50-c698.b"]["designation"] == "b"
    supplied = [json.loads(line) for line in (REPO / "extractions" / "impressions_llm.jsonl").read_text(encoding="utf-8").splitlines()]
    dropped = [json.loads(line) for line in
               (out / "extractions" / "impressions_rejected.jsonl").read_text(encoding="utf-8").splitlines()]
    # Every reading supplied is either kept or dropped with a reason; the one a reviewer struck out is dropped.
    assert len([r for r in kept if r["by"] == "model"]) + len([r for r in dropped if r.get("by") == "model"]) == len(supplied)
    assert "State/abr50-c123.lacks-copyright-statement" not in by
    assert any(r["reason"].startswith("struck out by a reviewer") for r in dropped)
    # The same printing read from two notes is one printing, with the fuller reading.
    assert by["Impression/abr50-a10d.1978"]["point"] == "title misspelled as Nova Expresss on title page"
    # Notes that name such a thing and are not read are on the record.
    assert any(r["edition"] == "abr50-a17a" and "not read" in r["reason"] for r in dropped)


def test_a_copy_is_tied_only_by_what_its_own_note_says(out):
    g = load(out / "impressions.ttl")
    item = DATA + "Item/"
    assert g.value(URIRef(item + "junkie-4"), WSBV.inState) == URIRef(DATA + "State/abr50-a1c.1")
    assert g.value(URIRef(item + "junkie-5"), WSBV.inState) == URIRef(DATA + "State/abr50-a1c.2")
    # "third printing", dated 1973: the bibliography lists a 1973 reprint and gives it no number.
    assert g.value(URIRef(item + "junkie-6"), WSBV.inImpression) == URIRef(DATA + "Impression/abr50-a1c.1973")
    why = URIRef(DATA + "Evidence/junkie-6/impression-1")
    assert (why, RDF.type, RDF.Statement) in g and g.value(why, RDF.object) == URIRef(DATA + "Impression/abr50-a1c.1973")
    assert g.value(why, WSBV.assignmentBasis) == Literal("dated") and g.value(why, WSBV.sourceQuote) == Literal("third printing")
    assert g.value(URIRef(DATA + "Evidence/junkie-4/state-1"), WSBV.assignmentBasis) == Literal("stated")
    with open(out / "extractions" / "impressions_assignments.csv", encoding="utf-8") as f:
        rows = {r["item"]: r for r in csv.DictReader(f)}
    # A2e's note says only "Reprinted several (17?) times": there is no second printing to point at.
    assert rows["naked-lunch-2"]["tied_to"] == "" and "no impression" in rows["naked-lunch-2"]["reason"]
    assert (URIRef(item + "naked-lunch-2"), WSBV.inImpression, None) not in g
    # bf:itemOf is never touched: the layer says nothing with it.
    assert not list(g.subject_objects(BF.itemOf))
