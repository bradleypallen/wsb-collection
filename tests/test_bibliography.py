"""Tests for the review of the fields split from Anything But Routine 5.0 (bibliography/scripts/review.py).

The verifier is the gate between what a language model said and what is published, so its
rules are tested directly, and every value it accepted is rechecked against the committed text.
"""
import csv
import json
import re
import sys
from pathlib import Path

import pytest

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
        if row["field"] in ("replace_rule_imprint", "remove_rule_imprint"):     # what the rules had made, not a claim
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


# ---- the imprints the rules did split, read a second time
def split(cite, place, publisher, date):
    return unit(cite, place=place, publisher=publisher, date=date)


def test_a_second_reading_that_agrees_with_the_rules_confirms_them():
    u = split("———. New York: Ace Books, [1964], ©1953. Softbound.", "New York", "Ace Books", "[1964]")
    got, dropped = review.check_imprint({"imprint": [{"place": "New York", "publisher": "Ace Books"}], "date": "[1964], ©1953"}, u)
    assert not dropped and got["imprint"]["changed"] is False
    assert got["date"]["value"] == "[1964]"                 # the copyright year is not when this edition was published
    # Brackets and a question mark round a name are the bibliographer's, not a difference.
    u = split("[Silkscreen portrait. Berkeley, Calif.?: Ink and Design?, 1992?] Single sheet.", "Berkeley, Calif.?", "Ink and Design?", "1992?")
    got, _ = review.check_imprint({"imprint": [{"place": "Berkeley, Calif.?", "publisher": "Ink and Design?"}], "date": "1992?"}, u)
    assert got["imprint"]["changed"] is False


def test_a_second_reading_that_differs_is_a_proposal_to_replace_the_rules():
    u = split("Miller, Gerald Alva. Understanding William S. Burroughs. Columbia, S. Carolina: University of South Carolina Press, 2020.",
              "Carolina", "University of South Carolina Press", "2020")
    reading = {"imprint": [{"place": "Columbia, S. Carolina", "publisher": "University of South Carolina Press"}], "date": "2020"}
    got, _ = review.check_imprint(reading, u)
    assert got["imprint"]["changed"] and got["imprint"]["rule"]["place"] == "Carolina"
    assert got["replace_rule_imprint"]["value"] == "Carolina: University of South Carolina Press, 2020"


def test_a_distributor_is_not_a_publisher_and_a_second_publisher_is():
    cite = "The Wild Boys. New York: Grove Press; distributed by Random House, ©1971. Hardbound."
    u = split(cite, "New York", "Grove Press; distributed by Random House", "©1971")
    got, _ = review.check_imprint({"imprint": [{"place": "New York", "publisher": "Grove Press"}], "date": "©1971"}, u)
    assert [p["publisher"] for p in got["imprint"]["value"]] == ["Grove Press"] and got["imprint"]["changed"]
    cite = "Naked Lunch: Music. Austin, TX: Howe Records; Mondo, 2015 (HWR-1015). 2 LP records."
    u = split(cite, "Austin, TX", "Howe Records; Mondo", "2015")
    got, _ = review.check_imprint({"imprint": [{"place": "Austin, TX", "publisher": "Howe Records"}], "date": "2015"}, u)
    assert [(p["place"], p["publisher"]) for p in got["imprint"]["value"]] == [("Austin, TX", "Howe Records"), ("Austin, TX", "Mondo")]


def test_a_place_that_also_stands_in_the_title_is_found_where_the_statement_is():
    u = split("Finlayson, Iain. Tangier: City of the Dream. London: Harper Collins, 1992.", "London", "Harper Collins", "1992")
    got, dropped = review.check_imprint({"imprint": [{"place": "London", "publisher": "Harper Collins"}], "date": "1992"}, u)
    assert not dropped and got["imprint"]["value"][0]["offset"] == u["cite"].index("London: Harper")
    # A place and a publisher that are both printed, but not as "place: publisher", are not a statement.
    got, dropped = review.check_imprint({"imprint": [{"place": "Tangier", "publisher": "Harper Collins"}], "date": "1992"}, u)
    assert not got and dropped[0][1] == "the place and the publisher are not printed as place: publisher"


def test_an_item_with_no_statement_of_its_own_is_judged_against_its_heading():
    # "[N.p., 1968?]" has neither place nor publisher, which is what the rules recorded.
    assert review.unstated(split("[N.p., 1968?]. Staplebound.", "[n.p.]", "[n.p.]", "1968"), "APO-33 Bulletin.", 0)[0] \
        == "confirmed: neither place nor publisher is printed"
    # A postcard under a heading that prints the statement was given the heading's.
    head = "William S. Burroughs. Santa Fe, N.M.: Gallery Casa Sin Nombre, 1988."
    card = split("[Promotional Postcard] 12 x 16 cm. cardstock.", "Santa Fe, N.M.", "Gallery Casa Sin Nombre", "1988")
    assert review.unstated(card, head, len("William S. Burroughs"))[0].startswith("confirmed: printed in the entry heading")
    # What the rules took for an imprint here is the heading's title.
    head = "Concrete and Buckshot: William S. Burroughs, Paintings 1987−1996."
    card = split("[Promotional Postcard] 16 x 11 cm. cardstock.", "Concrete and Buckshot", "William S. Burroughs, Paintings", "1987−1996")
    outcome, row = review.unstated(card, head, len(head) - 1)
    assert outcome.startswith("removed") and row["value"].startswith("Concrete and Buckshot: ")


def test_the_published_file_carries_the_reviewed_imprints():
    text = (BIB / "abr50.ttl").read_text(encoding="utf-8")

    def block(edition):
        start = text.index(f"wsbi:abr50-{edition} a bf:Instance ;")
        return text[start:text.index(" .\n\n", start)]

    assert 'rdfs:label "Columbia, S. Carolina"' in block("i53") and 'rdfs:label "Carolina"' not in block("i53")
    assert 'rdfs:label "Grove Press"' in block("a26a") and "distributed by" not in block("a26a").split("dcterms:")[0]
    assert block("e74c").count("bf:ProvisionActivity") == 2
    assert "bf:agent" not in block("c302") and 'bf:date "1970"' in block("c302")
    assert "bf:provisionActivity" not in block("b28b")              # the entry's title, never an imprint
    report = json.loads((BIB / "review" / "report.json").read_text(encoding="utf-8"))["imprints_the_rules_split"]
    assert report["confirmed"] > 1100 and report["changed"] == 23
    assert not any(key.startswith("left as the rules had it") for key in report)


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


def test_a_copyright_year_is_not_the_date_of_origin_where_a_date_is_printed():
    import review_apply
    # The year of an edition is the first full year before any copyright sign.
    year_of = review_apply.year_of
    assert year_of("1966, ©1959") == "1966" and year_of("[1964], ©1953") == "1964"
    assert year_of("1973 [i.e., 1975]") == "1973" and year_of("1992?") == "1992"
    # A date with no full year gives none, copyright year or not: the edition is of that decade.
    assert review_apply.year_of("[197?], ©1959") is None and review_apply.year_of("[197x?]") is None
    assert review_apply.year_of("[n.d.]") is None
    # Where the copyright year is the only date printed, it stands in.
    assert review_apply.year_of("©1996") == "1996" and review_apply.year_of("© 1998") == "1998"
    assert review_apply.origin_is_copyright_year("[197?], ©1959", "1959")
    assert not review_apply.origin_is_copyright_year("©1996", "1996")
    assert not review_apply.origin_is_copyright_year("[1964], ©1953", "1964")
    assert not review_apply.origin_is_copyright_year("[197x?]", "1959")


def test_the_published_file_dates_no_edition_by_a_copyright_year_it_prints_after_a_date():
    from rdflib import BNode, Graph, Namespace, RDF, URIRef
    import review_apply
    bf = Namespace("http://id.loc.gov/ontologies/bibframe/")
    g = Graph().parse(BIB / "abr50.ttl")
    d148 = URIRef("https://wsburroughs.link/data/Instance/abr50-d148")
    # D148 prints "[197?], ©1959": a Lisbon edition of the 1970s, which the rules had dated 1959.
    assert g.value(d148, bf.originDate) is None and str(g.value(d148, bf.copyrightDate)) == "1959"
    assert [str(g.value(p, bf.date)) for p in g.objects(d148, bf.provisionActivity)] == ["[197?], ©1959"]
    # An edition that prints only a copyright year keeps it; one dated to a decade has no year.
    assert str(g.value(URIRef("https://wsburroughs.link/data/Instance/abr50-e136"), bf.originDate)) == "1996"
    assert g.value(URIRef("https://wsburroughs.link/data/Instance/abr50-e7c"), bf.originDate) is None
    for edition in g.subjects(RDF.type, bf.Instance):
        origin = g.value(edition, bf.originDate)
        for statement in g.objects(edition, bf.provisionActivity):
            if origin is not None and not isinstance(edition, BNode):
                printed = str(g.value(statement, bf.date) or "")
                assert not review_apply.origin_is_copyright_year(printed, str(origin)), edition
    log = (BIB / "review" / "origin_dates_removed.jsonl").read_text(encoding="utf-8")
    removed = [json.loads(line) for line in log.splitlines()]
    assert [(r["id"], r["removed"], r["date_printed"]) for r in removed] == [("D148", "1959", "[197?], ©1959")]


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


def test_an_address_is_read_only_where_the_citation_says_the_edition_is_posted():
    import review_apply
    cite = "v. 4.0. University of California eScholarship Repository (2016). Posted at: http://escholarship.org/uc/item/0xj4d6bm"
    assert review_apply.posted_at(cite) == "http://escholarship.org/uc/item/0xj4d6bm"
    assert review_apply.posted_at(cite + " ") == "http://escholarship.org/uc/item/0xj4d6bm"
    # An address printed anywhere else may be a publisher's site or a source, not the edition.
    assert review_apply.posted_at("See http://example.org/x for more. London, 1999.") is None
    assert review_apply.posted_at("Posted at: http://example.org/x and elsewhere") is None
    assert review_apply.posted_at("London: Calder, 1964. Hardbound in dustjacket.") is None
    # A full stop that closes the citation is not part of the address, and a brace is no part of one.
    assert review_apply.posted_at("Posted at: http://example.org/x.") == "http://example.org/x"
    assert review_apply.posted_at("Posted at: http://example.org/a.b/c") == "http://example.org/a.b/c"
    assert review_apply.posted_at("Posted at: http://example.org/{x}") is None
    # The bibliography prints one for its own earlier versions and nothing else, and the file has those four.
    text = (BIB / "abr50.ttl").read_text(encoding="utf-8")
    assert text.count("\n    bf:electronicLocator <http://escholarship.org/uc/item/") == 4
    # Version 5.0 is not an entry of itself: its record is written whole, and is the only edition with no citation.
    assert review_apply.RECORD_50 in text and "dcterms:bibliographicCitation" not in review_apply.RECORD_50
    assert text.count("\n    bf:electronicLocator ") == 5


def test_the_record_of_version_50_is_written_whole_wherever_it_stands():
    """What `apply` does for the record, on texts of its own: the committed file shows only that
    one run once left it right."""
    import review_apply
    record, name, with_record = review_apply.RECORD_50, review_apply.EDITION_50, review_apply.with_record
    dataset = ("wsb:abr50 a void:Dataset ;\n    dcterms:source <https://escholarship.org/uc/item/61h5s0mr> ;\n"
               "    prov:wasDerivedFrom <https://escholarship.org/uc/item/61h5s0mr> .")
    i12 = "wsbw:abr50-i12 a bf:Work ;\n" + review_apply.I12_LISTED + " ;\n    rdfs:label \"I12\" ."
    other = "wsbi:abr50-a1a a bf:Instance ;\n    rdfs:label \"Junkie\" ."
    before = "@prefix x: <x> .\n\n" + dataset + "\n\n" + other + "\n\n" + i12 + "\n"
    after, done = with_record(before)
    # The first run points the rendering at the record, writes it after the rendering's block and lists it.
    assert done == ["pointed dcterms:source at the record", "pointed prov:wasDerivedFrom at the record",
                    "wrote the record", "listed the record under I12"]
    assert "escholarship.org/uc/item/61h5s0mr> ;\n    prov" not in after and after.count(record) == 1
    assert after.index(dataset.split(";")[0]) < after.index(record) < after.index(other) and other in after
    assert review_apply.I12_LISTED + ",\n        " + name + " ;" in after
    # A second run changes nothing and says so.
    assert with_record(after) == (after, [])
    # A record that was changed by hand is put back whole, and its neighbours are untouched.
    spoiled = after.replace('bf:date "2023-08-15"', 'bf:date "2023"')
    assert spoiled != after and with_record(spoiled) == (after, ["replaced the record"])
    # The same where the record is the last block of the file, with a line end after it or none:
    # until 5 December 2026 it was not found there and a second record was written.
    for tail in ("\n", ""):
        moved = after.replace("\n\n" + record, "").rstrip("\n") + "\n\n" + record + tail
        assert moved.count(record) == 1 and with_record(moved) == (moved, [])
        again, did = with_record(moved.replace('bf:date "2023-08-15"', 'bf:date "2023"'))
        assert again == moved and did == ["replaced the record"]
    # A file in a shape the rule does not know is refused, not guessed at.
    for strange in (before.replace(review_apply.I12_LISTED, "    bf:hasInstance wsbi:abr50-i12a"),
                    before.replace("dcterms:source <https://escholarship.org/uc/item/61h5s0mr>", "dcterms:source <x>"),
                    after + "\n" + record + "\n"):
        with pytest.raises(AssertionError):
            with_record(strange)


def test_repointing_twice_changes_nothing_more():
    once, _ = repoint.repoint(FRAGMENT, SUCCESSORS)
    twice, report = repoint.repoint(once, SUCCESSORS)
    assert twice == once and report["changed"] == {}


def test_every_item_in_the_catalogue_names_an_edition_the_bibliography_has():
    text = (REPO / "data.ttl").read_text(encoding="utf-8")
    book = (BIB / "abr50.ttl").read_text(encoding="utf-8")
    named = re.findall(r"^    bf:itemOf wsbi:(\S+) ;$", text, flags=re.M)
    assert len(named) == 289 and set(named) <= set(re.findall(r"^wsbi:(abr50-\S+) a bf:Instance ;$", book, flags=re.M))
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


# ---- naming the edition of a copy that named none (bibliography/scripts/link_copies.py)
import link_copies  # noqa: E402

UNLINKED = """wsbit:the-finger-1 a bf:Item ;
    bf:heldBy [ a bf:Agent ;
            rdfs:label "Bradley P. Allen" ] ;
    bf:note [ a bf:Note ;
            rdf:value "London: Penguin Books, 2018." ] ;
    bf:originDate "2018" ;
    dc:title "The Finger" .

wsbit:bloom-1 a bf:Item ;
    bf:originDate "1967" ;
    dc:title "BLOOM" .

wsbit:junkie-1 a bf:Item ;
    bf:itemOf wsbi:abr50-a1a ;
    bf:originDate "1953" ;
    dc:title "Junkie" .
"""
CITED = {"abr50-a82": "The Finger. (Penguin Modern; 25) [London]: Penguin Books, 2018. Softbound; eBook.",
         "abr50-a1b": "London: Digit Books, 1957.", "abr50-h3": "Schönebeck [Germany]: Moloko +, 2020. Softbound."}


def row(item, edition, decided_by="imprint"):
    return {"item": item, "edition": edition, "decided_by": decided_by}


def test_a_copy_that_named_no_edition_is_given_the_one_decided_for_it():
    text, report = link_copies.link(UNLINKED, [row("the-finger-1", "abr50-a82")], CITED)
    assert report == {"linked": ["the-finger-1"], "already_linked": [], "refused": {}}
    # One line more, where rdflib would write it, and every other line as it was.
    assert text == UNLINKED.replace('"Bradley P. Allen" ] ;\n', '"Bradley P. Allen" ] ;\n    bf:itemOf wsbi:abr50-a82 ;\n')
    assert link_copies.link(text, [row("the-finger-1", "abr50-a82")], CITED) == (
        text, {"linked": [], "already_linked": ["the-finger-1"], "refused": {}})


def test_a_link_is_refused_where_it_cannot_be_right():
    rows = [row("junkie-1", "abr50-a1b"),           # the copy already names another edition
            row("bloom-1", "abr50-zz9"),            # no such edition
            row("the-finger-1", "abr50-a1b"),       # the edition was not published in the copy's year
            row("nothing-1", "abr50-a82")]          # no such copy
    text, report = link_copies.link(UNLINKED, rows, CITED)
    assert text == UNLINKED and report["linked"] == [] and set(report["refused"]) == {r["item"] for r in rows}
    assert "already names wsbi:abr50-a1a" in report["refused"]["junkie-1"]
    # Where the years differ, only the owner's decision makes the link.
    text, report = link_copies.link(UNLINKED, [row("bloom-1", "abr50-h3", "owner")], CITED)
    assert report["linked"] == ["bloom-1"] and '"1967" ;' in text and "    bf:itemOf wsbi:abr50-h3 ;\n    bf:originDate" in text


def test_every_decided_link_is_in_the_catalogue_and_the_rest_name_no_edition():
    from rdflib import Graph, Namespace, RDF, URIRef
    bf = Namespace("http://id.loc.gov/ontologies/bibframe/")
    rows = link_copies.decisions()
    assert len(rows) == 12 and all(r["basis"] and r["decided_by"] in ("imprint", "owner") for r in rows)
    g = Graph().parse(REPO / "data.ttl")
    base = "https://wsburroughs.link/data/"
    for r in rows:
        assert list(g.objects(URIRef(base + "Item/" + r["item"]), bf.itemOf)) == [URIRef(base + "Instance/" + r["edition"])]
    text = (REPO / "data.ttl").read_text(encoding="utf-8")
    assert link_copies.link(text, rows, link_copies.citations())[1]["linked"] == []      # a second run adds nothing
    # The wish list's two false entries: the copies of A82 and A83 are now copies of them.
    held = {str(e) for e in g.objects(None, bf.itemOf)}
    assert {base + "Instance/abr50-a82", base + "Instance/abr50-a83"} <= held
    assert sum(1 for i in g.subjects(RDF.type, bf.Item) if not list(g.objects(i, bf.itemOf))) == 31
    runs = json.loads((BIB / "copies_linked_report.json").read_text(encoding="utf-8"))
    assert sum(len(run["linked"]) for run in runs) == 12 and not any(run["refused"] for run in runs)
