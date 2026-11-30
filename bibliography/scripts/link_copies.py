"""Name the edition of a copy that named none.

  python link_copies.py            edit ../../data.ttl and write ../copies_linked_report.json
  python link_copies.py --check    say what would change and write nothing

data.ttl is edited by hand, and this is such an edit made by program at its owner's request
(29 November 2026). It is not part of any pipeline.

Forty-three copies said nothing about which edition they are copies of: they were catalogued
with no number of the bibliography, and the re-pointing of 28 November moved only links that
were already there. A question such as "which first editions do I lack?" cannot see such a
copy. ../copies_linked.csv lists the copies that are copies of an edition of version 5.0,
each with the reason; a copy that is not in that list is left with no edition, because the
bibliography does not list what it is a copy of (a foreword in another writer's book, a
letter, a drawing).

What it changes: the item gains `bf:itemOf wsbi:abr50-…`, and nothing else. A row is refused,
and reported, if the item or the edition does not exist, if the item already names another
edition, or if neither the edition's citation nor its entry's heading prints the copy's year and `decided_by` is not
`owner`. The edit is made to the text, so the diff shows one line for each copy. Running it
twice changes nothing more.
"""
import csv
import datetime
import json
import re
import sys
from pathlib import Path

from repoint import lines_of, statements

BIB = Path(__file__).resolve().parent.parent
DATA = BIB.parent / "data.ttl"
DECISIONS = BIB / "copies_linked.csv"


def decisions(path=DECISIONS):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def citations():
    """{edition local name: its citation and its entry's heading, as printed} from the bibliography.
    An edition's own citation can be only a physical description; the year is then in the heading."""
    from rdflib import Graph, Namespace
    BF, DCT = Namespace("http://id.loc.gov/ontologies/bibframe/"), Namespace("http://purl.org/dc/terms/")
    g = Graph()
    g.parse(str(BIB / "abr50.ttl"), format="turtle")
    out = {}
    for e, c in g.subject_objects(DCT.bibliographicCitation):
        if "/Instance/" in str(e):
            heading = g.value(g.value(e, BF.instanceOf), DCT.bibliographicCitation) or ""
            out[str(e).rsplit("/", 1)[-1]] = f"{c} {heading}"
    return out


def link(text, rows, cited):
    """The edited text and a report. Pure, so it can be tested on a fragment."""
    want = {row["item"]: row for row in rows}
    linked, already, refused, seen = [], [], {}, set()
    out = []
    tail = text[len(text.rstrip("\n")):]
    for block in text.rstrip("\n").split("\n\n"):
        lines = block.split("\n")
        head = re.match(r"^wsbit:(\S+) a ", lines[0])
        row = want.get(head.group(1)) if head and lines[-1].endswith(" .") else None
        if not row:
            out.append(block)
            continue
        name, edition = row["item"], row["edition"]
        seen.add(name)
        groups = statements(lines)
        named = [g[0].split()[-1] for g in groups[1:] if g[0].startswith("    bf:itemOf ")]
        year = next((re.search(r"\d{4}", g[0]).group(0) for g in groups[1:]
                     if g[0].startswith("    bf:originDate ") and re.search(r"\d{4}", g[0])), None)
        if named == [f"wsbi:{edition}"]:
            already.append(name)
        elif named:
            refused[name] = f"already names {', '.join(named)}"
        elif edition not in cited:
            refused[name] = f"{edition} is not an edition of the bibliography"
        elif row["decided_by"] != "owner" and (not year or year not in cited[edition]):
            refused[name] = f"neither the citation of {edition} nor its heading prints the copy's year ({year})"
        else:
            # bf:itemOf goes where rdflib would write it: after the last statement that sorts before it.
            at = 1 + sum(g[0].strip().split()[0] < "bf:itemOf" for g in groups[1:])
            groups.insert(at, [f"    bf:itemOf wsbi:{edition}"])
            linked.append(name)
        out.append("\n".join(lines_of(groups)))
    for name in sorted(set(want) - seen):
        refused[name] = "no such item"
    return "\n\n".join(out) + tail, {"linked": linked, "already_linked": already, "refused": refused}


def main(check=False):
    text = DATA.read_text(encoding="utf-8")
    rows = decisions()
    edited, report = link(text, rows, citations())
    report = dict(date=datetime.date.today().isoformat(), decisions=len(rows),
                  decided_by_owner=sorted(r["item"] for r in rows if r["decided_by"] == "owner"), **report)
    report["lines_added"] = edited.count("\n") - text.count("\n")
    if not check:
        if edited != text:
            DATA.write_text(edited, encoding="utf-8")
        from rdflib import Graph                              # the file must still parse
        before, after = Graph(), Graph()
        before.parse(data=text, format="turtle")
        after.parse(str(DATA), format="turtle")
        report["triples_before"], report["triples_after"] = len(before), len(after)
        assert len(after) - len(before) == len(report["linked"]), "something other than the links changed"
        q = lambda body: int(next(iter(after.query("PREFIX bf: <http://id.loc.gov/ontologies/bibframe/> "  # noqa: E731
                                                   f"SELECT (COUNT(*) AS ?n) WHERE {{ {body} }}")))[0])
        report["in_file"] = {
            "items": q("?i a bf:Item"),
            "items naming an edition": q("?i a bf:Item . FILTER EXISTS { ?i bf:itemOf ?e }"),
            "items naming no edition": q("?i a bf:Item . FILTER NOT EXISTS { ?i bf:itemOf ?e }"),
        }
        # The report is added to, not rebuilt: a second run links nothing and must not lose what the first did.
        path = BIB / "copies_linked_report.json"
        runs = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        if report["linked"] or not runs:
            runs.append(report)
            path.write_text(json.dumps(runs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(main(check="--check" in sys.argv), indent=1, ensure_ascii=False))
