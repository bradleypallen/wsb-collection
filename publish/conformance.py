"""The published data's use of the vocabularies it reuses, held to those vocabularies' own declarations.

  python -m publish.conformance                      print the report and write build/publish/conformance_report.json;
                                                     exits 1 if anything is found that is not listed as known
  python -m publish.conformance read bf=FILE ...     read the declarations again from the published ontology files
                                                     (all six, see SOURCES; needs rdflib, which the enrich
                                                     requirements install and the publish requirements do not)

ONTOLOGY.md says which vocabularies are reused. This asks whether they are used as they declare themselves: is
every class and property the data uses declared, and does each statement keep to the domain and range its property
declares? publish/lrmoo.py asks the same of the conversion to LRMoo; nothing asked it of the data as published
until the review of 1 December 2026 read one declaration by chance and found bf:originDate off its domain.

The declarations are in publish/declarations.json, read by `read` from the ontology files the vocabularies
publish (SOURCES gives each address; the table keeps each file's size and SHA-256, so that someone who has the
file can tell whether it is the one that was read). The files are not in the repository. A term is never added
to that table by hand or from memory: it is read again from the file.

What is checked, in every layer but the two the dataset writes about itself (`vocab` and `meta`), for each
statement whose property is in the table, or is a local property declared a kind of one (wsbv:statedBy, of
prov:wasAttributedTo):

  domain   every class the property declares, its own and those of each property it is a kind of, must be among the
           subject's types or their superclasses. A class given as a union is met by any member.
  range    the same for the object; a literal where a resource is declared, a resource where a literal is, and a
           literal of another datatype than the one declared, are each a finding. An object property or a datatype
           property that declares no range is still held to being one or the other.

A subject or object with no type in the layers checked is "untyped", which is a weaker finding than one "of
another class": RDFS would give the first its type and contradict nothing, where the second gains a type its own
description does not suggest (a copy becomes a work). A class finding is not an inconsistency unless the two
classes are declared disjoint, and `disjoint` reports whether any node falls on both sides of a declared
disjointness. A datatype finding is another matter: a value of one datatype is simply not a value of another.

Three limits. A node that has a fitting type passes, whatever else it is typed: four copies typed bf:Text as well
as bf:Item pass where a work is declared, and the report lists every node typed as two of work, instance and
item. A statement written in two layers is counted in each. And only formal declarations are read: BIBFRAME's
"Suggested use" comments and Dublin Core's domainIncludes and rangeIncludes are not, so "declares nothing" here
means nothing that binds. This is not a verdict on how well a vocabulary is used; it is the part of that question
the declarations can answer.

publish/conformance_known.json lists the findings that are known, with what each is taken to be, where its
statements come from, and the layers and classes it has been found on. Anything beyond that is a failure: a new
finding, a listed one that has gone, a known one found in a new layer or on a new class, or more of one than its
entry allows.
"""
import collections
import datetime
import hashlib
import json
import sys
from pathlib import Path

import pyoxigraph as ox

from . import store as st

HERE = Path(__file__).resolve().parent
DECLARATIONS = HERE / "declarations.json"
KNOWN = HERE / "conformance_known.json"
# The vocabularies whose declarations are read: prefix -> (namespace, the address the file was read from).
SOURCES = {
    "bf": ("http://id.loc.gov/ontologies/bibframe/", "https://id.loc.gov/ontologies/bibframe.rdf"),
    "bflc": ("http://id.loc.gov/ontologies/bflc/", "https://id.loc.gov/ontologies/bflc.rdf"),
    "arm": ("https://w3id.org/arm/ontology/1.0/",
            "https://raw.githubusercontent.com/Art-and-Rare-Materials-BF-Ext/arm/main/v1.0/ontology/arm_1_0.rdf"),
    "prov": ("http://www.w3.org/ns/prov#", "https://www.w3.org/ns/prov-o.ttl"),
    "skos": ("http://www.w3.org/2004/02/skos/core#", "https://www.w3.org/2009/08/skos-reference/skos.rdf"),
    "dcterms": ("http://purl.org/dc/terms/",
                "https://www.dublincore.org/specifications/dublin-core/dcmi-terms/dublin_core_terms.ttl"),
}
# Used by the data and not read. VoID's file could not be fetched; the others were not asked for.
NOT_READ = {"void": "http://rdfs.org/ns/void#", "foaf": "http://xmlns.com/foaf/0.1/", "dc": "http://purl.org/dc/elements/1.1/",
            "rdf": st.PREFIXES["rdf"], "rdfs": st.PREFIXES["rdfs"]}
RDF, RDFS, OWL, XSD = (st.PREFIXES[k] for k in ("rdf", "rdfs", "owl", "xsd"))
SKIP_LAYERS = {"vocab", "meta"}                               # the vocabulary and the dataset's description of itself
OBJECT_KINDS = {"ObjectProperty", "SymmetricProperty", "TransitiveProperty", "InverseFunctionalProperty",
                "ReflexiveProperty", "IrreflexiveProperty", "AsymmetricProperty"}
PROPERTY_KINDS = OBJECT_KINDS | {"Property", "DatatypeProperty", "AnnotationProperty", "FunctionalProperty"}
EVERYTHING = {OWL + "Thing", RDFS + "Resource"}               # a domain or range that anything meets
KINDS = ("of another class", "untyped", "a literal where a resource is declared",
         "a resource where a literal is declared", "of another datatype")
CORE = ("Work", "Instance", "Item")                           # BIBFRAME's three, which it does not declare disjoint


# ---- reading the declarations from the published files (rdflib, and only here) -----------------------------------
def read(files, today=None):
    """{prefix: path} -> the table: for each vocabulary, every class and property it declares and what it says of each."""
    from rdflib import BNode, Graph, URIRef
    from rdflib.namespace import OWL as owl, RDF as rdf, RDFS as rdfs

    local = lambda node: str(node).rsplit("#", 1)[-1].rsplit("/", 1)[-1]  # noqa: E731
    table = {"read": (today or datetime.date.today()).isoformat(), "vocabularies": {}}
    for prefix, path in files.items():
        namespace, source = SOURCES[prefix]
        data = Path(path).read_bytes()
        g = Graph().parse(str(path))
        unread = []

        def named(node, which):
            """What a domain or range names: one class, or the members of a union, as one group of alternatives."""
            groups = []
            for o in g.objects(node, which):
                if isinstance(o, URIRef):
                    groups.append([str(o)])
                elif isinstance(o, BNode) and (o, owl.unionOf, None) in g:
                    for union in g.objects(o, owl.unionOf):
                        groups.append(sorted(str(m) for m in g.items(union) if isinstance(m, URIRef)))
                else:
                    unread.append(f"{local(node)} {local(which)}")   # a class expression this reader does not take
            return sorted(groups)

        classes, properties, other = {}, {}, {}
        for s in sorted(set(g.subjects(rdf.type, None))):
            if not isinstance(s, URIRef) or not str(s).startswith(namespace):
                continue
            kinds, name = {local(k) for k in g.objects(s, rdf.type)}, str(s)[len(namespace):]
            if "Class" in kinds:
                classes[name] = {"subClassOf": sorted(str(o) for o in g.objects(s, rdfs.subClassOf) if isinstance(o, URIRef))}
            elif kinds & PROPERTY_KINDS:
                properties[name] = {
                    "kind": sorted(kinds), "domain": named(s, rdfs.domain), "range": named(s, rdfs.range),
                    "subPropertyOf": sorted(str(o) for o in g.objects(s, rdfs.subPropertyOf) if isinstance(o, URIRef))}
            elif kinds - {"Ontology"}:
                other[name] = sorted(kinds)                    # a datatype, an encoding scheme, an individual
        pairs = lambda p: sorted({tuple(sorted((str(a), str(b)))) for a, b in g.subject_objects(p)  # noqa: E731
                                  if isinstance(a, URIRef) and isinstance(b, URIRef)})
        version = [" ".join(str(o).split()) for p in (owl.versionInfo, URIRef("http://purl.org/dc/terms/modified"))
                   for s in g.subjects(rdf.type, owl.Ontology) for o in g.objects(s, p)]
        table["vocabularies"][prefix] = {
            "namespace": namespace, "source": source, "version": sorted(version)[-1:] or None,
            "file": {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest(), "triples": len(g)},
            "disjoint": [list(p) for p in pairs(owl.disjointWith)],
            "disjoint_properties": [list(p) for p in pairs(owl.propertyDisjointWith)],
            "class_expressions_not_read": sorted(unread),
            "classes": classes, "properties": properties, "other": other}
    return table


def declarations(path=DECLARATIONS):
    return json.loads(Path(path).read_text(encoding="utf-8"))


# ---- the check ---------------------------------------------------------------------------------------------------
def short(iri):
    for prefix, ns in st.PREFIXES.items():
        if iri.startswith(ns) and prefix not in ("wsb", "wsbe"):
            return f"{prefix}:{iri[len(ns):]}"
    return iri


def literal_type(iri):
    return iri == RDFS + "Literal" or iri.startswith(XSD) or iri in (RDF + "langString", RDF + "PlainLiteral")


def layer(q):
    return q.graph_name.value.rsplit("/", 1)[-1]


class Check:
    def __init__(self, store, table=None):
        self.store, self.table = store, table or declarations()
        self.vocabularies = self.table["vocabularies"]
        self.parents = collections.defaultdict(set)            # class -> the classes it is declared a subclass of
        for v in self.vocabularies.values():
            for name, c in v["classes"].items():
                self.parents[v["namespace"] + name] |= set(c["subClassOf"])
        self.local_parents = collections.defaultdict(set)      # a local property -> the properties it is a kind of
        vocab = st.graph("vocab")
        for q in store.quads_for_pattern(None, ox.NamedNode(RDFS + "subClassOf"), None, vocab):
            if isinstance(q.object, ox.NamedNode):             # a local class under a reused one (wsbv:LaidInNote)
                self.parents[q.subject.value].add(q.object.value)
        for q in store.quads_for_pattern(None, ox.NamedNode(RDFS + "subPropertyOf"), None, vocab):
            if isinstance(q.object, ox.NamedNode):             # a local property under a reused one (wsbv:statedBy)
                self.local_parents[q.subject.value].add(q.object.value)
        self.types = collections.defaultdict(set)              # every type of every node, whichever checked layer gives it
        for q in store.quads_for_pattern(None, st.RDF_TYPE, None, None):
            if layer(q) not in SKIP_LAYERS:
                self.types[q.subject].add(q.object.value)
        self._above, self._lineage = {}, {}

    def vocabulary(self, iri):
        for prefix, v in self.vocabularies.items():
            if iri.startswith(v["namespace"]):
                return prefix, v, iri[len(v["namespace"]):]
        return None, None, None

    def above(self, cls):
        """A class and every class it is a subclass of, by the declarations and the local vocabulary."""
        if cls not in self._above:
            seen, todo = set(), [cls]
            while todo:
                c = todo.pop()
                if c not in seen:
                    seen.add(c)
                    todo += list(self.parents.get(c, ()))
            self._above[cls] = seen
        return self._above[cls]

    def lineage(self, prop):
        """The declared properties a property is, or is a kind of: [(entry in the table)]. Empty if it is none."""
        if prop not in self._lineage:
            found, seen, todo = [], set(), [prop]
            while todo:
                iri = todo.pop()
                if iri in seen:
                    continue
                seen.add(iri)
                todo += list(self.local_parents.get(iri, ()))
                _, v, name = self.vocabulary(iri)
                if v and name in v["properties"]:
                    found.append(v["properties"][name])
                    todo += v["properties"][name]["subPropertyOf"]
            self._lineage[prop] = found
        return self._lineage[prop]

    def declared(self, prop, which):
        """The groups a property's domain or range names, its own and inherited; a group anything meets is left out."""
        groups = []
        for entry in self.lineage(prop):
            groups += [g for g in entry[which] if g not in groups and not set(g) & EVERYTHING]
        return groups

    def fit(self, node, groups):
        """None if the node meets every group; else "untyped" or "of another class"."""
        mine = self.types.get(node)
        if not mine:
            return "untyped"
        held = set().union(*(self.above(t) for t in mine))
        return None if all(held & set(g) for g in groups) else "of another class"

    def signature(self, node):
        if isinstance(node, ox.Literal):
            return short(node.datatype.value)
        return ", ".join(sorted(short(c) for c in self.types.get(node, ()))) or "no type"

    def departures(self, q, domain, range_, wants_literal, wants_resource, datatypes):
        """[(side, kind, the node at fault)] for one statement."""
        out = []
        if domain:
            kind = self.fit(q.subject, domain)
            if kind:
                out.append(("domain", kind, q.subject))
        if isinstance(q.object, ox.Literal):
            if wants_resource:
                out.append(("range", "a literal where a resource is declared", q.object))
            elif datatypes and q.object.datatype.value not in datatypes:
                out.append(("range", "of another datatype", q.object))
        elif wants_literal:
            out.append(("range", "a resource where a literal is declared", q.object))
        elif range_:
            kind = self.fit(q.object, range_)
            if kind:
                out.append(("range", kind, q.object))
        return out

    def run(self):
        used = {"class": collections.Counter(), "property": collections.Counter()}
        statements, layers = collections.defaultdict(list), collections.Counter()
        for q in self.store:
            if layer(q) in SKIP_LAYERS:
                continue
            layers[layer(q)] += 1
            if q.predicate == st.RDF_TYPE:
                used["class"][q.object.value] += 1
            else:
                used["property"][q.predicate.value] += 1
                if self.lineage(q.predicate.value):
                    statements[q.predicate.value].append(q)
        not_declared, not_read = [], collections.Counter()
        for kind, where in (("class", "classes"), ("property", "properties")):
            for iri, n in used[kind].items():
                prefix, v, name = self.vocabulary(iri)
                if prefix and name not in v[where]:
                    not_declared.append({"term": short(iri), "as": kind, "uses": n})
                for other, ns in NOT_READ.items():
                    if iri.startswith(ns):
                        not_read[other] += n
        findings, properties = [], {}
        for p in sorted(statements, key=lambda p: (-len(statements[p]), p)):
            kinds = {k for entry in self.lineage(p) for k in entry["kind"]}
            domain, range_ = self.declared(p, "domain"), self.declared(p, "range")
            members = {r for g in range_ for r in g}
            literal_range = {r for r in members if literal_type(r)}
            is_object, is_datatype = bool(kinds & OBJECT_KINDS), "DatatypeProperty" in kinds
            wants_literal = (is_datatype and not is_object) or bool(members and literal_range == members)
            wants_resource = (is_object and not is_datatype) or bool(members and not literal_range)
            datatypes = literal_range if literal_range and RDFS + "Literal" not in literal_range else set()
            checked = ("domain and range" if domain or range_ else
                       "resource or literal only" if is_object or is_datatype else "nothing")
            tally = collections.defaultdict(lambda: {"count": 0, "layers": collections.Counter(), "of": collections.Counter()})
            departing = 0
            for q in statements[p] if checked != "nothing" else ():
                found = self.departures(q, domain, range_, wants_literal, wants_resource, datatypes)
                departing += bool(found)
                for side, kind, node in found:
                    t = tally[(side, kind)]
                    t["count"] += 1
                    t["layers"][layer(q)] += 1
                    t["of"][self.signature(node)] += 1
                    t.setdefault("example", {"layer": layer(q), "subject": getattr(q.subject, "value", str(q.subject))[:120],
                                             "object": getattr(q.object, "value", str(q.object))[:120]})
            properties[short(p)] = {"uses": len(statements[p]), "departing": departing, "checked": checked}
            for (side, kind), t in sorted(tally.items()):
                findings.append({"property": short(p), "side": side, "kind": kind, "uses": len(statements[p]),
                                 "count": t["count"], "layers": dict(t["layers"].most_common()),
                                 "of": dict(t["of"].most_common()), "example": t["example"],
                                 "declared": [[short(c) for c in g] for g in (domain if side == "domain" else range_)]})
        return {"read": self.table["read"],
                "layers_checked": dict(sorted(layers.items())), "layers_skipped": sorted(SKIP_LAYERS),
                "vocabularies": {k: {"source": v["source"], "version": v["version"], "file": v["file"],
                                     "classes_used": sum(1 for c in used["class"] if c.startswith(v["namespace"])),
                                     "properties_used": sum(1 for p in used["property"] if p.startswith(v["namespace"]))}
                                 for k, v in self.vocabularies.items()},
                "not_declared": sorted(not_declared, key=lambda d: d["term"]),
                "not_read": dict(not_read.most_common()),
                "properties": properties, "findings": findings,
                "of_two_of_work_instance_item": self.of_two(), "disjoint": self.disjoint()}

    def of_two(self):
        """Every node typed as two of BIBFRAME's work, instance and item. Nothing declares them disjoint."""
        bf = self.vocabularies["bf"]["namespace"]
        out = []
        for node, mine in self.types.items():
            held = set().union(*(self.above(t) for t in mine))
            both = [c for c in CORE if bf + c in held]
            if len(both) > 1:
                out.append({"node": getattr(node, "value", str(node)), "types": sorted(short(t) for t in mine)})
        return sorted(out, key=lambda d: d["node"])

    def disjoint(self):
        """Every declared disjointness, and how many nodes are typed, or would be inferred, on both sides of it."""
        inferred = collections.defaultdict(set)                # class -> nodes typed so, or made so by a domain or a range
        for node, mine in self.types.items():
            for t in mine:
                for c in self.above(t):
                    inferred[c].add(node)
        for q in self.store:
            if layer(q) in SKIP_LAYERS or q.predicate == st.RDF_TYPE or not self.lineage(q.predicate.value):
                continue
            for node, which in ((q.subject, "domain"), (q.object, "range")):
                if isinstance(node, ox.Literal):
                    continue
                for group in self.declared(q.predicate.value, which):
                    if len(group) == 1:                        # a union says nothing about which member
                        for c in self.above(group[0]):
                            inferred[c].add(node)
        return [{"vocabulary": prefix, "classes": [short(a), short(b)], "on_both_sides": len(inferred[a] & inferred[b])}
                for prefix, v in self.vocabularies.items() for a, b in v["disjoint"]]


def key(finding):
    return (finding["property"], finding["side"], finding["kind"])


def known(path=KNOWN):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def problems(report, listed):
    """Everything the report holds that the list of known findings does not allow, as sentences. Empty means none."""
    out = [f"{d['term']} is used as a {d['as']} and its vocabulary does not declare it" for d in report["not_declared"]]
    out += [f"a node is on both sides of the disjointness of {' and '.join(d['classes'])}"
            for d in report["disjoint"] if d["on_both_sides"]]
    entries = {key(f): f for f in listed["findings"]}
    found = {key(f): f for f in report["findings"]}
    out += [f"{' / '.join(k)} is found and not listed" for k in sorted(set(found) - set(entries))]
    out += [f"{' / '.join(k)} is listed and not found" for k in sorted(set(entries) - set(found))]
    for k in sorted(set(found) & set(entries)):
        f, e = found[k], entries[k]
        for what, name in (("layers", "layer"), ("of", "class or datatype")):
            for extra in sorted(set(f[what]) - set(e[what])):
                out.append(f"{' / '.join(k)} is found on a {name} its entry does not list: {extra}")
            for gone in sorted(set(e[what]) - set(f[what])):
                out.append(f"{' / '.join(k)} is no longer found on a {name} its entry lists: {gone}")
        if "at_most" in e and f["count"] > e["at_most"]:
            out.append(f"{' / '.join(k)} is found {f['count']} times, and its entry allows {e['at_most']}")
    two = {d["node"] for d in report["of_two_of_work_instance_item"]}
    listed_two = set(listed["of_two_of_work_instance_item"])
    out += [f"{n} is typed as two of work, instance and item and is not listed" for n in sorted(two - listed_two)]
    out += [f"{n} is listed as typed two ways and is not" for n in sorted(listed_two - two)]
    return out


def main(argv):
    if argv and argv[0] == "read":
        files = dict(arg.split("=", 1) for arg in argv[1:])
        missing = sorted(set(SOURCES) - set(files))
        if missing:
            sys.exit(f"give a file for each of: {', '.join(missing)} (SOURCES in this module says where each is published)")
        DECLARATIONS.write_text(json.dumps(read(files), indent=1, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {DECLARATIONS}")
        return
    root = Path(argv[0]) if argv else Path(".")
    report, listed = Check(st.load(root)).run(), known()
    report["problems"] = problems(report, listed)
    out = root / "build" / "publish" / "conformance_report.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    reading = {key(f): f["reading"] for f in listed["findings"]}
    how = collections.Counter(p["checked"] for p in report["properties"].values())
    print(f"declarations read {report['read']}; {sum(how.values())} properties used: {how['domain and range']} declare a "
          f"domain or a range, {how['resource or literal only']} only a kind, {how['nothing']} nothing")
    for f in report["findings"]:
        where = ", ".join(f"{name} {n}" for name, n in f["layers"].items())
        print(f"  {f['property']:24} {f['side']:6} {f['count']:5} of {f['uses']:5}  {f['kind']} ({where})"
              f"  [{reading.get(key(f), 'NOT LISTED')}]")
    clashes = [d for d in report["disjoint"] if d["on_both_sides"]]
    print(f"declared disjointness: {len(report['disjoint'])}, with a node on both sides: {len(clashes)}; "
          f"typed as two of work, instance and item: {len(report['of_two_of_work_instance_item'])}")
    for problem in report["problems"]:
        print("NOT AS LISTED:", problem)
    print(f"written to {out}")
    if report["problems"]:
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv[1:])
