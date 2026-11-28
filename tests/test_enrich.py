"""Tests for the enrichment pipeline. Run from the repository root: pytest tests/test_enrich.py"""
from pathlib import Path

from rdflib import BNode, Graph, RDF, RDFS

from enrich import entities, extract, validate, verify
from enrich import reconcile as rc
from enrich.common import BF, BFLC, SKOS

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data.ttl"


def test_source_still_parses():
    assert len(Graph().parse(str(DATA), format="turtle")) > 0


def test_no_blank_entities_left(out):
    g = Graph().parse(str(out / "build" / "data.linked.ttl"), format="turtle")
    for cls in (BF.Agent, BF.Place, BF.Role):
        assert not [n for n in g.subjects(RDF.type, cls) if isinstance(n, BNode)]


def test_transcribed_places_are_kept(out):
    src = Graph().parse(str(DATA), format="turtle")
    g = Graph().parse(str(out / "build" / "data.linked.ttl"), format="turtle")
    stated = sum(1 for pa in src.subjects(RDF.type, BF.ProvisionActivity)
                 for _ in src.objects(pa, BF.place))
    assert len(list(g.subject_objects(BFLC.simplePlace))) == stated


def test_everything_validates(out):
    result = validate.run(DATA, out)
    assert result["ok"], result["problems"]
    assert result["source_quotes_checked"] > 0


def note(text):
    return {"item": "x-1", "uri": "https://wsburroughs.link/data/Item/x-1", "note": text,
            "title": "X", "date": "1970", "instances": []}


def facets(text):
    return [(r["facet"], r["value"]) for r in extract.extract_note(note(text))]


def test_rule_limitation_and_signature():
    got = facets("Bonn: Expanded Media Editions, 1973. Number 22 of 100, signed by Burroughs.")
    assert ("limitation", {"designation": "22", "designation_type": "number", "series_size": 100}) in got
    assert ("signature", {"signer": "Burroughs"}) in got


def test_rule_ignores_signed_components():
    got = facets("Cambridge: A Press, 1971. Includes four prints signed by Brion Gysin laid in.")
    assert not [f for f, _ in got if f == "signature"]


def test_rule_as_issued_is_not_a_defect_or_a_jacket():
    got = facets("New York: A Press, 1984. Without dust jacket as issued.")
    assert not [f for f, _ in got if f in ("condition", "housing")]


def test_rule_dealer_words_are_not_the_collectors():
    got = facets('Paris: A Press, 1969. Per James Musser: "Fine. Signed by Burroughs." Schottlaender A1.')
    assert [f for f, _ in got] == ["dealer_description"]


def test_verifier_rejects_ungrounded_claims():
    item = note("London: A Press, 1970. Number 12 of 10.")
    bad_span = {"facet": "condition", "span": "Slightly worn.", "value": {}, "method": "llm"}
    bad_number = {"facet": "limitation", "span": "Number 12 of 10", "method": "rules",
                  "value": {"designation": "12", "designation_type": "number", "series_size": 10}}
    assert verify.check(bad_span, item, [])
    assert verify.check(bad_number, item, [])


PERSON = {"label": "Carl Weissner", "first_year": "1969", "titles": "The Braille Film|Cut Up"}


def cand(qid, **kw):
    base = {"qid": qid, "occ": {"translator"}, "born": {"1940-06-17T00:00:00Z"},
            "viaf": {"1"}, "anchored": {"false"}, "work": set(), "links": {"5"}}
    base.update(kw)
    return base


def test_person_exact_needs_corroboration():
    assert rc.decide_person(PERSON, [cand("Q1", anchored={"true"})])[0] == "exact"
    assert rc.decide_person(PERSON, [cand("Q1", work={"The Braille Film"})])[0] == "exact"
    assert rc.decide_person(PERSON, [cand("Q1")])[0] == "close"


def test_person_ambiguous_or_implausible_gets_no_link():
    assert rc.decide_person(PERSON, [cand("Q1"), cand("Q2")])[0] == "none"
    assert rc.decide_person(PERSON, [cand("Q1", born={"1975-01-01T00:00:00Z"})])[0] == "none"
    assert rc.decide_person(PERSON, [cand("Q1", occ={"footballer"})])[0] == "none"


def test_org_needs_matching_place():
    e = {"label": "Grove Press", "first_year": "1962", "places": "New York"}
    c = {"qid": "Q9", "type": {"publishing company"}, "place": {"New York"},
         "inception": {"1947-01-01T00:00:00Z"}}
    assert rc.decide_org(e, [c])[0] == "exact"
    assert rc.decide_org(e, [dict(c, place={"Chicago"}, inception=set())])[0] == "none"


def test_place_decisions():
    berkeley = [{"qid": "Q1", "type": {"city"}, "admin": {"California"}, "links": {"150"}},
                {"qid": "Q2", "type": {"town"}, "admin": {"Gloucestershire"}, "links": {"40"}}]
    assert rc.decide_place({"label": "Berkeley, Calif."}, berkeley)[1]["qid"] == "Q1"
    cambridge = [{"qid": "Q1", "type": {"city"}, "links": {"200"}},
                 {"qid": "Q2", "type": {"city"}, "links": {"140"}}]
    assert rc.decide_place({"label": "Cambridge"}, cambridge)[0] == "none"
    paris = [{"qid": "Q90", "type": {"capital city"}, "links": {"400"}},
             {"qid": "Q2", "type": {"city"}, "links": {"60"}}]
    assert rc.decide_place({"label": "Paris"}, paris)[0] == "exact"
    # A bare country name is the country, not a township that happens to share it.
    germany = [{"qid": "Q183", "type": {"country", "sovereign state"}, "links": {"405"}},
               {"qid": "Q1750800", "type": {"township of Pennsylvania"}, "links": {"11"}},
               {"qid": "Q41304", "type": {"historical country"}, "links": {"40"}}]
    assert rc.decide_place({"label": "Germany"}, germany)[:2] == ("exact", germany[0])
    # A city and the state named after it are both well known: the city stays the reading.
    new_york = [{"qid": "Q60", "type": {"city"}, "links": {"300"}}, {"qid": "Q1384", "type": {"U.S. state"}, "links": {"250"}}]
    assert rc.decide_place({"label": "New York"}, new_york)[1]["qid"] == "Q60"
    # One obscure candidate is not enough to call an unqualified name exact.
    krakow = [{"qid": "Q6435946", "type": {"census-designated place in the United States"}, "links": {"14"}}]
    assert rc.decide_place({"label": "Krakow"}, krakow)[0] == "close"


# ---- reconciliation: the query layer, with the network stubbed out
def test_failed_batch_is_halved_until_the_bad_value_is_isolated(monkeypatch):
    monkeypatch.setattr(rc, "PAUSE", 0)
    asked = []

    def fake(query, label="", retries=4):
        asked.append(query)
        if "bad" in query:
            raise rc.QueryFailed(label)
        return [{"v": query}]

    monkeypatch.setattr(rc, "sparql", fake)
    rows, failed = rc.batches("%(values)s", ["a", "bad", "c", "d"], " ".join, 4, "test")
    assert failed == ["bad"]
    assert sorted(r["v"] for r in rows) == ["a", "c d"]


def test_incomplete_lookup_is_reported_not_decided(monkeypatch):
    monkeypatch.setattr(rc, "PAUSE", 0)
    item = "http://www.wikidata.org/entity/Q1"

    def fake(query, label="", retries=4):
        if "names" in label:
            return [{"name": "Ann Example", "item": item}]
        raise rc.QueryFailed(label)                  # the candidate's properties cannot be read

    monkeypatch.setattr(rc, "sparql", fake)
    cands, incomplete = rc.fetch("person", ["Ann Example"], anchor="http://www.wikidata.org/entity/Q0")
    assert incomplete == {"Ann Example"}
    assert [c["qid"] for c in cands["Ann Example"]] == ["Q1"]


# ---- entities: the same input must always give the same names
def test_entity_step_gives_the_same_result_every_time(tmp_path):
    """Blank nodes get new identifiers on every parse, so anything that depends on the order
    they are met in can change from one build to the next. Nothing in the output may."""
    outputs = []
    for run in ("a", "b", "c"):
        out = tmp_path / run
        (out / "reconciliation").mkdir(parents=True)
        entities.build(DATA, out)
        table = (out / "reconciliation" / "entities.csv").read_bytes()
        g = Graph().parse(str(out / "build" / "data.linked.ttl"), format="turtle")
        names = sorted((str(s), str(p), str(o)) for s, p, o in g
                       if not isinstance(s, BNode) and p in (RDFS.label, SKOS.altLabel))
        outputs.append((table, names))
    assert outputs[0] == outputs[1] == outputs[2]


def test_ties_are_broken_the_same_way_whatever_the_order():
    import collections
    one = collections.Counter(["Viking/Penguin", "Viking Penguin", "Viking Penguin", "Viking/Penguin", "Viking"])
    other = collections.Counter(["Viking", "Viking Penguin", "Viking/Penguin", "Viking/Penguin", "Viking Penguin"])
    assert entities.ranked(one) == entities.ranked(other) == ["Viking Penguin", "Viking/Penguin", "Viking"]


def test_an_items_contributors_are_found_through_the_edition_that_replaced_their_record():
    """data.ttl names a 5.0 edition for each copy; the editor and illustrator are on the 4.0
    record that edition replaced, which is how a surname in a note is resolved."""
    from rdflib import Graph, URIRef
    from enrich.common import edition_records
    g = Graph().parse(data="""
        @prefix bf: <http://id.loc.gov/ontologies/bibframe/> . @prefix dcterms: <http://purl.org/dc/terms/> .
        @prefix : <https://example.org/> .
        :copy a bf:Item ; bf:itemOf :new .
        :old a bf:Instance ; dcterms:isReplacedBy :new .
        :unrelated a bf:Instance ; dcterms:isReplacedBy :other .
        :loose a bf:Item ; bf:itemOf :old .
    """, format="turtle")
    ex = "https://example.org/"
    assert edition_records(g, URIRef(ex + "copy")) == [URIRef(ex + "new"), URIRef(ex + "old")]
    assert edition_records(g, URIRef(ex + "loose")) == [URIRef(ex + "old")]      # recorded against the record itself
