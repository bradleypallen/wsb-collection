"""Publish the dataset as linked data from an embedded Oxigraph store.

  python -m publish build            write dumps, VoID and the item index to build/publish/
  python -m publish serve            serve SPARQL, resources and dumps on http://127.0.0.1:8000

Both read the layer files written by `python -m enrich all`. Nothing in the repository is changed.
"""
import argparse
import json
import sys
from pathlib import Path

from . import store


def main():
    ap = argparse.ArgumentParser(prog="python -m publish", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "serve"])
    ap.add_argument("--root", default=".", help="repository root")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8000)
    args = ap.parse_args()
    root = Path(args.root)

    report = store.build(root)
    if args.command == "build":
        print(json.dumps(report, indent=1))
        return 0

    import uvicorn
    from .app import create_app
    log_path = root / "build" / "publish" / "access.log"
    print(f"{report['quads']} quads loaded; requests are logged to {log_path}", file=sys.stderr)
    uvicorn.run(create_app(root, log_path=log_path), host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
