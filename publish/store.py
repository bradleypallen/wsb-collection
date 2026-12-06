"""The published dataset as an Oxigraph store: one named graph per layer.

  <https://wsburroughs.link/graph/data>      build/data.linked.ttl (data.ttl with entity URIs)
  <https://wsburroughs.link/graph/links>     links.ttl
  <https://wsburroughs.link/graph/evidence>  evidence.ttl
  <https://wsburroughs.link/graph/series>    series.ttl (limitation series, and the copies that belong to them)
  <https://wsburroughs.link/graph/impressions>  impressions.ttl (impressions, issues, states and variants,
                                             and the copies whose notes say which they are)
  <https://wsburroughs.link/graph/vocab>     vocab.ttl
  <https://wsburroughs.link/graph/abr50>     build/abr50.linked.ttl (Anything But Routine 5.0, which is
                                             bibliography/abr50.ttl with entity URIs)
  <https://wsburroughs.link/graph/meta>      generated here: endpoint, dumps and graph sizes

Keeping the layers apart lets a consumer query the hand-made description alone, or
drop a machine layer, with a GRAPH clause. Nothing here writes to the repository's
own files; the store is rebuilt from them in a fraction of a second.
"""
import json
from pathlib import Path

import pyoxigraph as ox

from enrich.common import PREFIXES as ENRICH_PREFIXES

BASE = "https://wsburroughs.link"
DATASET = ox.NamedNode(BASE + "/")
GRAPHS = BASE + "/graph/"
LAYERS = {                                   # layer name -> file, relative to the root
    "data": "build/data.linked.ttl",
    "links": "links.ttl",
    "evidence": "evidence.ttl",
    "series": "series.ttl",
    "impressions": "impressions.ttl",
    "vocab": "vocab.ttl",
    "abr50": "build/abr50.linked.ttl",
}
LAYER_TITLES = {
    "data": "Bibliographic description, with one URI per agent, place and role",
    "links": "Links from agents, places and roles to Wikidata and authority files",
    "evidence": "Copy-level facts read from item notes, each quoting its source",
    "series": "Limitation series read from the notes of Anything But Routine 5.0, and the copies that belong to them",
    "impressions": "Impressions (printings), issues, states and variants read from the notes of Anything But "
                   "Routine 5.0, and the copies whose own notes say which they are",
    "vocab": "Local vocabulary used by the machine-generated layers",
    "abr50": "Every entry of Schottlaender's Anything But Routine 5.0, rendered from its text by rule, "
             "with one URI per publisher, place and author",
}
# A layer that is a rendering of a published source says so, and points at its own description.
LAYER_SOURCES = {"abr50": BASE + "/abr50"}
# A layer under a licence other than the dataset's (CC BY-NC-SA 4.0, stated in data.ttl) says which. The
# vocabulary is under the MIT licence, at the owner's decision of 2 December 2026; vocab.ttl says so too.
LAYER_LICENSES = {"vocab": "https://opensource.org/licenses/MIT"}
BIBLIOGRAPHY = "abr50"                       # the layer holding the bibliography items are matched to
# From an item to the collection's own record of its edition: the 4.0 record that the 5.0
# edition replaced. In the other direction a query uses bf:itemOf/dcterms:replaces?, which
# reaches the 5.0 edition and the record(s) it replaced.
RECORD = "bf:itemOf/^dcterms:isReplacedBy"
BIBLIOGRAPHY_ID_SOURCE = "Schottlaender v5.0"

PREFIXES = {k: str(v) for k, v in ENRICH_PREFIXES.items()}
PREFIXES.update({
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "xsd": "http://www.w3.org/2001/XMLSchema#",
    "owl": "http://www.w3.org/2002/07/owl#",
    "void": "http://rdfs.org/ns/void#",
    "foaf": "http://xmlns.com/foaf/0.1/",
    "sd": "http://www.w3.org/ns/sparql-service-description#",
    "wsbg": GRAPHS,
})
# Fine in queries, but in Turtle they turn paths into escaped local names (wsb:dumps\/all.nq).
UNTIDY_PREFIXES = {"wsb", "wsbe"}
TIDY_PREFIXES = {k: v for k, v in PREFIXES.items() if k not in UNTIDY_PREFIXES}
SPARQL_PREFIXES = "".join(f"PREFIX {k}: <{v}>\n" for k, v in PREFIXES.items())

RDF_TYPE = ox.NamedNode(PREFIXES["rdf"] + "type")
VOID = PREFIXES["void"]
DCT = PREFIXES["dcterms"]
XSD_INTEGER = ox.NamedNode(PREFIXES["xsd"] + "integer")


def graph(name):
    return ox.NamedNode(GRAPHS + name)


def load(root):
    """Build the in-memory store from the layer files under root."""
    root = Path(root)
    store = ox.Store()
    for name, rel in LAYERS.items():
        path = root / rel
        if not path.exists():
            hint = "run `python -m enrich all` first" if rel.startswith("build/") else "it is part of the repository"
            raise FileNotFoundError(f"{path} is missing; {hint}")
        store.load(path=str(path), format=ox.RdfFormat.TURTLE, to_graph=graph(name))
    store.extend(meta_quads(store))
    return store


def sizes(store):
    return {name: sum(1 for _ in store.quads_for_pattern(None, None, None, graph(name)))
            for name in LAYERS}


def meta_quads(store):
    """What a client needs to find the rest: the endpoint, the dumps, the layers."""
    g = graph("meta")
    quads = [
        ox.Quad(DATASET, ox.NamedNode(VOID + "sparqlEndpoint"), ox.NamedNode(BASE + "/sparql"), g),
        ox.Quad(DATASET, ox.NamedNode(VOID + "dataDump"), ox.NamedNode(BASE + "/dumps/all.nq"), g),
    ]
    for name, count in sizes(store).items():
        layer = graph(name)
        quads += [
            ox.Quad(DATASET, ox.NamedNode(VOID + "subset"), layer, g),
            ox.Quad(layer, RDF_TYPE, ox.NamedNode(VOID + "Dataset"), g),
            ox.Quad(layer, ox.NamedNode(DCT + "title"), ox.Literal(LAYER_TITLES[name]), g),
            ox.Quad(layer, ox.NamedNode(VOID + "triples"), ox.Literal(str(count), datatype=XSD_INTEGER), g),
            ox.Quad(layer, ox.NamedNode(VOID + "dataDump"), ox.NamedNode(f"{BASE}/dumps/{name}.ttl"), g),
        ]
        if name in LAYER_SOURCES:
            quads.append(ox.Quad(layer, ox.NamedNode(DCT + "source"), ox.NamedNode(LAYER_SOURCES[name]), g))
        if name in LAYER_LICENSES:
            quads.append(ox.Quad(layer, ox.NamedNode(DCT + "license"), ox.NamedNode(LAYER_LICENSES[name]), g))
    return quads + statistics(store, g)


# What is counted for the dataset description. A class is counted over the whole dataset;
# works and editions are counted in the bibliography and in the catalogue apart by the pages
# that need that, so here they are simply all of them.
COUNTED_CLASSES = ["bf:Item", "bf:Instance", "bf:Work", "bf:Agent", "bf:Place", "wsbv:LimitationSeries",
                   "wsbv:Impression", "wsbv:Issue", "wsbv:State", "wsbv:Variant"]
# Where the links go: a name for the address, the target's own home, and the start of its identifiers.
LINK_TARGETS = [
    ("wikidata", "https://www.wikidata.org/", "http://www.wikidata.org/entity/"),
    ("viaf", "https://viaf.org/", "http://viaf.org/viaf/"),
    ("lcnaf", "https://id.loc.gov/authorities/names", "http://id.loc.gov/authorities/names/"),
    ("isni", "https://isni.org/", "https://isni.org/isni/"),
    ("relators", "https://id.loc.gov/vocabulary/relators", "http://id.loc.gov/vocabulary/relators/"),
]


def statistics(store, g):
    """VoID statistics: how large the dataset is, how many of each kind of thing it holds, and
    one linkset per target and predicate. They are counted when the store is loaded, so they
    cannot fall out of step with the data the way a hand-written number would."""
    def number(n):
        return ox.Literal(str(n), datatype=XSD_INTEGER)

    def count(query):
        return int(select(store, query)[0]["n"])

    quads = [ox.Quad(DATASET, ox.NamedNode(VOID + "triples"),
                     number(sum(n for name, n in sizes(store).items())), g)]
    for cls in COUNTED_CLASSES:
        n = count(f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ ?s a {cls} . FILTER(isIRI(?s)) }}")
        prefix, local = cls.split(":")
        part = ox.NamedNode(f"{BASE}/void/class/{local}")
        quads += [
            ox.Quad(DATASET, ox.NamedNode(VOID + "classPartition"), part, g),
            ox.Quad(part, ox.NamedNode(VOID + "class"), ox.NamedNode(PREFIXES[prefix] + local), g),
            ox.Quad(part, ox.NamedNode(VOID + "entities"), number(n), g),
        ]
    for name, home, space in LINK_TARGETS:
        for predicate in ("exactMatch", "closeMatch"):
            n = count(f"""SELECT (COUNT(*) AS ?n) WHERE {{ GRAPH wsbg:links {{ ?s skos:{predicate} ?o .
                          FILTER(STRSTARTS(STR(?o), "{space}")) }} }}""")
            if not n:
                continue
            linkset = ox.NamedNode(f"{BASE}/void/linkset/{name}-{predicate}")
            quads += [
                ox.Quad(DATASET, ox.NamedNode(VOID + "subset"), linkset, g),
                ox.Quad(linkset, RDF_TYPE, ox.NamedNode(VOID + "Linkset"), g),
                ox.Quad(linkset, ox.NamedNode(VOID + "subjectsTarget"), DATASET, g),
                ox.Quad(linkset, ox.NamedNode(VOID + "objectsTarget"), ox.NamedNode(home), g),
                ox.Quad(linkset, ox.NamedNode(VOID + "linkPredicate"), ox.NamedNode(PREFIXES["skos"] + predicate), g),
                ox.Quad(linkset, ox.NamedNode(VOID + "triples"), number(n), g),
                ox.Quad(ox.NamedNode(home), ox.NamedNode(VOID + "uriSpace"), ox.Literal(space), g),
            ]
    return quads


# ------------------------------------------------------------------- describing a resource
def evidence_prefix(node):
    """Evidence nodes are minted under the item they describe, so they belong in its document."""
    marker = BASE + "/data/Item/"
    if node.value.startswith(marker):
        return f"{BASE}/data/Evidence/{node.value[len(marker):]}/"
    return None


MATCHES = BASE + "/data/Match/"
# What names a thing another resource points at. A dataset here is named by dcterms:title and has
# no label, so without it /abr50 was shown as a bare address wherever a record referred to it.
NAME_PREDICATES = [ox.NamedNode(PREFIXES["rdfs"] + "label"), ox.NamedNode(PREFIXES["dc"] + "title"),
                   ox.NamedNode(PREFIXES["dcterms"] + "title")]


def describe(store, node, labels=False):
    """The document served at a resource's URI, as quads.

    Outgoing statements, followed through blank nodes (SPARQL DESCRIBE stops at the
    first blank node, which here would drop every note, title and publication
    statement). For an item, also the evidence nodes minted under it. Incoming
    statements from named resources, so a reader can navigate back. With labels, the
    names of the resources mentioned, so the document can be displayed on its own.
    """
    own = evidence_prefix(node)
    seen, out, stack = set(), [], [node]

    def follow(term):
        if isinstance(term, ox.BlankNode) or (own and isinstance(term, ox.NamedNode)
                                              and term.value.startswith(own)):
            stack.append(term)

    for q in store.quads_for_pattern(None, None, node, None):
        if isinstance(q.subject, ox.NamedNode):
            out.append(q)
            follow(q.subject)
            if q.subject.value.startswith(MATCHES):      # how each outbound link was made
                stack.append(q.subject)
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        for q in store.quads_for_pattern(n, None, None, None):
            out.append(q)
            follow(q.object)
    if labels:
        mentioned = {t for q in out for t in (q.subject, q.object) if isinstance(t, ox.NamedNode)}
        for m in sorted(mentioned - seen, key=lambda t: t.value):
            for p in NAME_PREDICATES:
                out += list(store.quads_for_pattern(m, p, None, None))
    return list(dict.fromkeys(out))


def void_description(store):
    """The dataset description served at /.well-known/void: what data.ttl says about the
    dataset, and everything in the meta graph. The layers, class partitions and linksets are
    resources of their own, so describing the dataset alone would name them and say nothing
    about them. A layer that renders a published source brings that source's description too."""
    quads = describe(store, DATASET)
    quads += list(store.quads_for_pattern(None, None, None, graph("meta")))
    for source in LAYER_SOURCES.values():
        quads += describe(store, ox.NamedNode(source))
    return list(dict.fromkeys(quads))


def members(store, class_iri_prefix):
    """Resources whose URI starts with the prefix, with type and name, for a class listing."""
    quads = []
    names = NAME_PREDICATES
    for q in store.quads_for_pattern(None, RDF_TYPE, None, None):
        s = q.subject
        if isinstance(s, ox.NamedNode) and s.value.startswith(class_iri_prefix) \
                and "/" not in s.value[len(class_iri_prefix):]:
            quads.append(q)
            for p in names:
                quads += list(store.quads_for_pattern(s, p, None, None))
    return list(dict.fromkeys(quads))


def serialize(quads, fmt):
    """Quads to bytes. Formats without graphs get each triple once."""
    if fmt in (ox.RdfFormat.TRIG, ox.RdfFormat.N_QUADS):
        quads = sorted(quads, key=lambda q: str(q.graph_name))        # one block per layer
        prefixes = used_prefixes(q.triple for q in quads)
        if any(str(q.graph_name).startswith("<" + GRAPHS) for q in quads):
            prefixes["wsbg"] = GRAPHS
        return ox.serialize(quads, format=fmt, prefixes=prefixes)
    triples = list(dict.fromkeys(q.triple for q in quads))
    if fmt in (ox.RdfFormat.TURTLE, ox.RdfFormat.RDF_XML):
        return ox.serialize(triples, format=fmt, prefixes=used_prefixes(triples))
    return ox.serialize(triples, format=fmt)


def used_prefixes(triples):
    """Only the prefixes a document needs, so a ten-triple answer does not carry thirty."""
    triples = list(triples)
    iris = {t.value for triple in triples for t in (triple.subject, triple.predicate, triple.object)
            if isinstance(t, ox.NamedNode)}
    iris |= {triple.object.datatype.value for triple in triples if isinstance(triple.object, ox.Literal)}
    return {k: v for k, v in PREFIXES.items()
            if k not in UNTIDY_PREFIXES and any(i.startswith(v) for i in iris)}


# ------------------------------------------------------------------- build outputs
def select(store, query):
    result = store.query(SPARQL_PREFIXES + query, use_default_graph_as_union=True)
    names = [v.value for v in result.variables]
    return [{n: (row[n].value if row[n] is not None else None) for n in names} for row in result]


def search_index(store, root):
    """One record per item, for a search and browse interface to load whole.

    At this size (a few hundred items) the client can filter in memory; Oxigraph has
    no full-text index and none is needed.
    """
    thumbs = Path(root) / "static" / "thumbnail"
    items = {}
    for r in select(store, """
        SELECT ?item ?title ?date ?note ?instance WHERE {
          GRAPH wsbg:data {
            ?item a bf:Item ; dc:title ?title .
            OPTIONAL { ?item bf:originDate ?date }
            OPTIONAL { ?item bf:note ?n . ?n arm:hasType armnote:descriptiveNote ; rdf:value ?note }
            OPTIONAL { ?item bf:itemOf ?instance }
          } }"""):
        slug = r["item"].rsplit("/", 1)[-1]
        rec = items.setdefault(r["item"], {
            "id": r["item"], "path": "/data/Item/" + slug, "title": r["title"], "date": r["date"],
            "note": r["note"], "instance": r["instance"], "classification": [],
            "thumbnail": f"/static/thumbnail/{slug}.jpg" if (thumbs / f"{slug}.jpg").exists() else None,
            "year": int(r["date"][:4]) if r["date"] and r["date"][:4].isdigit() else None,
            "publishers": [], "places": [], "contributors": [], "signed_by": [], "owners": [],
            "features": [], "copy_types": [], "abr50": [], "series": [], "impression": [], "state": [],
        })

    def collect(field, query):
        for r in select(store, query):
            rec = items.get(r["item"])
            if rec is not None and r["value"] and r["value"] not in rec[field]:
                rec[field].append(r["value"])

    def collect_described(field, pattern):
        """A field read from the description of the item's edition. An item names a 5.0
        edition; the collection's own description of that edition is the 4.0 record it
        replaced, which records more (editors, illustrators) and is what the collector
        checked the copy against. Only where there is no such record is the edition's own
        entry in the bibliography used."""
        found = {}
        for step in (RECORD, "bf:itemOf"):
            for r in select(store, f"SELECT ?item ?value WHERE {{ ?item {step} ?r . {pattern} }}"):
                if r["value"]:
                    found.setdefault(r["item"], {}).setdefault(step, []).append(r["value"])
        for item, by_step in found.items():
            if item in items:
                items[item][field] = list(dict.fromkeys(by_step.get(RECORD) or by_step["bf:itemOf"]))

    collect_described("classification", "?r bf:classification/rdfs:label ?value")
    collect_described("publishers", "?r bf:provisionActivity/bf:agent/rdfs:label ?value")
    collect_described("places", "?r bf:provisionActivity/bf:place/rdfs:label ?value")
    collect_described("contributors", """{ ?r bf:contribution ?c } UNION { ?r bf:instanceOf/bf:contribution ?c }
        ?c bf:agent/rdfs:label ?value""")
    collect("signed_by", """SELECT ?item ?value WHERE {
        ?item arm:markedBy ?m . ?m a arm:Autograph ; bf:contribution ?c .
        ?c bf:role wsbr:signer ; bf:agent/rdfs:label ?value
        FILTER NOT EXISTS { ?m wsbv:markKind ?kind } }""")            # an owner's signature is not a signing
    collect("owners", """SELECT ?item ?value WHERE {
        ?item arm:hasItemHistory/bf:hasPart/bf:contribution ?c .
        ?c bf:role wsbr:former-owner ; bf:agent/rdfs:label ?value }""")
    # An evidence node is named after the facet it records: .../Evidence/{item}/{facet}-{n}
    collect("features", """SELECT DISTINCT ?item ?value WHERE {
        GRAPH wsbg:evidence { ?e prov:wasDerivedFrom ?item ; wsbv:sourceQuote ?q }
        ?item a bf:Item . BIND(REPLACE(STR(?e), "^.*/([a-z_]+)-[0-9]+$", "$1") AS ?value) }""")
    collect("copy_types", """SELECT ?item ?value WHERE {
        GRAPH wsbg:evidence { ?e a rdf:Statement ; rdf:subject ?item ; wsbv:sourceQuote ?q ; rdfs:label ?value } }""")
    # The limitation series a copy belongs to, where its own note picks out exactly one.
    for r in select(store, """SELECT ?item ?series ?label WHERE {
            GRAPH wsbg:series { ?item wsbv:inSeries ?series . ?series rdfs:label ?label } }"""):
        if r["item"] in items:
            items[r["item"]]["series"].append({"path": r["series"][len(BASE):], "label": r["label"]})
    # The printing a copy is of and the state it shows, where its own note says so and the
    # bibliography's notes name exactly one that answers.
    for r in select(store, """SELECT ?item ?p ?of ?label WHERE {
            GRAPH wsbg:impressions { ?item ?p ?of . ?of rdfs:label ?label
                                     FILTER(?p IN (wsbv:inImpression, wsbv:inState)) } }"""):
        if r["item"] in items:
            field = "impression" if r["p"].endswith("inImpression") else "state"
            items[r["item"]][field].append({"path": r["of"][len(BASE):], "label": r["label"]})
    for item, entries in bibliography_entries(store).items():
        if item in items:
            items[item]["abr50"] = entries
    for rec in items.values():
        for field in ("classification", "publishers", "places", "contributors", "signed_by", "owners",
                      "features", "copy_types"):
            rec[field].sort()
    return sorted(items.values(), key=lambda r: (r["date"] or "", r["id"]))


def bibliography_entries(store):
    """For each item, the edition of the current bibliography it is a copy of, with its
    number and title there. data.ttl names that edition directly (bf:itemOf)."""
    out = {}
    rows = select(store, f"""
        SELECT ?item ?edition ?number ?title WHERE {{
          GRAPH wsbg:data {{ ?item a bf:Item ; bf:itemOf ?edition }}
          GRAPH wsbg:{BIBLIOGRAPHY} {{
            ?edition a bf:Instance ; rdfs:label ?title ;
                     bf:identifiedBy [ bf:source "{BIBLIOGRAPHY_ID_SOURCE}" ; rdf:value ?number ] }}
        }} ORDER BY ?item ?edition""")
    for r in rows:
        entry = {"path": r["edition"][len(BASE):], "number": r["number"], "title": r["title"]}
        if entry not in out.setdefault(r["item"], []):
            out[r["item"]].append(entry)
    return out


def bibliography_report(store):
    """What the bibliography layer holds and how far the collection is matched to it. Written
    into build_report.json so a build that loses matches can be told from one that did not."""
    def count(query):
        return int(select(store, query)[0]["n"])
    g = f"GRAPH wsbg:{BIBLIOGRAPHY}"
    held = {r["e"] for r in select(
        store, "SELECT DISTINCT ?e WHERE { GRAPH wsbg:data { ?item a bf:Item ; bf:itemOf ?e } }")}
    matched = {r["e"] for r in select(store, f"""SELECT DISTINCT ?e WHERE {{
        GRAPH wsbg:data {{ ?item a bf:Item ; bf:itemOf ?e }} {g} {{ ?e a bf:Instance }} }}""")}
    described = {r["e"] for r in select(store, """SELECT DISTINCT ?e WHERE {
        GRAPH wsbg:data { ?item a bf:Item ; bf:itemOf ?e . ?record dcterms:isReplacedBy ?e } }""")}
    # data.ttl says which edition replaced each of its 4.0 records, and the bibliography says
    # which 4.0 edition each of its own replaces. They are the same statement made in two
    # files, so a link in one that the other does not make is a mistake in one of them.
    unconfirmed = select(store, f"""SELECT ?old WHERE {{
        GRAPH wsbg:data {{ ?old dcterms:isReplacedBy ?new }}
        FILTER NOT EXISTS {{ {g} {{ ?new dcterms:replaces ?old }} }} }} ORDER BY ?old""")
    return {
        "works": count(f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ {g} {{ ?s a bf:Work . FILTER(isIRI(?s)) }} }}"),
        # The editions the bibliography lists: each carries its citation as printed. The record of
        # the bibliography itself is in the same graph and has none.
        "editions": count(f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ {g} {{ ?s a bf:Instance ; dcterms:bibliographicCitation ?c }} }}"),
        "editions_replacing_an_earlier_number": count(
            f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ {g} {{ ?s a bf:Instance ; dcterms:replaces ?old }} }}"),
        "held_editions": len(held),
        "held_editions_matched": len(matched),
        "held_editions_unmatched": sorted(u.rsplit("/", 1)[-1] for u in held - matched),
        "held_editions_with_an_earlier_record_in_the_collection": len(described),
        # A copy linked to the bibliography after it was catalogued has no 4.0 record: its edition is
        # described by the 5.0 entry alone (bibliography/copies_linked.csv).
        "held_editions_with_no_earlier_record_in_the_collection": sorted(u.rsplit("/", 1)[-1] for u in held - described),
        "successor_links_the_bibliography_does_not_make": [r["old"].rsplit("/", 1)[-1] for r in unconfirmed],
    }


def build(root, out_dir=None):
    """Write the static files the site serves next to the endpoint. Returns a report."""
    root = Path(root)
    out_dir = Path(out_dir) if out_dir else root / "build" / "publish"
    dumps = out_dir / "dumps"
    dumps.mkdir(parents=True, exist_ok=True)
    store = load(root)
    for name in LAYERS:
        store.dump(output=str(dumps / f"{name}.ttl"), format=ox.RdfFormat.TURTLE,
                   from_graph=graph(name), prefixes=TIDY_PREFIXES)
    store.dump(output=str(dumps / "all.nq"), format=ox.RdfFormat.N_QUADS)
    store.dump(output=str(dumps / "all.trig"), format=ox.RdfFormat.TRIG, prefixes=TIDY_PREFIXES)
    (out_dir / "void.ttl").write_bytes(serialize(void_description(store), ox.RdfFormat.TURTLE))
    index = search_index(store, root)
    (out_dir / "search-index.json").write_text(
        json.dumps(index, ensure_ascii=False, indent=1), encoding="utf-8")
    report = {
        "quads": len(store), "graphs": sizes(store), "items_indexed": len(index),
        "items_with_thumbnail": sum(1 for r in index if r["thumbnail"]),
        "items_with_evidence": sum(1 for r in index if r["features"]),
        "items_in_bibliography": sum(1 for r in index if r["abr50"]),
        "items_in_a_limitation_series": sum(1 for r in index if r["series"]),
        "items_of_a_named_impression": sum(1 for r in index if r["impression"]),
        "items_in_a_named_state": sum(1 for r in index if r["state"]),
        "bibliography": bibliography_report(store),
        "files": {str(p.relative_to(out_dir)): p.stat().st_size
                  for p in sorted(out_dir.rglob("*")) if p.is_file() and p.name != "build_report.json"},
    }
    (out_dir / "build_report.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    return report
