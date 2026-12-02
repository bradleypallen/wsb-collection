"""What an OWL 2 RL reasoner makes of the published data read together with the vocabularies it reuses.

  python -m publish.reasoner bf=FILE bflc=FILE arm=FILE prov=FILE skos=FILE dcterms=FILE [ROOT]

publish/conformance.py holds each statement to the domain and range its property declares, one statement at a
time and without inference. This asks the other question: taken together, with everything the vocabularies'
axioms entail, do the data and the vocabularies contradict themselves, and what do they entail that the data
does not say? It is run by hand and not on every build: it needs the six ontology files, which are not in the
repository (SOURCES in publish/conformance.py gives each address), and takes several minutes. It refuses a file
that is not the one publish/declarations.json was read from. What it finds is written to
publish/reasoner_report.json, which is committed, and a test holds ONTOLOGY.md to that file.

The reasoner is owlrl, which applies the rules of the OWL 2 RL profile by forward chaining. The enrich
requirements install it, at the version the report names. Three things follow from that choice and bound what a
clean result means:

  the rules   OWL 2 RL has no rule for a union in a domain or range, so a value outside every member of one is
              not found. A description-logic reasoner (HermiT, Pellet) would find it; none was run.
  datatypes   OWL 2 does not list xsd:date among its datatypes, and owlrl sets it apart from no other. A date
              where a date and time is declared is therefore typed as both and nothing is reported. And owlrl
              sets two datatypes apart only when the graph holds a literal of each.
  strings     owlrl passes over a literal that carries no datatype, and rdflib leaves a plain string so. RDF 1.1
              makes a plain string an xsd:string, so every one is given that datatype before the rules run.

So that a clean result is not taken for more than it is, PROBES seeds one case at a time into the vocabularies
and records whether the reasoner reports it. Each says what is expected: "inconsistent", "consistent", or
"outside" where OWL 2 RL has no rule or no datatype for the case.

WHAT_IF is a supposition and is stated nowhere in the repository: impression, issue, state and variant set
apart from one another. The run reports whether the data as it stands would contradict it.

Every event of a run (each file read, each cycle of the rules with its time, each error, each probe) is a line
of build/publish/reasoner/log.jsonl under ROOT.
"""
import collections
import datetime
import hashlib
import json
import sys
import time
from pathlib import Path

import pyoxigraph as ox

from . import conformance
from . import store as st

HERE = Path(__file__).resolve().parent
REPORT = HERE / "reasoner_report.json"
ERROR = "http://www.daml.org/2002/03/agents/agent-ont#error"        # where owlrl writes what it calls an error
RDF, RDFS, OWL, XSD = (st.PREFIXES[k] for k in ("rdf", "rdfs", "owl", "xsd"))
FORMATS = {".ttl": "turtle", ".rdf": "xml", ".owl": "xml", ".nt": "nt"}
WHAT_IF = """@prefix wsbv: <https://wsburroughs.link/vocab/> . @prefix owl: <http://www.w3.org/2002/07/owl#> .
wsbv:Impression owl:disjointWith wsbv:Issue, wsbv:State, wsbv:Variant .
wsbv:Issue owl:disjointWith wsbv:State, wsbv:Variant .
wsbv:State owl:disjointWith wsbv:Variant .
"""
PROBE_PREFIXES = "@prefix ex: <https://example.org/> .\n" + "".join(
    f"@prefix {k}: <{st.PREFIXES[k]}> .\n" for k in ("prov", "skos", "arm", "bf", "wsbv", "owl", "xsd"))
PROBES = [
    ("nothing added", "consistent", ""),
    ("one thing typed as two disjoint classes", "inconsistent", "ex:a a prov:Entity, prov:Activity ."),
    ("the same, in ARM's one disjointness", "inconsistent", "ex:a a arm:Enclosure, arm:TextBlock ."),
    ("disjoint types that follow from two domains", "inconsistent", "ex:b prov:wasGeneratedBy ex:c ; prov:used ex:d ."),
    ("disjoint types through a chain of sub-properties", "inconsistent",
     "ex:k skos:exactMatch ex:w ; skos:hasTopConcept ex:z ."),
    ("a record of a link, as the dataset types it, used as an activity", "inconsistent",
     'ex:m a wsbv:Match ; prov:generatedAtTime "2026-12-01T00:00:00Z"^^xsd:dateTime ; prov:used ex:d .'),
    ("a string where a date and time is declared", "inconsistent", 'ex:m prov:generatedAtTime "yesterday" .'),
    ("a date and time that is no date", "inconsistent", 'ex:m prov:generatedAtTime "2026-13-45T00:00:00Z"^^xsd:dateTime .'),
    ("two different values of a functional property", "inconsistent",
     "ex:c skos:memberList ex:l1, ex:l2 . ex:l1 owl:differentFrom ex:l2 ."),
    ("a value where at most none is allowed", "inconsistent", "ex:i a prov:ActivityInfluence ; prov:hadActivity ex:act ."),
    ("a date where a date and time is declared, as the dataset writes prov:generatedAtTime", "outside",
     'ex:m prov:generatedAtTime "2026-12-01"^^xsd:date .'),
    ("a date that is no date", "outside", 'ex:m prov:generatedAtTime "2026-13-45"^^xsd:date .'),
    ("a value outside every member of a declared union", "outside", "ex:col skos:member ex:s . ex:s a skos:ConceptScheme ."),
    ("a string where a resource is declared, as the dataset writes bf:source", "outside", 'ex:n bf:source "A dealer" .'),
]


def typed(triples):
    """The same statements, each plain string given the datatype RDF 1.1 says it has."""
    from rdflib import Literal
    from rdflib.namespace import XSD as xsd

    for s, p, o in triples:
        if isinstance(o, Literal) and o.datatype is None and o.language is None:
            o = Literal(str(o), datatype=xsd.string)
        yield s, p, o


def closed(triples, say=None):
    """A graph of the statements with everything the OWL 2 RL rules add, and what the reasoner calls an error."""
    from owlrl.OWLRL import OWLRL_Semantics
    from rdflib import Graph, URIRef
    from rdflib.namespace import OWL as owl, RDF as rdf

    g = Graph()
    for t in typed(triples):
        g.add(t)
    asserted = len(g)

    class Logged(OWLRL_Semantics):
        cycle, began = 0, time.time()

        def rules(self, t, cycle_num):
            if cycle_num != Logged.cycle:
                if say:
                    say("cycle", number=cycle_num, graph=len(self.graph), errors_so_far=len(self.error_messages),
                        previous_cycle_seconds=round(time.time() - Logged.began, 1))
                Logged.cycle, Logged.began = cycle_num, time.time()
            super().rules(t, cycle_num)

    Logged(g, axioms=False, daxioms=False, rdfs=False).closure()
    errors = sorted({str(m) for m in g.objects(None, URIRef(ERROR))})
    nothing = sorted(str(s) for s in g.subjects(rdf.type, owl.Nothing))
    return g, {"asserted": asserted, "after": len(g), "cycles": Logged.cycle, "errors": len(errors),
               "members_of_owl_Nothing": len(nothing), "consistent_under_these_rules": not errors and not nothing}, errors


def census(g):
    """What the statements say in OWL's own words that could make a contradiction, and what the rules cannot use."""
    from rdflib.namespace import OWL as owl, RDF as rdf, RDFS as rdfs

    a = lambda cls: len(set(g.subjects(rdf.type, cls)))  # noqa: E731
    unions = {u for u in g.subjects(owl.unionOf, None)}
    return {"class disjointness": len(list(g.subject_objects(owl.disjointWith))),
            "property disjointness": len(list(g.subject_objects(owl.propertyDisjointWith))),
            "functional properties": a(owl.FunctionalProperty),
            "inverse functional properties": a(owl.InverseFunctionalProperty),
            "restrictions": a(owl.Restriction), "property chains": len(list(g.subject_objects(owl.propertyChainAxiom))),
            "inverses": len(list(g.subject_objects(owl.inverseOf))),
            "unions in a domain or range": sum(1 for u in unions if (None, rdfs.domain, u) in g or (None, rdfs.range, u) in g)}


def union_properties(g):
    """The properties whose declared domain or range is a union, which OWL 2 RL has no rule for."""
    from rdflib.namespace import OWL as owl, RDFS as rdfs

    unions = set(g.subjects(owl.unionOf, None))
    return sorted({p for u in unions for side in (rdfs.domain, rdfs.range) for p in g.subjects(side, u)})


def entailed(g, was, nodes):
    """For each kind of thing as stated, the further classes the closure puts it in: [{stated, entailed, nodes}]."""
    from rdflib import URIRef
    from rdflib.namespace import OWL as owl, RDF as rdf

    stated = collections.defaultdict(set)
    for s, p, o in was:
        if p == rdf.type:
            stated[s].add(conformance.short(str(o)))
    table = collections.Counter()
    for s, p, o in g:
        # A class with a name: the closure also puts a thing in every unnamed union its class belongs to.
        if p == rdf.type and s in nodes and isinstance(o, URIRef) and o != owl.Thing and (s, p, o) not in was:
            table[(tuple(sorted(stated[s])) if s in stated else ("no type stated",), conformance.short(str(o)))] += 1
    return [{"stated": list(kind), "entailed": cls, "nodes": n}
            for (kind, cls), n in sorted(table.items(), key=lambda kv: (-kv[1], kv[0]))]


def probes(base, say=None):
    """Each seeded case added to the statements given, and whether the reasoner reports it."""
    from rdflib import Graph

    rows = []
    for name, expect, seed in PROBES:
        _, totals, errors = closed(list(base) + list(Graph().parse(data=PROBE_PREFIXES + seed, format="turtle")))
        row = {"probe": name, "seed": seed, "expected": expect, "reported": bool(errors)}
        rows.append(row)
        if say:
            say("probe", **row, errors=[e[:300] for e in errors[:3]])
    return rows


def held_as_graph(store, names):
    """The layers named, as one document, so that an unnamed node keeps one name across them."""
    from rdflib import Graph

    quads = (q for name in names for q in store.quads_for_pattern(None, None, None, st.graph(name)))
    return Graph().parse(format="nt", data=bytes(ox.serialize(
        (ox.Triple(q.subject, q.predicate, q.object) for q in quads), format=ox.RdfFormat.N_TRIPLES)))


def run(files, root=".", today=None):
    """{prefix: path of its ontology file} and the repository root -> the report."""
    import owlrl
    import rdflib
    from rdflib import Graph, Literal
    from rdflib.namespace import RDF as rdf, XSD as xsd

    root, began = Path(root), time.time()
    folder = root / "build" / "publish" / "reasoner"
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "log.jsonl", "w", encoding="utf-8") as log:
        def say(event, **more):
            log.write(json.dumps({"t": round(time.time() - began, 1), "event": event, **more}, ensure_ascii=False) + "\n")
            log.flush()

        say("start", owlrl=owlrl.__version__, rdflib=rdflib.__version__, pyoxigraph=ox.__version__,
            python=sys.version.split()[0], root=str(root.resolve()))
        table = conformance.declarations()["vocabularies"]
        vocabularies, read = Graph(), {}
        for prefix in sorted(conformance.SOURCES):
            data = Path(files[prefix]).read_bytes()
            sha = hashlib.sha256(data).hexdigest()
            if sha != table[prefix]["file"]["sha256"]:
                sys.exit(f"{files[prefix]} is not the file publish/declarations.json was read from ({prefix})")
            one = Graph().parse(data=data, format=FORMATS[Path(files[prefix]).suffix])
            vocabularies += one
            read[prefix] = {"bytes": len(data), "sha256": sha, "triples": len(one)}
            say("read", name=prefix, file=str(files[prefix]), **read[prefix])

        store = st.load(root)
        names = list(st.LAYERS) + ["meta"]
        sizes = {name: sum(1 for _ in store.quads_for_pattern(None, None, None, st.graph(name))) for name in names}
        held, local = held_as_graph(store, names), held_as_graph(store, ["vocab"])
        say("read", name="the eight graphs", layers=sizes, distinct=len(held))
        literals = collections.Counter(
            conformance.short(str(o.datatype)) if o.datatype else "rdf:langString" if o.language else "none stated"
            for o in held.objects() if isinstance(o, Literal))
        report = {"run": (today or datetime.date.today()).isoformat(),
                  "reasoner": {"name": "owlrl", "version": owlrl.__version__, "rules": "OWL 2 RL",
                               "rdflib": rdflib.__version__},
                  "files": read, "layers": sizes, "literals_in_the_data": dict(literals.most_common()),
                  "axioms_in_the_six_vocabularies": census(vocabularies), "runs": {}}
        say("census", **report["axioms_in_the_six_vocabularies"], literals=report["literals_in_the_data"])

        base = list(vocabularies) + list(local)
        _, totals, errors = closed(base, say)
        report["runs"]["the vocabularies and vocab.ttl"] = totals
        say("closed", run="the vocabularies and vocab.ttl", **totals, messages=errors)

        everything = base + list(held)
        was = set(typed(everything))
        g, totals, errors = closed(everything, say)
        report["runs"]["the vocabularies and all eight graphs"] = totals
        say("closed", run="the vocabularies and all eight graphs", **totals, messages=[e[:2000] for e in errors])
        report["errors"] = [e[:2000] for e in errors]
        nodes = set(held.subjects()) | {o for o in held.objects() if not isinstance(o, Literal)}
        report["entailed"] = entailed(g, was, nodes)
        added = collections.Counter(conformance.short(str(p)) for s, p, o in g if (s, p, o) not in was and p != rdf.type)
        report["statements_added"] = dict(added.most_common(40))
        # The properties the rules cannot hold to their declaration, and whether the data has them at all.
        count = lambda graph, p: sum(1 for _ in graph.triples((None, p, None)))  # noqa: E731
        report["properties_declared_with_a_union"] = {
            conformance.short(str(p)): {"stated": count(held, p), "after": count(g, p)}
            for p in union_properties(vocabularies)}
        # A date the closure also calls a date and time, which is what prov:generatedAtTime's range makes of it.
        report["dates_typed_as_date_and_time"] = sum(
            1 for s in g.subjects(rdf.type, xsd.dateTime) if isinstance(s, Literal) and s.datatype == xsd.date)
        del g

        supposed = list(Graph().parse(data=WHAT_IF, format="turtle"))
        _, totals, errors = closed(everything + supposed, say)
        report["what_if"] = {"supposed": "impression, issue, state and variant disjoint from one another",
                             "statements": len(supposed), **totals, "messages": [e[:2000] for e in errors]}
        say("closed", run="what if", **report["what_if"])

        report["probes"] = probes(base, say)
        say("end", seconds=round(time.time() - began, 1))
    return report


def main(argv):
    files = dict(arg.split("=", 1) for arg in argv if "=" in arg)
    rest = [arg for arg in argv if "=" not in arg]
    missing = sorted(set(conformance.SOURCES) - set(files))
    if missing:
        sys.exit(f"give a file for each of: {', '.join(missing)} (SOURCES in publish/conformance.py gives each address)")
    report = run(files, rest[0] if rest else ".")
    REPORT.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    for name, r in report["runs"].items():
        print(f"{name}: {r['asserted']:,} statements, {r['after']:,} after the rules, {r['errors']} errors")
    print(f"what if {report['what_if']['supposed']}: {report['what_if']['errors']} errors")
    for p in report["probes"]:
        print(f"  {'reported' if p['reported'] else 'silent':9} (expected {p['expected']:12}) {p['probe']}")
    print(f"written to {REPORT}")
    unexpected = [p["probe"] for p in report["probes"]
                  if p["expected"] != "outside" and p["reported"] != (p["expected"] == "inconsistent")]
    for name in unexpected:
        print("NOT AS EXPECTED:", name)
    if report["errors"] or unexpected:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
