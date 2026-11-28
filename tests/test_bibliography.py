"""Tests for the review of the fields split from Anything But Routine 5.0 (bibliography/scripts/review.py).

The verifier is the gate between what a language model said and what is published, so its
rules are tested directly, and every value it accepted is rechecked against the committed text.
"""
import csv
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BIB = REPO / "bibliography"
sys.path.insert(0, str(BIB / "scripts"))

import review  # noqa: E402


def unit(cite, **over):
    base = {"id": "X1", "sec": "A", "entry": "X1", "level": "edition", "cite": cite, "title": "",
            "place": "", "publisher": "", "date": "", "year": "", "periodical": ""}
    return dict(base, **over)


# ---- finding a value in the printed text
def test_a_value_is_kept_as_the_printed_span_not_as_the_model_typed_it():
    start, end, text = review.locate('"the burroughs  adding machine', "“The Burroughs Adding Machine.” (Discoveries)")
    assert text == "“The Burroughs Adding Machine" and start == 0
    assert review.locate("Astrel'", "Moskow: Astrelʹ; Vladimir: VKT, 2010.")[2] == "Astrelʹ"
    assert review.locate("Nova Mob", "Nova Express. New York: Grove Press, 1964.") is None


def test_a_search_can_start_after_an_earlier_span():
    cite = "Cash Cow: The Best of Giorno Poetry Systems, 1965–1993. New York: Giorno Poetry Systems, 1993."
    assert review.locate("1993", cite)[0] < 55                  # the year inside the title
    assert review.locate("1993", cite, 60)[0] > 60              # the date of publication


# ---- checking one answer
def test_title_must_be_printed_in_the_citation_or_the_heading():
    u = unit("Illustrated by Christof Kohlhöfer. Bonn: Expanded Media Editions, 1984. Softbound.")
    got, dropped = review.check({"id": "X1", "title": "The Four Horsemen of the Apocalypse", "from": "head"},
                                u, "The Four Horsemen of the Apocalypse.")
    assert got["title_head"]["value"] == "The Four Horsemen of the Apocalypse" and not dropped
    got, dropped = review.check({"id": "X1", "title": "Les Quatre Cavaliers", "from": "head"}, u, "The Four Horsemen.")
    assert not got and dropped[0][0] == "title"


def test_a_statement_of_responsibility_is_not_a_title():
    u = unit("Illustrated by Christof Kohlhöfer. Bonn: Expanded Media Editions, 1984.")
    got, dropped = review.check({"id": "X1", "title": "Illustrated by Christof Kohlhöfer", "from": "cite"}, u, "Head.")
    assert "title_own" not in got and dropped


def test_imprint_is_read_in_printed_order_and_needs_a_date():
    u = unit("Orașele Nopții Purpurii. (Ficţiune Fără Frontiere) Bucharest: Paralela 45, 2003.")
    answer = {"id": "X1", "title": "Orașele Nopții Purpurii", "from": "cite",
              "imprint": [{"place": "Bucharest", "publisher": "Paralela 45"}], "date": "2003"}
    got, dropped = review.check(answer, u, u["cite"])
    assert got["imprint"]["value"][0]["publisher"] == "Paralela 45" and got["date"]["value"] == "2003" and not dropped
    swapped = dict(answer, imprint=[{"place": "Paralela 45", "publisher": "Bucharest"}])
    got, dropped = review.check(swapped, u, u["cite"])
    assert "imprint" not in got and dropped
    undated = {k: v for k, v in answer.items() if k != "date"}
    got, dropped = review.check(undated, u, u["cite"])
    assert "imprint" not in got and dropped


def test_a_rule_made_imprint_inside_the_title_is_marked_for_removal():
    cite = "———. Cash Cow: The Best of Giorno Poetry Systems, 1965–1993. New York: Giorno Poetry Systems, 1993."
    u = unit(cite, place="Cash Cow", publisher="The Best of Giorno Poetry Systems", date="1965–1993")
    got, _ = review.check({"id": "X1", "title": "Cash Cow: The Best of Giorno Poetry Systems, 1965–1993", "from": "cite",
                           "imprint": [{"place": "New York", "publisher": "Giorno Poetry Systems"}], "date": "1993"},
                          u, cite)
    assert "drop_rule_imprint" in got
    assert got["date"]["offset"] > got["imprint"]["value"][0]["offset"]


# ---- an entry's editions, read in printed order
def editions(*cites):
    return [unit(c, id=f"A1{chr(97 + n)}", entry="A1") for n, c in enumerate(cites)]


def test_a_dash_repeats_the_title_printed_just_before_it():
    units = editions("———. New York: Ace Books, 1953.",
                     "Junky. With an Introduction by Allen Ginsberg. Harmondsworth: Penguin, 1977.",
                     "———. London: Penguin, 1999.")
    heads = {"A1": {"id": "A1", "sec": "A", "heading": "Junkie.", "lettered": "3"}}
    span = lambda value: {"value": value, "offset": 0}  # noqa: E731
    checked = {"work:A1": {"title_own": span("Junkie")}, "A1a": {"title_head": span("Junkie")},
               "A1b": {"title_own": span("Junky")}, "A1c": {"title_head": span("Junkie")}}
    titles, _ = review.resolve_titles(units, heads, checked)
    assert titles["A1a"] == (span("Junkie"), "head")
    assert titles["A1c"] == (span("Junky"), "A1b")              # not the heading's title, whatever the model said


def test_a_bracketed_descriptor_is_not_a_title_that_a_dash_repeats():
    units = editions("[Promotional Postcard] 12 x 16 cm. cardstock.", "———. Softbound (no hardbound issued).")
    heads = {"A1": {"id": "A1", "sec": "A", "heading": "William S. Burroughs.", "lettered": "2"}}
    span = lambda value: {"value": value, "offset": 0}  # noqa: E731
    checked = {"work:A1": {"title_own": span("William S. Burroughs")},
               "A1a": {"title_own": span("[Promotional Postcard]")}, "A1b": {"title_head": span("William S. Burroughs")}}
    titles, _ = review.resolve_titles(units, heads, checked)
    assert titles["A1b"][0]["value"] == "William S. Burroughs"


# ---- what was accepted, against the committed text
def test_every_accepted_value_is_printed_where_the_record_says():
    units = {u["id"]: u for u in review.read_units()}
    heads = review.read_entries()
    rows = [json.loads(line) for line in (BIB / "review" / "accepted.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(rows) > 1500
    for row in rows:
        work = row["id"].startswith("work:")
        entry = row["id"][5:] if work else units[row["id"]]["entry"]
        own = heads[entry]["heading"] if work else review.clean(units[row["id"]]["cite"])
        if row["field"] == "imprint":
            for pair in row["value"]:
                assert own[pair["offset"]:].startswith(pair["place"]) and pair["publisher"] in own, row
            continue
        where = row["in"]
        text = own if where == "cite" else heads[entry]["heading"] if where == "head" else review.clean(units[where]["cite"])
        assert text[row["offset"]:row["offset"] + len(row["value"])] == row["value"], row


def test_refuted_corrections_are_not_among_the_accepted():
    """A reviewer refutes a value, not an edition: a different reading of the same field stands."""
    refuted = json.loads((BIB / "review" / "refuted.json").read_text(encoding="utf-8"))
    rows = [json.loads(line) for line in (BIB / "review" / "accepted.jsonl").read_text(encoding="utf-8").splitlines()]
    assert refuted
    for row in rows:
        against = refuted.get(f"{row['id']}/{row['field']}")
        assert not against or against["said"] != row.get("value"), row


def test_the_published_file_carries_the_accepted_titles():
    """abr50.ttl is edited as text, so check the edit landed: a title the rules got wrong,
    and the heading every work now carries."""
    text = (BIB / "abr50.ttl").read_text(encoding="utf-8")
    block = text[text.index("wsbi:abr50-a53a a bf:Instance ;"):]
    block = block[:block.index(" .\n\n")]
    assert 'rdfs:label "The Four Horsemen of the Apocalypse' in block and "Illustrated by" not in block.split("dcterms:")[0]
    works = re.findall(r"^wsbw:abr50-\S+ a ", text, flags=re.M)
    with open(BIB / "abr50_entries.csv", encoding="utf-8", newline="") as f:
        entries = list(csv.DictReader(f))
    assert len(works) == len(entries) == 1600
    assert text.count("\n    dcterms:bibliographicCitation ") == 1600 + 2081


# ---- the author a dash repeats
def test_a_dash_repeats_the_author_of_the_heading_before_it_in_the_section():
    heads = {i: {"id": i, "sec": i[0], "heading": h} for i, h in [
        ("E79", "Trischka, Tony. World Turning."), ("E82", "Various Artists. 10%: File Under Burroughs."),
        ("E83", "———. American Arts Project."), ("E84", "———. An Anthology of Noise."),
        ("F1", "———. A dash that opens a section repeats nothing.")]}
    repeated = review.repeated_headings(heads)
    assert repeated["E84"] == heads["E82"]["heading"] and repeated["F1"] == ""
    assert review.author_is_printed("Trischka, Tony", repeated["E79"])
    assert not review.author_is_printed("Trischka, Tony", repeated["E83"])


def test_no_author_in_the_published_file_contradicts_its_heading():
    """The rules carried a name through a run of dashes under another heading; `apply` took those out."""
    text = (BIB / "abr50.ttl").read_text(encoding="utf-8")
    repeated = review.repeated_headings(review.read_entries())
    checked = 0
    for block in re.findall(r"^wsbw:abr50-[e-i]\d\S* a .*?^    dcterms:bibliographicCitation ", text, flags=re.M | re.S):
        entry = re.match(r"wsbw:abr50-(\S+)", block).group(1).upper()
        for name in re.findall(r'^ {20}rdfs:label "(.*)" \] ;$', block, flags=re.M):
            assert review.author_is_printed(name, repeated[entry]), (entry, name)
            checked += 1
    assert checked > 200
    removed = [json.loads(line) for line in (BIB / "review" / "authors_removed.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(removed) == 69 and sum(r["author"] == "Trischka, Tony" for r in removed) == 44


def test_a_title_is_widened_to_pair_its_quotation_marks():
    cite = "———. “Curse Go Back”/“Interview with Mr. Martin.” [France: United Dead Artists, 2009] 7” record."
    span = review.balanced(review.locate("Curse Go Back”/“Interview with Mr. Martin", cite), cite)
    assert span[2] == "“Curse Go Back”/“Interview with Mr. Martin.”"
    plain = "“The Burroughs Adding Machine.” (Discoveries and Inventions)"
    assert review.balanced(review.locate("The Burroughs Adding Machine", plain), plain)[2] == "The Burroughs Adding Machine"


# ---- re-pointing the collection's items (bibliography/scripts/repoint.py)
import repoint  # noqa: E402

FRAGMENT = """wsbit:junkie-1 a bf:Item ;
    bf:itemOf wsbi:abr40-a1a ;
    dc:title "Junkie" .

wsbit:orphan-1 a bf:Item ;
    bf:itemOf wsbi:abr40-a38 ;
    dc:title "Not in 5.0" .

wsbi:abr40-a1a a bf:Instance ;
    rdfs:label "Junkie" ;
    bf:hasItem wsbit:junkie-1,
        wsbit:junkie-2 ;
    bf:title [ a bf:Title ;
            rdfs:label "Junkie" ] .

wsbi:abr40-b11 a bf:Instance ;
    bf:hasItem wsbit:paintings-1 .

wsbi:abr40-a38 a bf:Instance ;
    bf:hasItem wsbit:orphan-1 .

wsbw:abr40-a1 a bf:Text,
        bf:Work ;
    rdfs:label "Junkie" .
"""
SUCCESSORS = {("Instance", "abr40-a1a"): ["abr50-a1a"], ("Instance", "abr40-b11"): ["abr50-b17"],
              ("Work", "abr40-a1"): ["abr50-a1"]}


def test_an_item_is_repointed_and_its_old_record_says_what_replaced_it():
    text, report = repoint.repoint(FRAGMENT, SUCCESSORS)
    assert "wsbit:junkie-1 a bf:Item ;\n    bf:itemOf wsbi:abr50-a1a ;" in text
    record = text[text.index("wsbi:abr40-a1a a bf:Instance"):].split("\n\n")[0]
    assert "bf:hasItem" not in record
    assert record.endswith('            rdfs:label "Junkie" ] ;\n    dcterms:isReplacedBy wsbi:abr50-a1a .')
    # A record that was only an identifier keeps its type and gains the link.
    assert "wsbi:abr40-b11 a bf:Instance ;\n    dcterms:isReplacedBy wsbi:abr50-b17 ." in text
    assert 'bf:Work ;\n    rdfs:label "Junkie" ;\n    dcterms:isReplacedBy wsbw:abr50-a1 .' in text
    assert report["changed"]["items re-pointed"] == 1


def test_a_record_with_no_successor_is_left_exactly_as_it_is():
    text, report = repoint.repoint(FRAGMENT, SUCCESSORS)
    assert "wsbit:orphan-1 a bf:Item ;\n    bf:itemOf wsbi:abr40-a38 ;" in text
    assert "wsbi:abr40-a38 a bf:Instance ;\n    bf:hasItem wsbit:orphan-1 ." in text
    assert report["left_alone"]["items left on a 4.0 edition with no single successor"] == ["orphan-1 (abr40-a38)"]


def test_repointing_twice_changes_nothing_more():
    once, _ = repoint.repoint(FRAGMENT, SUCCESSORS)
    twice, report = repoint.repoint(once, SUCCESSORS)
    assert twice == once and report["changed"] == {}


def test_every_item_in_the_catalogue_names_an_edition_the_bibliography_has():
    text = (REPO / "data.ttl").read_text(encoding="utf-8")
    book = (BIB / "abr50.ttl").read_text(encoding="utf-8")
    named = re.findall(r"^    bf:itemOf wsbi:(\S+) ;$", text, flags=re.M)
    assert len(named) == 277 and set(named) <= set(re.findall(r"^wsbi:(abr50-\S+) a bf:Instance ;$", book, flags=re.M))
    assert "bf:hasItem" not in text

    def links(source, subject, predicate):
        """{subject: object} of one predicate, read block by block."""
        out = {}
        for block in source.split("\n\n"):
            s = re.match(r"wsbi:(%s\S+) a bf:Instance ;" % subject, block)
            o = re.search(r"^    %s wsbi:(\S+) [;.]$" % predicate, block, flags=re.M)
            if s and o:
                out[s.group(1)] = o.group(1)
        return out

    # Each 4.0 record names the edition that replaced it, and the bibliography says the same.
    forward = links(text, "abr40-", "dcterms:isReplacedBy")
    back = links(book, "abr50-", "dcterms:replaces")
    assert len(forward) == 327 and all(back.get(new) == old for old, new in forward.items())
