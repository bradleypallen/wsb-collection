"""Enrichment pipeline for wsb-collection.

  python -m enrich all             offline steps: collapse, extract, verify, emit, the bibliography's
                                   entities, series, impressions, links, validate
  python -m enrich all --online    the same, plus Wikidata reconciliation (needs network)
  python -m enrich metadata DB     write build/metadata.json for a built Datasette database

data.ttl and bibliography/abr50.ttl are read and never written. Everything generated can be
deleted and rebuilt.
"""
import argparse
import json
import sys
from pathlib import Path

from . import bibliography, entities, evidence, extract, impressions, links, series, site, validate, verify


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
              "evidence": evidence.build(data, out),
              # after verify: an author or publisher met in an item note already has a URI
              "bibliography": bibliography.build(repo, out),
              # limitation series from the bibliography's notes, and the copies that belong to them
              "series": series.build(repo, out),
              # impressions, issues, states and variants from the same notes, and the copies that say which they are
              "impressions": impressions.build(repo, out)}
    if args.online:
        from . import reconcile
        report["reconcile"] = reconcile.run(out)
        report["reconcile_bibliography"] = reconcile.run(out, "abr50")
    report["links"] = links.build(out)
    report["validate"] = validate.run(data, out)
    report["site"] = site.merge(repo, out)
    print(json.dumps(report, indent=1, default=str))
    return 0 if report["validate"]["ok"] and report["bibliography"]["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
