"""What a reasoner made of the published data, and the document's account of it.

publish/reasoner.py runs the OWL 2 RL rules (owlrl) over the six vocabularies' files and the eight graphs
together. It is run by hand: the files are not in the repository and a run takes minutes. So this does not run
it. What it holds:

  - the reasoner as installed does on a small ontology made here what the report says it does: it reports a
    contradiction that is seeded, and it does not report a date where a date and time is declared;
  - publish/reasoner_report.json is of the files publish/declarations.json was read from and of the seeded
    cases as the module now has them, and every one that the rules cover came out as expected;
  - every figure ONTOLOGY.md gives in "What a reasoner makes of the data" is the report's.

What this cannot hold: that the report is of the data as it now stands. The report gives the date of its run and
the size of each layer then, and the document says which release that was.
"""
import json
import re
from pathlib import Path

import owlrl
import pytest
from rdflib import Graph

from publish import conformance, reasoner

REPO = Path(__file__).resolve().parents[1]
REPORT = json.loads(reasoner.REPORT.read_text(encoding="utf-8"))
WORDS = ("no one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen "
         "seventeen eighteen nineteen twenty").split()
SMALL = """@prefix : <https://example.org/> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> . @prefix xsd: <http://www.w3.org/2001/XMLSchema#> .
:Made owl:disjointWith :Making . :madeAt rdfs:domain :Made ; rdfs:range xsd:dateTime . :made rdfs:domain :Making .
:OneOrOther owl:unionOf ( :Made :Making ) . :Neither owl:disjointWith :Made, :Making . :about rdfs:range :OneOrOther .
:first :madeAt "2026-12-01T00:00:00Z"^^xsd:dateTime ; rdfs:label "the first" .
"""
# The rows of the document's second table: the class a row names in code, and the kinds of thing, as stated,
# whose nodes it counts.
ENTAILED = [
    ("bf:Work", [["bf:Instance"], ["bf:Item"], ["bf:Item", "bf:Text"], ["wsbv:Impression"], ["wsbv:Issue"]]),
    ("bf:Instance", [["bf:Item"]]),
    ("arm:Marking", [["bf:Item"], ["bf:Item", "bf:Text"]]),
    ("skos:Concept", [["bf:Agent"], ["bf:Agent", "bf:Person"], ["bf:Place"], ["bf:Role"]]),
    ("skos:Concept", [["no type stated"]]),
    ("arm:Enclosure", [["arm:Binding"]]),
]


def said(seed):
    """What the reasoner reports of the small ontology with these statements added."""
    return reasoner.closed(Graph().parse(data=SMALL + seed, format="turtle"))[2]


def section():
    text = (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    text = text[text.index("## What a reasoner makes of the data\n"):]
    return text[:text.index("\n## ", 5)]


def tables(text):
    """Each table of the text as rows of cells, without its heading and rule."""
    found, rows = [], []
    for line in text.splitlines() + [""]:
        if line.startswith("|"):
            rows.append([c.strip() for c in line.strip().strip("|").split("|")])
        elif rows:
            found.append(rows[2:])
            rows = []
    return found


def test_the_reasoner_finds_what_the_report_says_it_finds():
    assert owlrl.__version__ == REPORT["reasoner"]["version"]
    assert said("") == []
    assert "Disjoint classes" in said(":x a :Made, :Making .")[0]
    assert "Disjoint classes" in said(':x :madeAt "2026-12-02T00:00:00Z"^^xsd:dateTime ; :made :y .')[0]   # by two domains
    assert "Disjoint classes" in said(':x :madeAt "yesterday" .')[0]                 # a plain string is an xsd:string
    assert "does not match its datatype" in said(':x :madeAt "2026-13-45T00:00:00Z"^^xsd:dateTime .')[0]


def test_the_reasoner_misses_what_the_report_says_it_misses():
    """The limits the document states. If one of these starts to be reported, the document is out of date."""
    assert said(':x :madeAt "2026-12-01"^^xsd:date .') == []                         # a date where a date and time is declared
    assert said(":x :about :y . :y a :Neither .") == []                              # outside every member of a union
    assert said(':x :about "a string" .') == []                                      # a string where a resource is declared
    # A plain string is passed over unless it is given its datatype first, which is why the module gives it.
    from owlrl.OWLRL import OWLRL_Semantics
    from rdflib import URIRef

    g = Graph().parse(data=SMALL + ':x :madeAt "yesterday" .', format="turtle")
    OWLRL_Semantics(g, axioms=False, daxioms=False, rdfs=False).closure()
    assert not list(g.objects(None, URIRef(reasoner.ERROR)))


def test_the_report_is_of_the_files_and_the_cases_the_repository_names():
    table = conformance.declarations()["vocabularies"]
    assert {k: v["sha256"] for k, v in REPORT["files"].items()} == {k: v["file"]["sha256"] for k, v in table.items()}
    assert [(p["probe"], p["expected"], p["seed"]) for p in REPORT["probes"]] == reasoner.PROBES
    for p in REPORT["probes"]:
        if p["expected"] != "outside":
            assert p["reported"] == (p["expected"] == "inconsistent"), p["probe"]
    assert {p["expected"] for p in REPORT["probes"]} == {"consistent", "inconsistent", "outside"}
    # The disjointness the reasoner had to work with is what the conformance check's table declares.
    declared = sum(len(v["disjoint"]) for v in table.values())
    assert REPORT["axioms_in_the_six_vocabularies"]["class disjointness"] == declared
    assert Graph().parse(data=reasoner.WHAT_IF, format="turtle")             # the supposition is six statements
    assert REPORT["what_if"]["statements"] == 6


def test_the_document_gives_what_the_report_holds():
    text = section()
    flat = " ".join(text.split())
    runs, axioms = REPORT["runs"], REPORT["axioms_in_the_six_vocabularies"]
    assert f"owlrl {REPORT['reasoner']['version']}" in flat
    day = REPORT["run"].split("-")
    month = "January February March April May June July August September October November December".split()[int(day[1]) - 1]
    assert f"On {int(day[2])} {month} {day[0]}" in flat
    alone, all_ = runs["the vocabularies and vocab.ttl"], runs["the vocabularies and all eight graphs"]
    assert f"{alone['asserted']:,} statements, and {alone['after']:,} once the rules have run" in flat
    assert f"{all_['asserted']:,} and {all_['after']:,}" in flat
    assert all(r["consistent_under_these_rules"] for r in runs.values()) and not REPORT["errors"]
    assert "reports no error" in flat
    assert f"{sum(REPORT['layers'].values()):,} statements in the eight graphs" in flat
    assert f"declare {WORDS[axioms['class disjointness']]} class disjointnesses" in flat
    assert f"{WORDS[axioms['functional properties']]} functional property" in flat
    assert f"{WORDS[axioms['unions in a domain or range']]} unions" in flat

    cases, entailed = tables(text)
    # The seeded cases: every one, in the module's order, with what was expected and what the reasoner did.
    expected = {"consistent": "Nothing to report", "inconsistent": "A contradiction", "outside": "No rule for it"}
    assert [(c[0].replace("`", "").lower(), c[1], c[2]) for c in cases] == [
        (p["probe"].lower(), expected[p["expected"]], "Reported" if p["reported"] else "Silent") for p in REPORT["probes"]]
    assert f"{WORDS[len(cases)].capitalize()} cases" in flat

    # What the closure entails: each row's class and the number of nodes it is entailed of.
    count = lambda cls, kinds: sum(r["nodes"] for r in REPORT["entailed"]  # noqa: E731
                                   if r["entailed"] == cls and r["stated"] in kinds)
    assert [(re.findall(r"`([a-z]+:\w+)`", row[1]), row[2]) for row in entailed] == [
        ([cls], f"{count(cls, kinds):,}") for cls, kinds in ENTAILED]
    assert all(count(cls, kinds) for cls, kinds in ENTAILED)
    entities = sum(r["nodes"] for r in REPORT["entailed"] if r["entailed"] == "prov:Entity")
    assert f"`prov:Entity` of {entities:,}" in flat

    assert f"each of the {WORDS[REPORT['dates_typed_as_date_and_time']]} dates" in flat
    unions = REPORT["properties_declared_with_a_union"]
    assert not any(u["stated"] for u in unions.values())
    assert f"states none of the {WORDS[len(unions)]} properties" in flat
    for name, u in unions.items():
        if u["after"]:
            assert f"`{name}`, follows {u['after']:,} times" in flat
    assert not REPORT["what_if"]["errors"] and "would contradict nothing" in flat


def test_the_other_accounts_no_longer_say_no_reasoner_was_run():
    for path in ("ONTOLOGY.md", "publish/conformance_known.json"):
        assert "none was run" not in (REPO / path).read_text(encoding="utf-8"), path


def test_a_file_that_is_not_the_one_read_is_refused(tmp_path):
    other = tmp_path / "bibframe.rdf"
    other.write_text("<rdf:RDF xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'/>", encoding="utf-8")
    with pytest.raises(SystemExit) as stopped:
        reasoner.run({k: other for k in conformance.SOURCES}, tmp_path)
    assert "is not the file publish/declarations.json was read from" in str(stopped.value)
