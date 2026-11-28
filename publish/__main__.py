"""Publish the dataset as linked data from an embedded Oxigraph store.

  python -m publish build            write dumps, VoID and the item index to build/publish/
  python -m publish serve            serve SPARQL, resources and dumps on http://127.0.0.1:8000

Both read the layer files written by `python -m enrich all`. Nothing in the repository is changed.

In a container: `python -m publish serve --host 0.0.0.0 --no-build --log -`. The port
defaults to $PORT, which Cloud Run sets; the files are built into the image, so nothing
is written at run time; and requests are logged to standard output for the platform to collect.
"""
import argparse
import json
import os
import sys
from pathlib import Path

from . import store


def main():
    ap = argparse.ArgumentParser(prog="python -m publish", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["build", "serve"])
    ap.add_argument("--root", default=".", help="repository root")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", 8000)))
    ap.add_argument("--no-build", action="store_true",
                    help="serve the files already in build/publish/ without rewriting them")
    ap.add_argument("--log", default=None,
                    help="request log file, or - for standard output (default: build/publish/access.log)")
    args = ap.parse_args()
    root = Path(args.root)

    if args.command == "build":
        print(json.dumps(store.build(root), indent=1))
        return 0

    if not args.no_build:
        store.build(root)
    import uvicorn
    from .app import create_app
    log_path = args.log or root / "build" / "publish" / "access.log"
    app = create_app(root, log_path=log_path)
    print(f"{len(app.state.store)} quads loaded; listening on {args.host}:{args.port}; "
          f"requests are logged to {'standard output' if log_path == '-' else log_path}", file=sys.stderr)
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    sys.exit(main())
