"""Step 3b. Verify every extracted assertion; keep only what survives.

Inputs   extractions/rules.jsonl   from extract.py
         extractions/llm.jsonl     LLM pass (optional)
         extractions/aliases.csv   collection conventions ("Burroughs" = William S. Burroughs)
         extractions/refuted.json  ids struck by the independent review (optional)
Outputs  extractions/accepted.jsonl, extractions/rejected.jsonl,
         extractions/review_packet.json (what the independent reviewer reads)

Nothing here asks a person anything. An assertion that fails a check is dropped
and logged with the reason.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

from rdflib import RDF, RDFS

from .common import BF, WSBD, load, norm_key, slugify
from .extract import NAME, dealer_quotes, load_items

PARTICLES = {"de", "di", "von", "van", "le", "la", "du", "del"}
ORG_WORDS = re.compile(r"\b(Books|Press|Gallery|Bookseller|Editions|Library|Records)\b")
HOUSING_TYPES = {"slipcase", "clamshell box", "box", "dust jacket", "frame", "envelope",
                 "shrinkwrap", "chemise", "shipping carton", "mount"}
COPY_TYPES = {"presentation copy", "association copy", "author's copy", "proof",
              "uncorrected proof", "advance copy", "review copy", "made-up copy"}
PRIMARY = {"signature": "signer", "inscription": "inscriber", "ownership": "owner",
           "annotation": "by", "acquisition": "source", "dealer_description": "attributed_to"}
ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def fold(s):
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def roman(s):
    total = 0
    for a, b in zip(s, s[1:] + " "):
        total += -ROMAN[a] if b in ROMAN and ROMAN[b] > ROMAN[a] else ROMAN[a]
    return total


def names_in(text):
    """Capitalised multi-word names in running text, not crossing sentence ends."""
    out = set()
    for m in re.finditer(r"[A-Z][\w'’-]*\.?(?: (?:[A-Z][\w'’-]*\.?|de|di|von|van))+", text):
        run = []
        for tok in m.group(0).split():
            run.append(tok.rstrip(".") if len(tok) > 2 else tok)
            if tok.endswith(".") and len(tok) > 2:        # sentence end, not an initial
                out.add(" ".join(run))
                run = []
        out.add(" ".join(run))
    return {n for n in out if len(n.split()) > 1}


class Resolver:
    """Turn a name as written in a note into an entity, without guessing."""

    def __init__(self, data_path, out_dir):
        out_dir = Path(out_dir)
        self.index = {}
        with open(out_dir / "reconciliation" / "entities.csv", encoding="utf-8") as f:
            for e in csv.DictReader(f):
                if e["kind"] in ("person", "publisher"):
                    for label in [e["label"]] + [v for v in e["variants"].split("|") if v]:
                        key = fold(norm_key(label))
                        if key not in self.index or e["kind"] == "person":
                            self.index[key] = (e["label"], e["uri"])
        self.aliases = {}
        path = out_dir / "extractions" / "aliases.csv"
        if path.exists():
            with open(path, encoding="utf-8") as f:
                self.aliases = {r["as_written"]: r["name"] for r in csv.DictReader(f)}
        g = load(data_path)
        self.contributors = {}                       # item uri -> contributor labels
        for item in set(g.subjects(RDF.type, BF.Item)):
            names = set()
            for p in (BF.itemOf, BF.instanceOf):
                for inst in g.objects(item, p):
                    for res in [inst] + list(g.objects(inst, BF.instanceOf)):
                        for c in g.objects(res, BF.contribution):
                            for a in g.objects(c, BF.agent):
                                names.add(str(g.value(a, RDFS.label)))
            self.contributors[str(item)] = names
        self.minted = {}

    def resolve(self, name, item):
        name = self.aliases.get(name, name)
        hit = self.index.get(fold(norm_key(name)))
        if hit:
            return {"label": hit[0], "uri": hit[1], "how": "existing entity", "new": False}
        tokens = name.split()
        if len(tokens) == 1 or tokens[0].lower() in PARTICLES:
            surname = fold(tokens[-1])
            pool = names_in(item["note"]) | self.contributors.get(item["uri"], set())
            full = {n for n in pool if len(n.split()) > 1 and fold(n.split()[-1]) == surname
                    and n.split()[0].lower() not in PARTICLES and n != name}
            full = {self.aliases.get(n, n) for n in full}
            if len({fold(norm_key(n)) for n in full}) == 1:
                return dict(self.resolve(sorted(full)[0], item), how="surname matched in same note")
            return {"label": name, "uri": None, "how": "unresolved", "new": False}
        uri = str(WSBD[f"Agent/{slugify(name)}"])
        kind = "organization" if ORG_WORDS.search(name) else "person"
        self.minted.setdefault(uri, {"uri": uri, "label": name, "kind": kind, "items": set()})
        self.minted[uri]["items"].add(item["item"])
        return {"label": name, "uri": uri, "how": "new entity", "new": True}


def check(rec, item, quotes):
    """Return a list of failed checks (empty means the assertion stands)."""
    note, span, v, facet = item["note"], rec["span"], rec["value"], rec["facet"]
    fails = []
    if not span or span not in note:
        return ["span is not verbatim in the note"]
    if v.get("as_written") and v["as_written"] not in span:
        fails.append("as_written is not in the span")
    folded = fold(note)
    names = []
    key = PRIMARY.get(facet)
    if key and v.get(key) and not v.get("as_written"):
        names.append(v[key])
    names += [v[k] for k in ("recipient", "source_org") if v.get(k)]
    names += v.get("recipients", [])
    for n in names:
        if n != "the author" and fold(n.split()[-1]) not in folded:
            fails.append(f"name not grounded in the note: {n}")
    for k in ("text", "date", "location", "when", "recipient_text"):
        if v.get(k) and v[k] not in note:
            fails.append(f"{k} is not verbatim in the note")
    if facet == "limitation":
        des, size, kind = v.get("designation"), v.get("series_size"), v.get("designation_type")
        for num in (size, v.get("stated_edition_size")):
            if num is not None and (num < 1 or str(num) not in span):
                fails.append("number not in span")
        if des and des not in span:
            fails.append("designation not in span")
        if des and size:
            n = int(des) if kind == "number" else roman(des) if kind == "roman" else None
            if n is not None and not 1 <= n <= size:
                fails.append("copy number exceeds series size")
            if kind == "letter" and not ("A" <= des <= "Z" and len(des) == 1):
                fails.append("letter designation is not a single letter")
    if facet == "housing" and v.get("type") not in HOUSING_TYPES:
        fails.append("unknown housing type")
    if facet == "copy_type" and v.get("type") not in COPY_TYPES:
        fails.append("unknown copy type")
    if facet == "condition" and rec["method"] == "rules":
        a = note.find(span)
        if any(qa <= a < qb for _, _, qa, qb in quotes):
            fails.append("condition statement is inside a dealer quotation")
    return fails


def run(data_path, out_dir):
    out_dir = Path(out_dir)
    ex = out_dir / "extractions"
    items = {i["item"]: i for i in load_items(data_path)}
    resolver = Resolver(data_path, out_dir)

    def read(name):
        path = ex / name
        if not path.exists():
            return []
        with open(path, encoding="utf-8") as f:
            return [json.loads(line) for line in f if line.strip()]

    llm = [dict(r, method="llm") for r in read("llm.jsonl")]
    rules = read("rules.jsonl")
    llm_written = {(r["item"], r["facet"], r["value"].get("as_written")) for r in llm}

    accepted, rejected, seen = [], [], {}
    for rec in llm + rules:
        item = items.get(rec["item"])
        if not item:
            rejected.append(dict(rec, reasons=["unknown item"]))
            continue
        quotes = dealer_quotes(item["note"])
        v, facet = rec["value"], rec["facet"]
        key = PRIMARY.get(facet)
        if rec["method"] == "rules" and key and (rec["item"], facet, v.get(key)) in llm_written:
            continue                                  # the LLM pass normalised this name
        fails = check(rec, item, quotes)
        agents = {}
        if not fails:
            for k in [key, "recipient", "source_org"] if key else []:
                if v.get(k):
                    agents[k] = resolver.resolve(v[k], item)
            if v.get("recipients"):
                agents["recipients"] = [resolver.resolve(n, item) for n in v["recipients"]]
            if key and v.get(key) == "the author":
                authors = resolver.contributors.get(item["uri"], set())
                if len(authors) == 1:
                    agents[key] = resolver.resolve(sorted(authors)[0], item)
                else:
                    fails.append("'the author' could not be resolved")
        if fails:
            rejected.append(dict(rec, reasons=fails))
            continue
        a = item["note"].find(rec["span"])
        stated_by = next((resolver.resolve(n, item) for n, _, qa, qb in quotes
                          if qa <= a < qb and facet != "dealer_description"), None)
        primary = agents.get(key, {}).get("label") if key else None
        core = {k: v[k] for k in ("designation", "series_size", "stated_edition_size", "type",
                                  "kind", "text") if k in v}
        dedupe = (rec["item"], facet, primary,
                  json.dumps(core, sort_keys=True) if core or primary else rec["span"])
        if dedupe in seen:
            if seen[dedupe]["method"] != rec["method"]:
                seen[dedupe]["method"] = "rules+llm"
            continue
        out = {"item": rec["item"], "facet": facet, "span": rec["span"], "offset": a,
               "value": v, "agents": agents, "method": rec["method"]}
        if stated_by:
            out["stated_by"] = stated_by
        seen[dedupe] = out
        accepted.append(out)

    counter = {}
    for r in sorted(accepted, key=lambda r: (r["item"], r["facet"], r["offset"])):
        n = counter[(r["item"], r["facet"])] = counter.get((r["item"], r["facet"]), 0) + 1
        r["id"] = f"{r['item']}/{r['facet']}-{n}"
    accepted.sort(key=lambda r: r["id"])

    # two copies of one edition cannot carry the same number
    by_copy = {}
    for r in accepted:
        if r["facet"] == "limitation" and r["value"].get("designation"):
            k = (tuple(items[r["item"]]["instances"]), r["value"]["designation"],
                 r["value"].get("series_size"))
            if k[0]:
                by_copy.setdefault(k, []).append(r)
    clash = {r["id"] for rs in by_copy.values() if len(rs) > 1 for r in rs}

    refuted = {}
    if (ex / "refuted.json").exists():
        refuted = {r["id"]: r.get("reason", "") for r in json.loads((ex / "refuted.json").read_text())}
    final = []
    for r in accepted:
        if r["id"] in refuted:
            rejected.append(dict(r, reasons=["refuted by independent review: " + refuted[r["id"]]]))
        elif r["id"] in clash:
            rejected.append(dict(r, reasons=["same copy number claimed for two copies of one edition"]))
        else:
            final.append(r)

    def dump(name, rows):
        with open(ex / name, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    dump("accepted.jsonl", final)
    dump("rejected.jsonl", rejected)
    packet = [{"item": k, "title": i["title"], "note": i["note"],
               "assertions": [{"id": r["id"], "facet": r["facet"], "span": r["span"],
                               "value": r["value"],
                               "resolved": {k2: (a if isinstance(a, list) else a["label"])
                                            for k2, a in r["agents"].items()}}
                              for r in final if r["item"] == k]}
              for k, i in items.items() if i["note"]]
    (ex / "review_packet.json").write_text(json.dumps(packet, ensure_ascii=False, indent=1))

    with open(out_dir / "reconciliation" / "entities_evidence.csv", "w", newline="",
              encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["uri", "kind", "label", "variants", "nodes",
                                          "first_year", "last_year", "titles", "places"])
        w.writeheader()
        used = {a["uri"] for r in final for a in _agents(r) if a.get("new")}
        for uri, m in sorted(resolver.minted.items()):
            if uri in used:
                years = [int(y) for i in m["items"] for y in re.findall(r"\d{4}", items[i]["date"])]
                w.writerow({"uri": uri, "kind": "person" if m["kind"] == "person" else "publisher",
                            "label": m["label"], "variants": "", "nodes": len(m["items"]),
                            "first_year": min(years) if years else "",
                            "last_year": max(years) if years else "",
                            "titles": "|".join(sorted(items[i]["title"] for i in m["items"])),
                            "places": ""})
    by_facet, by_method = {}, {}
    for r in final:
        by_facet[r["facet"]] = by_facet.get(r["facet"], 0) + 1
        by_method[r["method"]] = by_method.get(r["method"], 0) + 1
    return {"accepted": len(final), "rejected": len(rejected), "by_facet": by_facet,
            "by_method": by_method, "items_with_evidence": len({r["item"] for r in final})}


def _agents(r):
    out = []
    for a in r["agents"].values():
        out += a if isinstance(a, list) else [a]
    if r.get("stated_by"):
        out.append(r["stated_by"])
    return out


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], sys.argv[2]), indent=1))
