"""Step 1c. Write links.ttl: outbound links for the collapsed entities.

Inputs (all under reconciliation/):
  entities.csv, entities_evidence.csv   from entities.py and verify.py
  entities_abr50.csv                    from bibliography.py: entities met only in the bibliography
  roles.csv                             static role -> MARC relator mapping
  matches.csv, matches_abr50.csv        from reconcile.py (optional: absent until an online run)
  overrides.csv                         optional human corrections: uri,qid,decision  (always wins)

Every link carries a wsbv:Match record saying how it was made, so a consumer
can filter by method or drop the machine layer entirely.
"""
import csv
import datetime
import json
import sys
from pathlib import Path

from rdflib import Literal, RDF, RDFS, URIRef, XSD

from .common import BF, PROV, REL, SKOS, WD, WSBD, WSBV, load, local, new_graph, norm_key, write


def read(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def add_link(g, subject, relation, target, method, signals, date, n):
    g.add((subject, relation, target))
    m = WSBD["Match/" + str(subject).split("/data/", 1)[-1].replace("/", "-") + f"-{n}"]
    g.add((m, RDF.type, WSBV.Match))
    g.add((m, WSBV.matchSubject, subject))
    g.add((m, WSBV.matchRelation, relation))
    g.add((m, WSBV.matchObject, target))
    g.add((m, WSBV.method, Literal(method)))
    if signals:
        g.add((m, WSBV.signals, Literal(signals)))
    g.add((m, PROV.generatedAtTime, Literal(date, datatype=XSD.date)))


def build(out_dir):
    rec = Path(out_dir) / "reconciliation"
    entities = {e["uri"]: e for e in read(rec / "entities.csv") + read(rec / "entities_evidence.csv")
                + read(rec / "entities_abr50.csv")}
    roles = {norm_key(r["label"]): r for r in read(rec / "roles.csv")}
    matches = {m["uri"]: m for m in read(rec / "matches.csv") + read(rec / "matches_abr50.csv")}
    for o in read(rec / "overrides.csv"):
        matches[o["uri"]] = dict(matches.get(o["uri"], {}), **o, signals='{"override": true}')

    g = new_graph()
    today = datetime.date.today().isoformat()
    stats = {"roles": 0, "exact": 0, "close": 0, "unlinked": 0}
    # The roles people play on a copy (signer, former owner) are used only in the evidence layer,
    # so they are in no entity table; they are linked from the same role table as the rest.
    evidence = Path(out_dir) / "evidence.ttl"
    if evidence.exists():
        described = load(evidence)
        for role in described.subjects(RDF.type, BF.Role):
            entities.setdefault(str(role), {"kind": "role", "label": str(described.value(role, RDFS.label))})
    for uri, e in sorted(entities.items()):
        s = URIRef(uri)
        if e["kind"] == "role":
            r = roles.get(norm_key(e["label"]))
            if r:
                # A three-letter code is a Library of Congress relator; anything else is the term's own address.
                term = URIRef(r["relator"]) if r["relator"].startswith("http") else REL[r["relator"]]
                add_link(g, s, SKOS.exactMatch, term, "static role table", r["checked_against"], today, 1)
                stats["roles"] += 1
            continue
        m = matches.get(uri)
        if not m or m.get("decision") not in ("exact", "close") or not m.get("qid"):
            stats["unlinked"] += 1
            continue
        rel = SKOS.exactMatch if m["decision"] == "exact" else SKOS.closeMatch
        date = m.get("checked") or today
        add_link(g, s, rel, WD[m["qid"]], "wikidata reconciliation", m.get("signals", ""), date, 1)
        stats[m["decision"]] += 1
        if m["decision"] == "exact":            # authority ids are only trusted via an exact match
            n = 2
            for key, base in (("viaf", "http://viaf.org/viaf/"),
                              ("lcnaf", "http://id.loc.gov/authorities/names/"),
                              ("isni", "https://isni.org/isni/")):
                if m.get(key):
                    add_link(g, s, SKOS.exactMatch, URIRef(base + m[key]),
                             f"via Wikidata {m['qid']}", "", date, n)
                    n += 1
    write(g, Path(out_dir) / "links.ttl")
    return stats


if __name__ == "__main__":
    print(build(sys.argv[1]))
