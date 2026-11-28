"""Step 1a. Collapse blank-node agents, places and roles into URIs.

Reads data.ttl (never modified) and writes:
  build/data.linked.ttl        the same graph with one URI per distinct entity
  reconciliation/entities.csv  one row per entity, with the context the
                               reconciler needs (dates, titles, places)

Transcribed forms are kept: every publication statement keeps the string as it
was recorded (bflc:simplePlace / bflc:simpleAgent), including brackets.
"""
import collections
import csv
import re
import sys
from pathlib import Path

from rdflib import BNode, Literal, RDF, RDFS, URIRef

from .common import (BF, BFLC, SKOS, WSBD, clean_label, load, new_graph,
                     norm_key, slugify, write)

NO_ENTITY = {"np", "sn", "nd"}          # "[n.p.]" etc. are statements of absence
YEAR = re.compile(r"\b(1[89]\d\d|20\d\d)\b")


def ranked(counter):
    """Most frequent first, equal counts in string order.

    Counter.most_common leaves ties in the order the values were first met, which here
    follows blank-node identifiers that change on every parse. Two spellings used equally
    often ("Viking Penguin", "Viking/Penguin") then swapped places from build to build,
    and with them the entity's name.
    """
    return [value for value, _ in sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))]


def split_place(label):
    return [p.strip() for p in label.split(";") if p.strip()]


def years_of(g, node):
    out = []
    for p in (BF.originDate, BF.date, BF.copyrightDate):
        for o in g.objects(node, p):
            out += [int(y) for y in YEAR.findall(str(o))]
    for pa in g.objects(node, BF.provisionActivity):
        for o in g.objects(pa, BF.date):
            out += [int(y) for y in YEAR.findall(str(o))]
    return out


def rewrite(g, out, node_keys, uri_of, years=None):
    """Put each entity's URI where its blank nodes were. `out` starts as a copy of `g`.

    node_keys maps a blank node to the (kind, key, label) of each entity it names; a key
    with no URI in uri_of names nothing ("[n.p.]"), and the node is dropped. A publication
    statement keeps the string as it was recorded. Returns, per entity URI, the context the
    reconciler needs: how often it is named, in which years, on which titles, from where.
    """
    years = years or years_of
    ctx = collections.defaultdict(lambda: {"n": 0, "years": [], "titles": collections.Counter(),
                                           "places": collections.Counter()})
    for node, keys in node_keys.items():
        targets = [uri_of[(k, key)] for k, key, _ in keys if (k, key) in uri_of]
        label = str(g.value(node, RDFS.label) or "")
        for s, p in list(g.subject_predicates(node)):
            out.remove((s, p, node))
            for t in targets:
                out.add((s, p, t))
            # keep the transcription on publication statements
            if (s, RDF.type, BF.ProvisionActivity) in g and label:
                prop = BFLC.simplePlace if keys[0][0] == "place" else BFLC.simpleAgent
                out.add((s, prop, Literal(label)))
            # context for reconciliation
            for t in targets:
                c = ctx[t]
                c["n"] += 1
                owner = s
                for parent in g.subjects(None, s):       # contribution / provision -> resource
                    owner = parent
                c["years"] += years(g, owner) + years_of(g, s)
                title = g.value(owner, RDFS.label) or g.value(owner, URIRef("http://purl.org/dc/elements/1.1/title"))
                if title:
                    c["titles"][str(title)] += 1
                if (s, RDF.type, BF.ProvisionActivity) in g and keys[0][0] != "place":
                    for pl in g.objects(s, BF.place):
                        c["places"][clean_label(str(g.value(pl, RDFS.label) or ""))] += 1
        for p, o in list(g.predicate_objects(node)):
            out.remove((node, p, o))
            if p not in (RDF.type, RDFS.label):           # e.g. foaf:homepage on the creator
                for t in targets:
                    out.add((t, p, o))
    return ctx


def build(data_path, out_dir):
    g = load(data_path)
    out_dir = Path(out_dir)

    # ---- 1. find every blank node to collapse, and its entity key -------------
    node_keys = {}                       # bnode -> list of (kind, key, original label)
    for node in set(g.subjects(RDF.type, BF.Agent)):
        if not isinstance(node, BNode):
            continue
        label = str(g.value(node, RDFS.label) or "")
        kind = "person" if (node, RDF.type, BF.Person) in g else "publisher"
        node_keys[node] = [(kind, norm_key(label), label)]
    for node in set(g.subjects(RDF.type, BF.Place)):
        if isinstance(node, BNode):
            label = str(g.value(node, RDFS.label) or "")
            node_keys[node] = [("place", norm_key(p), p) for p in split_place(label)]
    for node in set(g.subjects(RDF.type, BF.Role)):
        if isinstance(node, BNode):
            label = str(g.value(node, RDFS.label) or "")
            node_keys[node] = [("role", norm_key(label), label)]

    # ---- 2. one entity per (kind, key) -----------------------------------------
    labels = collections.defaultdict(collections.Counter)
    for keys in node_keys.values():
        for kind, key, label in keys:
            if key and key not in NO_ENTITY:
                labels[(kind, key)][clean_label(label)] += 1
    path = {"person": "Agent", "publisher": "Agent", "place": "Place", "role": "Role"}
    uri_of, taken = {}, set()
    for (kind, key) in sorted(labels, key=lambda k: (k[0] != "person", k)):
        pref = ranked(labels[(kind, key)])[0]
        slug = slugify(pref)
        uri = WSBD[f"{path[kind]}/{slug}"]
        if uri in taken:                 # same name as person and as imprint
            uri = WSBD[f"{path[kind]}/{slug}-{kind}"]
        n = 2
        while uri in taken:              # two distinct names that slug alike
            uri = WSBD[f"{path[kind]}/{slug}-{n}"]
            n += 1
        taken.add(uri)
        uri_of[(kind, key)] = uri

    # ---- 3. rewrite the graph -----------------------------------------------------
    out = new_graph()                    # copy, so blank-node ids match g
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns, override=False)
    for triple in g:
        out.add(triple)
    ctx = rewrite(g, out, node_keys, uri_of)

    for (kind, key), uri in uri_of.items():
        counts = labels[(kind, key)]
        pref = ranked(counts)[0]
        cls = {"person": [BF.Agent, BF.Person], "publisher": [BF.Agent],
               "place": [BF.Place], "role": [BF.Role]}[kind]
        for c in cls:
            out.add((uri, RDF.type, c))
        out.add((uri, RDFS.label, Literal(pref)))
        for alt in counts:
            if alt != pref:
                out.add((uri, SKOS.altLabel, Literal(alt)))

    write(out, out_dir / "build" / "data.linked.ttl")

    # ---- 4. entity table ----------------------------------------------------------
    rows = []
    for (kind, key), uri in sorted(uri_of.items(), key=lambda kv: str(kv[1])):
        counts, c = labels[(kind, key)], ctx[uri]
        pref = ranked(counts)[0]
        rows.append({
            "uri": str(uri), "kind": kind, "label": pref,
            "variants": "|".join(a for a in ranked(counts) if a != pref),
            "nodes": sum(counts.values()),
            "first_year": min(c["years"]) if c["years"] else "",
            "last_year": max(c["years"]) if c["years"] else "",
            "titles": "|".join(ranked(c["titles"])[:8]),
            "places": "|".join(p for p in ranked(c["places"])[:4] if p),
        })
    (out_dir / "reconciliation").mkdir(parents=True, exist_ok=True)
    with open(out_dir / "reconciliation" / "entities.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

    left = sum(1 for cls in (BF.Agent, BF.Place, BF.Role)
               for n in set(out.subjects(RDF.type, cls)) if isinstance(n, BNode))
    by_kind = collections.Counter(r["kind"] for r in rows)
    return {"blank_nodes_collapsed": len(node_keys), "entities": dict(by_kind),
            "blank_entity_nodes_left": left, "triples_in": len(g), "triples_out": len(out)}


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))
