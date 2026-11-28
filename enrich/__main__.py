"""Enrichment pipeline for wsb-collection.

  python -m enrich all             offline steps: collapse, extract, verify, emit, validate
  python -m enrich all --online    the same, plus Wikidata reconciliation (needs network)
  python -m enrich metadata DB     write build/metadata.json for a built Datasette database

data.ttl is read and never written. Everything generated can be deleted and rebuilt.
"""
import argparse
import json
import sys
from pathlib import Path

from . import entities, evidence, extract, links, site, validate, verify


def main():
    ap = argparse.ArgumentParser(prog="python -m enrich", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["all", "metadata"])
    ap.add_argument("db", nargs="?")
    ap.add_argument("--repo", default=".", help="repository root (holds data.ttl)")
    ap.add_argument("--out", default=None, help="output root (default: the repository root)")
    ap.add_argument("--online", action="store_true", help="also reconcile against Wikidata")
    args = ap.parse_args()
    repo = Path(args.repo)
    out = Path(args.out) if args.out else repo
    data = repo / "data.ttl"

    if args.command == "metadata":
        print(json.dumps(site.metadata(repo, out, args.db)))
        return 0

    report = {"entities": entities.build(data, out),
              "extract": extract.run(data, out),
              "verify": verify.run(data, out),
              "evidence": evidence.build(data, out)}
    if args.online:
        from . import reconcile
        report["reconcile"] = reconcile.run(out)
    report["links"] = links.build(out)
    report["validate"] = validate.run(data, out)
    report["site"] = site.merge(repo, out)
    print(json.dumps(report, indent=1, default=str))
    return 0 if report["validate"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
