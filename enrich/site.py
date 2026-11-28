"""Optional: files for publishing the enriched graph through the existing Datasette site.

  build/site.ttl       data.linked.ttl + links.ttl + evidence.ttl + vocab.ttl
  build/context.json   the repository's context.json plus the new terms
  build/metadata.json  metadata.json with the new join tables hidden (needs the built db)

Nothing in the repository's own context.json or metadata.json is changed.
"""
import json
import sqlite3
import sys
from pathlib import Path

from rdflib import RDF

from .common import load, new_graph

EXTRA_PREFIXES = {
    "prov": "http://www.w3.org/ns/prov#",
    "bflc": "http://id.loc.gov/ontologies/bflc/",
    "wsbv": "https://wsburroughs.link/vocab/",
}


def merge(repo, out_dir):
    repo, out_dir = Path(repo), Path(out_dir)
    site = new_graph()
    for path in (out_dir / "build" / "data.linked.ttl", out_dir / "links.ttl",
                 out_dir / "evidence.ttl", out_dir / "vocab.ttl"):
        g = load(path)
        for prefix, ns in g.namespaces():
            site.bind(prefix, ns, override=False)
        for t in g:
            site.add(t)
    site.serialize(destination=str(out_dir / "build" / "site.ttl"), format="turtle")

    doc = json.loads((repo / "context.json").read_text(encoding="utf-8"))
    ctx = doc["@context"]
    prefixes = {k: v for k, v in ctx.items() if isinstance(v, str) and v.endswith(("/", "#"))}
    prefixes.update(EXTRA_PREFIXES)

    def expand(value):
        if ":" in value and not value.startswith("http"):
            p, _, rest = value.partition(":")
            return prefixes.get(p, p + ":") + rest
        return value

    mapped = {expand(v["@id"]) for v in ctx.values() if isinstance(v, dict) and "@id" in v}
    used = set(site.predicates()) | set(site.objects(None, RDF.type))
    added = 0
    for prefix, ns in EXTRA_PREFIXES.items():
        ctx.setdefault(prefix, ns)
    for iri in sorted(str(u) for u in used):
        for prefix, ns in EXTRA_PREFIXES.items():
            if iri.startswith(ns) and iri not in mapped:
                term = iri[len(ns):]
                if term and term not in ctx:
                    ctx[term] = {"@id": f"{prefix}:{term}"}
                    added += 1
    (out_dir / "build" / "context.json").write_text(json.dumps(doc, indent=2), encoding="utf-8")
    return {"site_triples": len(site), "context_terms_added": added}


def metadata(repo, out_dir, db_path):
    repo, out_dir = Path(repo), Path(out_dir)
    meta = json.loads((repo / "metadata.json").read_text(encoding="utf-8"))
    tables = meta["databases"]["data"]["tables"]
    con = sqlite3.connect(db_path)
    names = [r[0] for r in con.execute("select name from sqlite_master where type = 'table'")]
    hidden = 0
    for name in names:
        if "_" in name and name not in tables:       # join tables stay out of the index page
            tables[name] = {"hidden": True}
            hidden += 1
    (out_dir / "build" / "metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"tables": len(names), "newly_hidden": hidden}


if __name__ == "__main__":
    print(merge(sys.argv[1], sys.argv[2]))
