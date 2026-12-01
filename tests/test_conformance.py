"""The data's use of the vocabularies it reuses is held to what those vocabularies declare.

publish/conformance.py checks every statement whose property is in publish/declarations.json, or is a local
property declared a kind of one, against the declared domain and range. publish/conformance_known.json lists the
findings that are known. This fails on anything beyond that list: a new finding, a listed one that has gone, a
known one in a new layer or on a new class, more of one than its entry allows, a term the table does not have, a
node on both sides of a declared disjointness. It also holds the figures ONTOLOGY.md gives to what the check finds.

The check runs on the layers the test build makes, with the committed links.ttl in place of the one the test
build writes: the test build has no Wikidata decisions, and the committed file is what an offline build publishes.

What this cannot hold: that publish/declarations.json is what the vocabularies' files say. The files are not in
the repository. The table keeps each file's size and SHA-256 for whoever has them, and the reader is tested here
on a small file of its own.
"""
import datetime
import hashlib
import json
import re
from pathlib import Path

import pyoxigraph as ox
import pytest

from publish import conformance
from publish import store as st

REPO = Path(__file__).resolve().parents[1]
LISTED = conformance.known()
BF, PROV, WSBV, XSD = (st.PREFIXES[k] for k in ("bf", "prov", "wsbv", "xsd"))
DISJOINT = {("arm:Enclosure", "arm:TextBlock"), ("prov:Activity", "prov:Entity"),
            ("prov:ActivityInfluence", "prov:EntityInfluence"), ("prov:Agent", "prov:InstantaneousEvent"),
            ("prov:Entity", "prov:InstantaneousEvent"), ("skos:Collection", "skos:Concept"),
            ("skos:Collection", "skos:ConceptScheme"), ("skos:Concept", "skos:ConceptScheme")}


@pytest.fixture(scope="module")
def checked(out):
    store = st.load(out)
    links = st.graph("links")
    store.remove_graph(links)
    store.load(path=str(REPO / "links.ttl"), format=ox.RdfFormat.TURTLE, to_graph=links)
    return store, conformance.Check(store).run()


def with_statements(store, added=(), removed=()):
    """A copy of the store with statements added to, or taken from, the layers named, and the report on it."""
    other = ox.Store()
    other.extend(store)
    for s, p, o, where in added:
        other.add(ox.Quad(s, ox.NamedNode(p), o, st.graph(where)))
    for q in removed:
        other.remove(q)
    return conformance.Check(other).run()


def test_the_reader_reads_what_a_file_declares(tmp_path):
    path = tmp_path / "small.ttl"
    path.write_text(f"""@prefix : <{BF}> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <{XSD}> .
<{BF[:-1]}> a owl:Ontology ; owl:versionInfo "9.9" .
:A a owl:Class ; rdfs:subClassOf :B ; owl:disjointWith :C . :B a owl:Class . :C a rdfs:Class .
:p a owl:ObjectProperty ; rdfs:domain [ a owl:Class ; owl:unionOf ( :A :C ) ] ; rdfs:range :B ; rdfs:subPropertyOf :q .
:q a owl:ObjectProperty ; rdfs:domain :B .
:s a owl:SymmetricProperty .
:d a owl:DatatypeProperty ; rdfs:range xsd:dateTime .
:r a owl:ObjectProperty ; rdfs:range [ a owl:Restriction ; owl:onProperty :p ; owl:someValuesFrom :A ] .
:T a rdfs:Datatype .
<https://example.org/elsewhere> a owl:Class .
""", encoding="utf-8")
    table = conformance.read({"bf": path}, today=datetime.date(2026, 1, 2))
    v = table["vocabularies"]["bf"]
    assert table["read"] == "2026-01-02" and v["version"] == ["9.9"]
    assert (v["file"]["bytes"], v["file"]["sha256"]) == (path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())
    assert v["file"]["triples"] > 20
    assert v["classes"] == {"A": {"subClassOf": [BF + "B"]}, "B": {"subClassOf": []}, "C": {"subClassOf": []}}
    assert v["properties"]["p"] == {"kind": ["ObjectProperty"], "domain": [[BF + "A", BF + "C"]], "range": [[BF + "B"]],
                                    "subPropertyOf": [BF + "q"]}
    assert v["properties"]["s"]["kind"] == ["SymmetricProperty"] and v["properties"]["d"]["range"] == [[XSD + "dateTime"]]
    assert v["disjoint"] == [[BF + "A", BF + "C"]] and v["disjoint_properties"] == []
    assert v["other"] == {"T": ["Datatype"]}                   # neither a class nor a property, and not filed as one
    assert v["class_expressions_not_read"] == ["r range"] and v["properties"]["r"]["range"] == []
    # A property takes the domain of the property it is a kind of, and a symmetric property is an object property.
    check = conformance.Check(ox.Store(), table)
    assert check.declared(BF + "p", "domain") == [[BF + "A", BF + "C"], [BF + "B"]]
    store = ox.Store()
    store.add(ox.Quad(ox.NamedNode("https://example.org/x"), ox.NamedNode(BF + "s"), ox.Literal("a string"), st.graph("data")))
    assert [conformance.key(f) for f in conformance.Check(store, table).run()["findings"]] == [
        ("bf:s", "range", "a literal where a resource is declared")]


def test_the_table_is_what_was_read():
    table = conformance.declarations()
    assert set(table["vocabularies"]) == set(conformance.SOURCES) and re.fullmatch(r"\d{4}-\d\d-\d\d", table["read"])
    for prefix, v in table["vocabularies"].items():
        assert (v["namespace"], v["source"]) == conformance.SOURCES[prefix] and v["classes"] and v["properties"], prefix
        assert re.fullmatch(r"[0-9a-f]{64}", v["file"]["sha256"]) and v["file"]["bytes"] > 20000, prefix
        assert v["class_expressions_not_read"] == [] and v["disjoint_properties"] == [], prefix
        for name, p in v["properties"].items():
            assert set(p["kind"]) & conformance.PROPERTY_KINDS, (prefix, name)
    props = lambda prefix: table["vocabularies"][prefix]["properties"]  # noqa: E731
    # The declarations the findings turn on, as the files give them.
    assert props("bf")["originDate"]["domain"] == [[BF + "Work"]] and props("bf")["date"]["domain"] == []
    assert props("bf")["source"]["kind"] == ["ObjectProperty"] and props("bf")["source"]["range"] == [[BF + "Source"]]
    assert props("bf")["instanceOf"]["domain"] == [[BF + "Instance"]] and props("bf")["instanceOf"]["range"] == [[BF + "Work"]]
    assert props("bf")["relatedTo"]["kind"] == ["SymmetricProperty"]
    arm = table["vocabularies"]["arm"]["namespace"]
    assert props("arm")["markedBy"]["domain"] == [[arm + "Marking"]] == props("arm")["marks"]["domain"]
    assert props("prov")["generatedAtTime"]["range"] == [[XSD + "dateTime"]]
    assert props("prov")["wasAttributedTo"]["domain"] == [[PROV + "Entity"]]
    assert props("prov")["wasAttributedTo"]["range"] == [[PROV + "Agent"]]
    # SKOS declares Concept on skos:semanticRelation only; a mapping property has it by being a kind of that.
    check = conformance.Check(ox.Store(), table)
    skos = table["vocabularies"]["skos"]["namespace"]
    assert props("skos")["exactMatch"]["domain"] == [] and props("skos")["closeMatch"]["domain"] == []
    for name in ("exactMatch", "closeMatch"):
        assert check.declared(skos + name, "domain") == [[skos + "Concept"]] == check.declared(skos + name, "range"), name
    # Every disjointness the six declare, by name. BIBFRAME declares none.
    pairs = {tuple(conformance.short(c) for c in pair) for v in table["vocabularies"].values() for pair in v["disjoint"]}
    assert pairs == DISJOINT and not table["vocabularies"]["bf"]["disjoint"]


def test_every_term_the_data_uses_is_declared(checked, monkeypatch):
    store, report = checked
    assert report["not_declared"] == []
    used = {k: v["properties_used"] + v["classes_used"] for k, v in report["vocabularies"].items()}
    assert used["bf"] > 40 and used["arm"] > 10 and all(used.values())
    # Every layer is checked but the two the dataset writes about itself, and skipping those hides no finding.
    assert set(report["layers_checked"]) == set(st.LAYERS) - {"vocab", "meta"} == set(st.LAYERS) - conformance.SKIP_LAYERS
    assert all(n > 1000 for n in report["layers_checked"].values())
    monkeypatch.setattr(conformance, "SKIP_LAYERS", set())
    everything = conformance.Check(store).run()
    assert {conformance.key(f) for f in everything["findings"]} == {conformance.key(f) for f in report["findings"]}
    assert everything["not_declared"] == []


def test_nothing_is_found_beyond_what_is_listed(checked):
    store, report = checked
    assert conformance.problems(report, LISTED) == []
    assert {tuple(d["classes"]) for d in report["disjoint"]} == DISJOINT
    for f in report["findings"]:
        assert f["kind"] in conformance.KINDS and 0 < f["count"] <= f["uses"] and f["example"], f["property"]
    for name, p in report["properties"].items():               # a statement that departs on both sides is counted once
        counts = [f["count"] for f in report["findings"] if f["property"] == name]
        assert max(counts, default=0) <= p["departing"] <= min(sum(counts), p["uses"]), name


def test_the_known_findings_say_what_each_is():
    keys = [conformance.key(f) for f in LISTED["findings"]]
    assert len(keys) == len(set(keys))
    for f in LISTED["findings"]:
        assert f["reading"] in LISTED["readings"] and f["note"] and f["where"] and f["layers"] and f["of"], f["property"]
        assert f["side"] in ("domain", "range") and f["kind"] in conformance.KINDS, f["property"]
        for where in f["where"]:                               # each origin names a file that is in the repository
            assert (REPO / where.split(",")[0]).exists(), where
    assert set(LISTED["readings"]) == {f["reading"] for f in LISTED["findings"]}
    assert "has not ruled" in LISTED["about"]


def test_the_document_gives_what_the_check_finds(checked):
    store, report = checked
    text = (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    section = text[text.index("## Use against declarations"):]
    section = section[:section.index("\n## ", 5)]
    flat = " ".join(section.split())
    how = [sum(1 for p in report["properties"].values() if p["checked"] == c)
           for c in ("domain and range", "resource or literal only", "nothing")]
    assert f"The data uses {sum(how)} such properties. {how[0]} declare a domain or a range" in flat
    assert f"{how[1]} more are held only to being given a resource or a literal" in flat
    assert f"the other {how[2]}" in flat
    # Each row of the table: its properties, how many of their statements depart, and what the departures are.
    rows = [[c.strip() for c in line.strip().strip("|").split("|")] for line in section.splitlines() if line.startswith("| `")]
    readings = {}
    for f in LISTED["findings"]:
        readings.setdefault(f["property"], set()).add(f["reading"])
    named = []
    for first, _, _, uses, what in rows:
        props = re.findall(r"`([a-z]+:\w+)`", first)
        named += props
        departing, total = (sum(report["properties"][p][k] for p in props) for k in ("departing", "uses"))
        assert uses == f"{departing:,} of {total:,}", first
        said = {r for r in LISTED["readings"] if r in what.lower()}
        assert said == set().union(*(readings[p] for p in props)), first
    assert sorted(named) == sorted(readings)                   # every property with a finding, once
    two = report["of_two_of_work_instance_item"]
    assert f"{['No', 'One', 'Two', 'Three', 'Four', 'Five'][len(two)]} copies in `data.ttl` are typed" in flat
    dated = ox.NamedNode(BF + "originDate")
    carrying = sum(1 for d in two if next(store.quads_for_pattern(ox.NamedNode(d["node"]), dated, None, None), None))
    assert f"{report['properties']['bf:originDate']['departing'] + carrying:,} in all" in flat


def test_the_check_is_not_vacuous(checked):
    """Each kind of departure, and each way a known one can widen, is found when it is added to a copy of the data."""
    store, report = checked
    first = lambda cls: next(iter(store.quads_for_pattern(None, st.RDF_TYPE, ox.NamedNode(cls), None))).subject  # noqa: E731
    item, work, edition = first(BF + "Item"), first(BF + "Work"), first(BF + "Instance")
    run, state = first(PROV + "Activity"), first(WSBV + "State")
    other = next(q.subject for q in store.quads_for_pattern(None, st.RDF_TYPE, ox.NamedNode(BF + "Instance"), None)
                 if q.subject != edition)
    nowhere = ox.NamedNode("https://example.org/nowhere")
    again = with_statements(store, [
        (work, BF + "itemOf", item, "data"),                                 # a work is not a copy, nor a copy an edition
        (item, BF + "heldBy", ox.Literal("a library"), "data"),              # an object property given a string
        (item, BF + "relatedTo", ox.Literal("another"), "data"),             # and a symmetric one, which is one too
        (item, BF + "copyrightDate", work, "data"),                          # a datatype property given a resource
        (run, PROV + "startedAtTime", ox.Literal("2026"), "data"),           # a string where a date and time is declared
        (nowhere, BF + "role", nowhere, "data"),                             # neither end has a type
        (item, BF + "notATerm", work, "data"),                               # not in the vocabulary
        (item, st.PREFIXES["rdf"] + "type", ox.NamedNode(BF + "NotAClass"), "data"),
        (run, PROV + "wasGeneratedBy", run, "evidence"),                     # an activity that is also an entity
        (state, BF + "originDate", ox.Literal("1970"), "impressions"),       # a known departure on a class it was not on
        (edition, BF + "originDate", ox.Literal("1970"), "series"),          # and in a layer it was not in
        (first(BF + "Agent"), BF + "instanceOf", edition, "data"),           # more of one than its entry allows
        (other, st.PREFIXES["rdf"] + "type", ox.NamedNode(BF + "Text"), "data")])    # an edition typed as a work too
    found = " | ".join(conformance.problems(again, LISTED))
    for expected in ("bf:itemOf / domain / of another class is found and not listed",
                     "bf:itemOf / range / of another class is found and not listed",
                     "bf:heldBy / range / a literal where a resource is declared is found and not listed",
                     "bf:relatedTo / range / a literal where a resource is declared is found and not listed",
                     "bf:copyrightDate / range / a resource where a literal is declared is found and not listed",
                     "prov:startedAtTime / range / of another datatype is found and not listed",
                     "bf:role / domain / untyped is found and not listed", "bf:role / range / untyped is found and not listed",
                     "bf:notATerm is used as a property and its vocabulary does not declare it",
                     "bf:NotAClass is used as a class and its vocabulary does not declare it",
                     "a node is on both sides of the disjointness of prov:Activity and prov:Entity",
                     "bf:originDate / domain / of another class is found on a class or datatype its entry does not list: "
                     "wsbv:State",
                     "bf:originDate / domain / of another class is found on a layer its entry does not list: series",
                     "bf:instanceOf / domain / of another class is found 4 times, and its entry allows 3",
                     f"{other.value} is typed as two of work, instance and item and is not listed"):
        assert expected in found, expected
    # A known finding put right has to come off the list, and one that leaves a layer has to leave its entry.
    strays = list(store.quads_for_pattern(None, ox.NamedNode(BF + "instanceOf"), None, st.graph("data")))
    strays = [q for q in strays if (q.subject, st.RDF_TYPE, ox.NamedNode(BF + "Item")) in
              {(t.subject, t.predicate, t.object) for t in store.quads_for_pattern(q.subject, st.RDF_TYPE, None, None)}]
    assert len(strays) == 3
    mended = " | ".join(conformance.problems(with_statements(store, removed=strays), LISTED))
    assert mended.count("bf:instanceOf") == 3 and mended.count("is listed and not found") == 3
    dated = list(store.quads_for_pattern(None, ox.NamedNode(BF + "originDate"), None, st.graph("impressions")))
    mended = " | ".join(conformance.problems(with_statements(store, removed=dated), LISTED))
    assert "is no longer found on a layer its entry lists: impressions" in mended


def test_the_module_fails_when_something_is_not_as_listed(out, capsys):
    """Run as a command on the test build, which has no Wikidata decisions: the close matches are listed and not there."""
    with pytest.raises(SystemExit) as stopped:
        conformance.main([str(out)])
    assert stopped.value.code == 1
    report = json.loads((out / "build" / "publish" / "conformance_report.json").read_text(encoding="utf-8"))
    assert any("skos:closeMatch" in p and "listed and not found" in p for p in report["problems"])
    assert "NOT AS LISTED" in capsys.readouterr().out
