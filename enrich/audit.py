"""Draw a small random sample of accepted assertions for a yes/no accuracy check.

  python -m enrich.audit [out_dir] [n]   writes audit_sample.csv

Half the sample comes from the rule-based pass and half from the LLM pass, so both
are measured. The seed is fixed: the same data gives the same sample.
"""
import csv
import json
import random
import sys
from pathlib import Path

SEED = 20261127


def names(a):
    if isinstance(a, list):
        return " and ".join(x["label"] for x in a)
    return a["label"]


def claim(r):
    v, ag, f = r["value"], r["agents"], r["facet"]
    if f == "signature":
        s = f"{names(ag['signer'])} signed this copy"
        if v.get("location"):
            s += f" ({v['location']})"
        return s + (f", dated {v['date']}" if v.get("date") else "")
    if f == "inscription":
        s = f"Inscribed by {names(ag['inscriber'])}" if ag.get("inscriber") else "Inscribed"
        to = [names(ag[k]) for k in ("recipient", "recipients") if ag.get(k)] or \
             ([v["recipient_text"]] if v.get("recipient_text") else [])
        if to:
            s += " to " + " and ".join(to)
        return s + (f': "{v["text"]}"' if v.get("text") else "")
    if f == "annotation":
        s = v["kind"].capitalize()
        if ag.get("by"):
            s += f" by {names(ag['by'])}"
        return s + (f': "{v["text"]}"' if v.get("text") else "")
    if f == "limitation":
        if v.get("designation"):
            s = f"This copy is {v['designation']} of {v['series_size']}"
        elif v.get("series_size"):
            s = f"One of {v['series_size']}"
        else:
            s = f"Stated edition size: {v['stated_edition_size']}"
        if v.get("designation_type") == "unnumbered":
            s += ", unnumbered"
        return s + (" (uncertain)" if v.get("certainty") else "")
    if f == "ownership":
        return f"Formerly owned by {names(ag['owner'])} (basis: {v.get('basis', '')})"
    if f == "acquisition":
        return f"Acquired from {names(ag['source'])}" + (f", {v['when']}" if v.get("when") else "")
    if f == "laid_in":
        return "Material laid in or accompanying this copy"
    if f == "housing":
        return f"Has a {v['type']}" + (" (as issued)" if v.get("as_issued") else "")
    if f == "condition":
        return "Your own statement about this copy's condition or completeness"
    if f == "dealer_description":
        return f"Quoted description attributed to {names(ag['attributed_to'])}"
    if f == "copy_type":
        return f"This is {'an' if v['type'][0] in 'aeiou' else 'a'} {v['type']}"
    return f


def run(out_dir, n=30):
    out_dir = Path(out_dir)
    with open(out_dir / "extractions" / "accepted.jsonl", encoding="utf-8") as f:
        rows = [json.loads(line) for line in f]
    rng = random.Random(SEED)
    llm = [r for r in rows if "llm" in r["method"]]
    rules = [r for r in rows if r["method"] == "rules"]
    sample = rng.sample(llm, min(n // 2, len(llm))) + rng.sample(rules, min(n - n // 2, len(rules)))
    rng.shuffle(sample)
    with open(out_dir / "audit_sample.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["#", "Item", "Claim", "Evidence in your note", "Pass", "Correct? (y/n)", "Comment"])
        for i, r in enumerate(sample, 1):
            span = r["span"] if len(r["span"]) < 260 else r["span"][:257] + "..."
            w.writerow([i, r["item"], claim(r), span, "LLM" if "llm" in r["method"] else "rules", "", ""])
    return {"sampled": len(sample), "from": len(rows)}


if __name__ == "__main__":
    print(run(sys.argv[1] if len(sys.argv) > 1 else ".", int(sys.argv[2]) if len(sys.argv) > 2 else 30))
