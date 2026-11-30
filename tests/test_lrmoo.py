"""LRMOO.md reads two models' declarations; this holds the reading to a conversion and to queries that run.

What the eighteen questions read is converted to LRMoo 1.1.1 and CIDOC CRM 7.1.3 (publish/lrmoo.py), every
converted statement is checked against the domain and range its property declares, and each question,
written again in the two models (publish/lrmoo_questions.json), must return what the published question
returns. A verdict stays a judgement, but one a running query can rule out: a question whose query needs a
type on something else, or a note, is not "Declared".
"""
import json
import re
from pathlib import Path

import pyoxigraph as ox
import pytest

from publish import lrmoo
from publish import store as st

REPO = Path(__file__).resolve().parents[1]
QUESTIONS = json.loads((REPO / "web" / "src" / "questions.json").read_text(encoding="utf-8"))["questions"]
REWRITTEN = lrmoo.rewritten_questions(REPO)
# The test build is made without the committed Wikidata decisions, so the question about those links has no rows.
NEEDS_RECONCILIATION = {"X2"}


@pytest.fixture(scope="module")
def stores(out):
    src = st.load(out)
    dest, log = lrmoo.convert(src)
    return src, dest, log


def test_the_declarations_are_complete():
    # Every superclass, domain and range named is itself listed, so a chain of superclasses never runs out.
    for cls, supers in lrmoo.CLASSES.items():
        assert all(s in lrmoo.CLASSES for s in supers), cls
    for prop, (domain, range_) in lrmoo.PROPERTIES.items():
        assert domain in lrmoo.CLASSES and (range_ in lrmoo.CLASSES or range_ in lrmoo.PRIMITIVE), prop
    for cls, needed in lrmoo.NECESSARY.items():
        assert cls in lrmoo.CLASSES and all(p in lrmoo.PROPERTIES for p in needed), cls
    # LRMoo declares a copy a physical human-made thing; its scope note adds that a bounded one is an object too,
    # which is what lets a copy bear a feature (P56). The converter types each copy both ways.
    assert "E19_Physical_Object" not in lrmoo.ancestors("F5_Item")
    assert "E19_Physical_Object" in lrmoo.ancestors("E22_Human-Made_Object")
    with pytest.raises(KeyError):                              # a term that was not taken from a declaration cannot be used
        lrmoo.term("P62_depicts")


def test_every_converted_statement_keeps_to_its_declarations(stores):
    src, dest, log = stores
    assert lrmoo.violations(dest) == []
    assert log["statements"] == len(dest) > 15000
    # The checks are not vacuous: a wrong range, a wrong domain, an assignment that does not say what it asserts,
    # and a copy of two publications are each caught.
    bad = ox.Store()
    bad.extend(dest)
    item = next(iter(dest.quads_for_pattern(None, st.RDF_TYPE, lrmoo.term("F5_Item"), None))).subject
    edition = next(iter(dest.quads_for_pattern(None, st.RDF_TYPE, lrmoo.term("F3_Manifestation"), None))).subject
    g, loose = st.graph("evidence"), ox.BlankNode()
    bad.add(ox.Quad(item, lrmoo.term("P51_has_former_or_current_owner"), item, g))
    bad.add(ox.Quad(item, lrmoo.term("P190_has_symbolic_content"), ox.Literal("x"), g))
    bad.add(ox.Quad(loose, st.RDF_TYPE, lrmoo.term("E13_Attribute_Assignment"), g))
    bad.add(ox.Quad(item, lrmoo.term("R7_exemplifies"), edition, g))
    bad.add(ox.Quad(item, lrmoo.term("R7_exemplifies"), ox.NamedNode("https://example.org/another"), g))
    found = " ".join(lrmoo.violations(bad))
    assert "P51_has_former_or_current_owner: the object is not declared E39_Actor" in found
    assert "P190_has_symbolic_content: the subject is not declared E90_Symbolic_Object" in found
    assert "E13_Attribute_Assignment without P177_assigned_property_of_type (1)" in found
    assert "a copy exemplifies more than one publication" in found


def test_a_copy_of_a_series_comes_off_its_edition(stores):
    """R7 exemplifies is many to one, and LRMoo makes an issue a publication: this is what that does to the data."""
    src, dest, log = stores
    named = st.select(src, "SELECT ?item ?ed WHERE { GRAPH wsbg:data { ?item a bf:Item ; bf:itemOf ?ed } }")
    was = {(r["item"], r["ed"]) for r in named}
    direct = {(r["item"], r["ed"]) for r in lrmoo.select(dest, "SELECT ?item ?ed WHERE { ?item lrmoo:R7_exemplifies ?ed }")}
    assert len(direct) == len(was) == len({item for item, ed in direct})            # one publication for each copy
    moved = was - direct
    in_series = {r["item"] for r in st.select(src, "SELECT ?item WHERE { ?item wsbv:inSeries ?s }")}
    assert moved and {item for item, ed in moved} == in_series == {i for i, e in direct - was}
    assert log["notes"]["copies that exemplify a limitation series, and reach their edition only through it"] == len(in_series)
    # The edition is still reached, by a broader term between the two publications taken as product types.
    reached = lrmoo.select(dest, "SELECT ?item ?ed WHERE { ?item lrmoo:R7_exemplifies/crm:P127_has_broader_term? ?ed . "
                                 "FILTER NOT EXISTS { ?ed crm:P127_has_broader_term ?wider } }")
    assert {(r["item"], r["ed"]) for r in reached} == was
    # Every impression, issue, state, variant and series of the dataset is there: an event, a publication or a type.
    there = lrmoo.select(dest, "SELECT DISTINCT ?s WHERE { { ?s lrmoo:R27_materialized ?ed } UNION "
                               "{ ?s crm:P127_has_broader_term ?ed } }")
    were = st.select(src, "SELECT DISTINCT ?s WHERE { ?s wsbv:subdivisionOf ?ed }")
    assert {r["s"] for r in there} == {r["s"] for r in were}
    kinds = lrmoo.select(dest, "SELECT DISTINCT ?c WHERE { ?s crm:P127_has_broader_term ?ed ; a ?c }")
    assert {r["c"].rsplit("/", 1)[-1] for r in kinds} == {"F3_Manifestation", "E99_Product_Type", "E55_Type"}


def test_the_rewritten_questions_are_the_ones_that_need_a_local_term():
    local = [q["id"] for q in QUESTIONS if "wsbv:" in q["query"]]
    assert [q["id"] for q in REWRITTEN] == local
    for q in REWRITTEN:
        used = lrmoo.terms_used(q["query"])
        assert used and all(t in lrmoo.CLASSES or t in lrmoo.PROPERTIES for t in used), q["id"]
        # Nothing of BIBFRAME, ARM or PROV is left in a rewritten query, and a local term is there only as a type.
        assert not re.search(r"\b(bf|arm|armnote|prov|dc|dcterms):\w", q["query"]), q["id"]
        for local_term in re.findall(r"\bwsbv:\w+", q["query"]):
            as_a_type = rf"crm:P2_has_type {local_term}\b|\?what (= |IN \()[^)\n]*{local_term}\b"
            assert re.search(as_a_type, q["query"]), (q["id"], local_term)
        assert q["compare"] and q["query"] == q["query"].strip()


def test_a_running_query_can_rule_a_verdict_out():
    assert lrmoo.devices("?item crm:P51_has_former_or_current_owner ?o") == []
    assert lrmoo.devices("?item crm:P2_has_type wsbv:State") == ["P2_has_type"]
    assert lrmoo.devices("?s crm:P3_has_note ?point . ?d crm:P2_has_type wsbv:seriesSize") == ["P2_has_type", "P3_has_note"]
    used = lrmoo.terms_used("?as crm:P14.1_in_the_role_of wsbr:signer . ?m a crm:E37_Mark .")
    assert used == ["E37_Mark", "P14.1_in_the_role_of"]
    for q in REWRITTEN:
        assert q["verdict"] in ("Declared", "In part"), q["id"]
        if q["verdict"] == "Declared":                         # no general device, no local term, nothing left to explain
            assert not lrmoo.devices(q["query"]) and "wsbv:" not in q["query"] and not q.get("needs"), q["id"]
        else:                                                  # the reason is written down beside the query
            assert q.get("needs"), q["id"]
        assert lrmoo.devices(q["query"]) == [] or q["verdict"] == "In part", q["id"]
    # LRMOO.md gives the verdicts this file records, and says what was done and what did it.
    text = (REPO / "LRMOO.md").read_text(encoding="utf-8")
    said = dict(re.findall(r"^\| ([A-Z]\d+) \| .+ \| (Declared|In part) \|$", text, re.M))
    assert said == {q["id"]: q["verdict"] for q in REWRITTEN}
    assert "`publish/lrmoo.py`" in text and "`publish/lrmoo_questions.json`" in text
    assert "all eighteen return what the published question returns" in " ".join(text.split())


@pytest.mark.parametrize("q", REWRITTEN, ids=[q["id"] for q in REWRITTEN])
def test_a_question_asked_in_lrmoo_returns_what_the_dataset_returns(stores, q):
    src, dest, log = stores
    result = lrmoo.compare(src, dest, QUESTIONS, [q])[0]
    assert result["same"], (result["only_in_the_dataset"], result["only_in_lrmoo"], result.get("differ_for"))
    assert result["rows"] > 0 or q["id"] in NEEDS_RECONCILIATION
    if "each" in q:                                            # and not only for the edition or copy the question names
        assert result["asked_of"] > 20 and result["differ_for"] == []


def test_what_was_left_is_counted(stores):
    src, dest, log = stores
    left = log["not_converted"]
    assert left["a contributor in the role of dedicatee"] > 10
    assert any(k.endswith("wsbv:establishedBy") for k in left) and any(k.endswith("wsbv:designationType") for k in left)
    # Nothing the converter says it reads is reported as left, and everything reported is a count.
    assert all(isinstance(n, int) and n > 0 for n in left.values())
    assert not any(k.endswith(("wsbv:sourceQuote", "wsbv:point", "wsbv:ordinal", "wsbv:statedEditionSize")) for k in left)
    # Every fact about a copy asserts something: none was left with nothing to say.
    assert not any("nothing to assign" in k for k in left)
