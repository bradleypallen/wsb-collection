"""Re-point the collection's items from version 4.0 editions to version 5.0 editions.

  python repoint.py            edit ../../data.ttl and write ../repoint_report.json
  python repoint.py --check    say what would change and write nothing

data.ttl is edited by hand, and this is such an edit made once by program, at its owner's
request (28 November 2026). It is not part of any pipeline. It is kept because the same
edit will be wanted when 5.0 is superseded, and so that what it did can be read.

What it changes, using the successor each 5.0 edition names (dcterms:replaces in ../abr50.ttl):

  - an item's `bf:itemOf wsbi:abr40-…` becomes the 5.0 edition that replaced that edition;
  - the 4.0 edition record stays, loses `bf:hasItem` (the copy now belongs to the 5.0
    edition) and gains `dcterms:isReplacedBy` naming that 5.0 edition, so that data.ttl
    still says on its own which record describes a copy's edition;
  - a 4.0 work record gains `dcterms:isReplacedBy` in the same way.

A record with no successor, or more than one, is left exactly as it is and reported. An
item whose edition has no single successor keeps its 4.0 edition. Nothing else in the file
is touched: the edit is made to the text, statement by statement, so the diff shows these
lines and no others. Running it twice changes nothing more.
"""
import collections
import datetime
import json
import re
import sys
from pathlib import Path

BIB = Path(__file__).resolve().parent.parent
DATA = BIB.parent / "data.ttl"
REPLACED_BY = "dcterms:isReplacedBy"


def successors():
    """{4.0 local name: [5.0 local names]} for instances and works, from the bibliography."""
    from rdflib import Graph, Namespace
    g = Graph()
    g.parse(str(BIB / "abr50.ttl"), format="turtle")
    out = collections.defaultdict(set)
    for new, old in g.subject_objects(Namespace("http://purl.org/dc/terms/").replaces):
        kind = str(old).rsplit("/", 2)[-2]                  # Instance or Work
        out[(kind, str(old).rsplit("/", 1)[-1])].add(str(new).rsplit("/", 1)[-1])
    return {k: sorted(v) for k, v in out.items()}


def statements(block):
    """A block's lines as statements: the subject with its types, then one group of lines
    per predicate. The ';' or '.' that ends each group is taken off."""
    groups = []
    for line in block:
        if groups and line.startswith("     "):               # a continuation: five spaces or more
            groups[-1].append(line)
        else:
            groups.append([line])
    for group in groups:
        assert group[-1].endswith((" ;", " .")), group[-1]
        group[-1] = group[-1][:-2]
    return groups


def lines_of(groups):
    out = []
    for n, group in enumerate(groups):
        out += group[:-1] + [group[-1] + (" ." if n == len(groups) - 1 else " ;")]
    return out


def repoint(text, succ):
    """The edited text and a report. Pure, so it can be tested on a fragment."""
    stats, left = collections.Counter(), collections.defaultdict(list)
    out = []
    tail = text[len(text.rstrip("\n")):]                     # the file's final newline is not part of a block
    for block in text.rstrip("\n").split("\n\n"):
        lines = block.split("\n")
        head = re.match(r"^(wsbit|wsbi|wsbw):(\S+) a ", lines[0])
        if not head or not lines[-1].endswith(" ."):
            out.append(block)
            continue
        prefix, name = head.groups()
        groups = statements(lines)
        if prefix == "wsbit":
            for group in groups[1:]:
                m = re.fullmatch(r"    bf:itemOf wsbi:(abr40-\S+)", group[0]) if len(group) == 1 else None
                if not m:
                    continue
                new = succ.get(("Instance", m.group(1)), [])
                if len(new) == 1:
                    group[0] = f"    bf:itemOf wsbi:{new[0]}"
                    stats["items re-pointed"] += 1
                else:
                    left["items left on a 4.0 edition with no single successor"].append(f"{name} ({m.group(1)})")
        elif name.startswith("abr40-"):
            kind, to = ("Instance", "wsbi") if prefix == "wsbi" else ("Work", "wsbw")
            new = succ.get((kind, name), [])
            if len(new) != 1:
                left[f"4.0 {kind.lower()} records with {'no' if not new else 'more than one'} successor"].append(name)
            else:
                before = len(groups)
                groups = [g for g in groups if not g[0].startswith("    bf:hasItem ")]
                stats[f"{kind.lower()} records that lost bf:hasItem"] += before - len(groups)
                if not any(g[0].startswith(f"    {REPLACED_BY} ") for g in groups):
                    groups.append([f"    {REPLACED_BY} {to}:{new[0]}"])     # dcterms sorts after bf, as rdflib writes
                    stats[f"{kind.lower()} records given a successor"] += 1
        out.append("\n".join(lines_of(groups)))
    return "\n\n".join(out) + tail, {"changed": {k: v for k, v in sorted(stats.items()) if v},
                                     "left_alone": {k: sorted(v) for k, v in left.items()}}


def main(check=False):
    text = DATA.read_text(encoding="utf-8")
    edited, report = repoint(text, successors())
    report = dict(date=datetime.date.today().isoformat(), **report)
    report["lines_changed"] = sum(a != b for a, b in zip(text.split("\n"), edited.split("\n"))) \
        if text.count("\n") == edited.count("\n") else None
    if not check:
        if edited != text:
            DATA.write_text(edited, encoding="utf-8")
        from rdflib import Graph                              # the file must still parse
        g = Graph()
        g.parse(str(DATA), format="turtle")
        report["triples"] = len(g)
        # What the file now says, however many runs it took: a second run changes nothing,
        # and its "changed" is empty.
        q = lambda body: int(next(iter(g.query("PREFIX bf: <http://id.loc.gov/ontologies/bibframe/> "  # noqa: E731
                                               "PREFIX dcterms: <http://purl.org/dc/terms/> "
                                               f"SELECT (COUNT(*) AS ?n) WHERE {{ {body} }}")))[0])
        report["in_file"] = {
            "items naming a 5.0 edition": q('?i a bf:Item ; bf:itemOf ?e . FILTER(CONTAINS(STR(?e), "/Instance/abr50-"))'),
            "items naming a 4.0 edition": q('?i a bf:Item ; bf:itemOf ?e . FILTER(CONTAINS(STR(?e), "/Instance/abr40-"))'),
            "items naming no edition": q("?i a bf:Item . FILTER NOT EXISTS { ?i bf:itemOf ?e }"),
            "4.0 edition records naming their successor": q("?r a bf:Instance ; dcterms:isReplacedBy ?e"),
            "4.0 work records naming their successor": q("?r a bf:Work ; dcterms:isReplacedBy ?e"),
            "bf:hasItem statements": q("?r bf:hasItem ?i"),
        }
        (BIB / "repoint_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(main(check="--check" in sys.argv), indent=1, ensure_ascii=False))
