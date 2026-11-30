"""What the competency questions can be answered from, measured.

  python -m publish.baseline          print the report and write build/publish/baseline_report.json

Every question in web/src/questions.json is run, as it is written, against three stores:

  hand      data.ttl alone: the catalogue as it is written by hand
  sources   data.ttl and bibliography/abr50.ttl: the catalogue and the bibliography as committed,
            with no layer a program derives from them
  full      every layer the service loads (needs `python -m enrich all` first)

ONTOLOGY.md says which vocabulary each query uses. This says where its answer comes from, which is
a different thing: a query in pure BIBFRAME and ARM can still count facts that were in nobody's
record until the pipeline read them out of a note. A test holds the document to what this finds.

The questions are written for the full dataset and are not rewritten for a smaller one, so "not
answered" means that the query as asked returns nothing there, not that no query could.
"""
import datetime
import json
import sys
from pathlib import Path

import pyoxigraph as ox

from . import store as st

STORES = {
    "hand": "data.ttl alone: the catalogue as written by hand",
    "sources": "data.ttl and bibliography/abr50.ttl as committed, with no derived layer",
    "full": "every layer the service loads",
}


def stores(root, full=None):
    """The three stores. `full` is where the derived layers are, if not under root (the tests build them elsewhere)."""
    root = Path(root)

    def of(files):
        s = ox.Store()
        for name, rel in files.items():
            s.load(path=str(root / rel), format=ox.RdfFormat.TURTLE, to_graph=st.graph(name))
        return s

    return {"hand": of({"data": "data.ttl"}),
            "sources": of({"data": "data.ttl", "abr50": "bibliography/abr50.ttl"}),
            "full": st.load(full or root)}


def answered(rows):
    """Whether a result is an answer. One row of nothing but zeros and blanks is a count over nothing."""
    if not rows:
        return False
    return not (len(rows) == 1 and all(v in (None, "", "0") for v in rows[0].values()))


def measure(questions, by_store):
    """Run each question against each store. Returns, for each store, the questions answered, in file order."""
    report = {"date": datetime.date.today().isoformat(), "pyoxigraph": ox.__version__,
              "stores": {name: {"about": STORES[name], "triples": len(s)} for name, s in by_store.items()},
              "questions": [], "answered": {name: [] for name in by_store}, "errors": {}}
    for q in questions:
        row = {"id": q["id"], "role": q["role"], "rows": {}}
        for name, s in by_store.items():
            try:
                rows = st.select(s, q["query"])
            except Exception as e:                            # a query the store cannot run is logged, not hidden
                report["errors"][f"{q['id']}@{name}"] = f"{type(e).__name__}: {e}"[:200]
                rows = []
            row["rows"][name] = len(rows) if answered(rows) else 0
            if answered(rows):
                report["answered"][name].append(q["id"])
        report["questions"].append(row)
    report["count"] = {name: len(ids) for name, ids in report["answered"].items()}
    return report


def main(root="."):
    root = Path(root)
    questions = json.loads((root / "web" / "src" / "questions.json").read_text(encoding="utf-8"))["questions"]
    report = measure(questions, stores(root))
    out = root / "build" / "publish"
    out.mkdir(parents=True, exist_ok=True)
    (out / "baseline_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "."), indent=1, ensure_ascii=False))
