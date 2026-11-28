"""Step 1b. Reconcile agents and places against Wikidata. Needs network access.

Reads  reconciliation/entities.csv
Writes reconciliation/matches.csv   one row per entity: decision, QID, signals

Policy: precision over recall. A link is only written when independent signals
agree; anything ambiguous gets no link. Decisions:
  exact  -> skos:exactMatch   name + type + compatible dates + corroboration
  close  -> skos:closeMatch   plausible and unique, but not corroborated
  none   -> no link

The decision functions are pure (no network) so they can be unit tested.
"""
import csv
import datetime
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .common import norm_key

WDQS = "https://query.wikidata.org/sparql"
UA = "wsb-collection-enrich/0.1 (https://github.com/bradleypallen/wsb-collection)"
ANCHOR_LCNAF = "n79026862"      # William S. Burroughs, from the dataset's dcterms:subject
LANGS = ("en", "fr", "de", "nl", "it")
BATCH = 20

PERSON_OCC = re.compile(
    r"writer|poet|novelist|author|translator|editor|publisher|artist|painter|photograph|"
    r"journalist|critic|musician|film|director|illustrator|bookseller|librarian|scholar|"
    r"professor|biographer|essayist|playwright|singer|composer|actor|cartoonist|printer|"
    r"curator|historian|sculptor|designer|calligrapher|academic|teacher|collector", re.I)
ORG_TYPE = re.compile(
    r"publish|press|imprint|record label|book|gallery|museum|university|magazine|"
    r"periodical|company|business|organi[sz]ation|theat|club|label|enterprise", re.I)
SETTLEMENT = re.compile(
    r"city|town|village|municipal|settlement|commune|borough|capital|metropolis|"
    r"census|hamlet|parish|locality", re.I)
REGION = re.compile(r"county|country|state|province|region|historical", re.I)

QUALIFIERS = {
    "calif.": "California", "ca": "California", "n.y.": "New York", "ny": "New York",
    "mass.": "Massachusetts", "ma": "Massachusetts", "ky.": "Kentucky", "n.m.": "New Mexico",
    "n.j.": "New Jersey", "w.va.": "West Virginia", "minn.": "Minnesota", "ohio": "Ohio",
    "kansas": "Kansas", "michigan": "Michigan", "ill.": "Illinois", "va": "Virginia",
    "england": "England", "uk": "United Kingdom", "france": "France",
    "switzerland": "Switzerland", "india": "India", "essex": "Essex",
    "netherlands": "Netherlands", "germany": "Germany",
}


# --------------------------------------------------------------------------- network
def sparql(query, retries=4):
    data = urllib.parse.urlencode({"query": query}).encode()
    req = urllib.request.Request(WDQS, data=data, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                rows = json.load(r)["results"]["bindings"]
                return [{k: v["value"] for k, v in row.items()} for row in rows]
        except Exception as e:                       # 429 / 5xx / timeout: back off
            if attempt == retries - 1:
                raise
            time.sleep(5 * (attempt + 1))
    return []


def values_block(names):
    lits = []
    for n in names:
        esc = n.replace("\\", "\\\\").replace('"', '\\"')
        lits += [f'"{esc}"@{lang}' for lang in LANGS]
    return " ".join(lits)


Q_ANCHOR = ('SELECT ?item ?label WHERE { ?item wdt:P244 "%s" ; rdfs:label ?label '
            'FILTER(LANG(?label) = "en") } LIMIT 1')

Q_PERSON = """
SELECT ?name ?item ?label ?desc ?born ?died ?viaf ?lcnaf ?isni ?occ ?links ?anchored ?work WHERE {
  VALUES ?name { %(values)s }
  { ?item rdfs:label ?name } UNION { ?item skos:altLabel ?name }
  ?item wdt:P31 wd:Q5 ; wikibase:sitelinks ?links .
  OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item wdt:P569 ?born }
  OPTIONAL { ?item wdt:P570 ?died }
  OPTIONAL { ?item wdt:P214 ?viaf }
  OPTIONAL { ?item wdt:P244 ?lcnaf }
  OPTIONAL { ?item wdt:P213 ?isni }
  OPTIONAL { ?item wdt:P106 ?o . ?o rdfs:label ?occ FILTER(LANG(?occ) = "en") }
  OPTIONAL { ?w wdt:P50|wdt:P98|wdt:P110|wdt:P655 ?item ; rdfs:label ?work
             FILTER(LANG(?work) IN ("en", "fr", "de")) }
  BIND(EXISTS { ?item ?p1 <%(anchor)s> } || EXISTS { <%(anchor)s> ?p2 ?item } AS ?anchored)
}"""

Q_ORG = """
SELECT ?name ?item ?label ?desc ?type ?inception ?place ?viaf ?lcnaf ?isni ?links WHERE {
  VALUES ?name { %(values)s }
  { ?item rdfs:label ?name } UNION { ?item skos:altLabel ?name }
  ?item wikibase:sitelinks ?links .
  FILTER NOT EXISTS { ?item wdt:P31 wd:Q5 }
  ?item wdt:P31 ?t . ?t rdfs:label ?type FILTER(LANG(?type) = "en")
  OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item wdt:P571 ?inception }
  OPTIONAL { ?item wdt:P159|wdt:P131|wdt:P17 ?pl . ?pl rdfs:label ?place FILTER(LANG(?place) = "en") }
  OPTIONAL { ?item wdt:P214 ?viaf }
  OPTIONAL { ?item wdt:P244 ?lcnaf }
  OPTIONAL { ?item wdt:P213 ?isni }
}"""

Q_PLACE = """
SELECT ?name ?item ?label ?desc ?type ?admin ?links WHERE {
  VALUES ?name { %(values)s }
  { ?item rdfs:label ?name } UNION { ?item skos:altLabel ?name }
  ?item wikibase:sitelinks ?links ; wdt:P31 ?t .
  ?t rdfs:label ?type FILTER(LANG(?type) = "en")
  OPTIONAL { ?item rdfs:label ?label FILTER(LANG(?label) = "en") }
  OPTIONAL { ?item schema:description ?desc FILTER(LANG(?desc) = "en") }
  OPTIONAL { ?item (wdt:P131|wdt:P17) ?a1 . OPTIONAL { ?a1 wdt:P131 ?a2 }
             { ?a1 rdfs:label ?admin } UNION { ?a2 rdfs:label ?admin }
             FILTER(LANG(?admin) = "en") }
}"""


def fetch(template, names, **extra):
    """Run a candidate query in batches; group rows into candidates per name."""
    out = {}
    for i in range(0, len(names), BATCH):
        chunk = names[i:i + BATCH]
        rows = sparql(template % dict(values=values_block(chunk), **extra))
        for row in rows:
            cand = out.setdefault(row["name"], {}).setdefault(row["item"], {})
            for k, v in row.items():
                if k not in ("name", "item"):
                    cand.setdefault(k, set()).add(v)
        time.sleep(1)
    return {n: [dict(qid=q.rsplit("/", 1)[-1], **c) for q, c in cs.items()]
            for n, cs in out.items()}


# --------------------------------------------------------------------------- decisions
def first(c, key):
    return sorted(c[key])[0] if c.get(key) else ""


def year(s):
    m = re.match(r"-?(\d{4})", s or "")
    return int(m.group(1)) if m else None


def titles_overlap(collection_titles, wd_titles):
    mine = {norm_key(t) for t in collection_titles if len(norm_key(t)) > 5}
    return sorted(mine & {norm_key(t) for t in wd_titles})


def decide_person(entity, cands, anchor_qid=None):
    """entity: row of entities.csv. cands: candidates for the label and its variants."""
    first_year = int(entity["first_year"]) if entity.get("first_year") else None
    plausible, notes = [], []
    for c in cands:
        if c["qid"] == anchor_qid:
            return "exact", c, {"anchor": True}
        occ_ok = any(PERSON_OCC.search(o) for o in c.get("occ", ()))
        born = year(first(c, "born"))
        dates_ok = born is None or first_year is None or born + 12 <= first_year
        if occ_ok and dates_ok:
            plausible.append(c)
    if not plausible:
        return "none", None, {"candidates": len(cands), "reason": "no plausible candidate"}

    def signals(c):
        overlap = titles_overlap(entity.get("titles", "").split("|"), c.get("work", ()))
        return {
            "dates_known": bool(c.get("born")),
            "authority_id": bool(c.get("viaf") or c.get("lcnaf")),
            "linked_to_burroughs": "true" in c.get("anchored", ()),
            "title_overlap": overlap,
            "candidates": len(cands), "plausible": len(plausible),
        }

    scored = [(c, signals(c)) for c in plausible]
    corroborated = [(c, s) for c, s in scored if s["linked_to_burroughs"] or s["title_overlap"]]
    if len(plausible) > 1:
        if len(corroborated) != 1:
            return "none", None, {"candidates": len(cands), "reason": "ambiguous"}
        c, s = corroborated[0]
    else:
        c, s = scored[0]
    is_corroborated = s["linked_to_burroughs"] or bool(s["title_overlap"])
    if is_corroborated and s["dates_known"] and s["authority_id"]:
        return "exact", c, s
    if is_corroborated or (s["dates_known"] and s["authority_id"]):
        return "close", c, s
    return "none", None, dict(s, reason="uncorroborated")


def decide_org(entity, cands):
    first_year = int(entity["first_year"]) if entity.get("first_year") else None
    places = {norm_key(p.split(",")[0]) for p in entity.get("places", "").split("|") if p}
    plausible = []
    for c in cands:
        if not any(ORG_TYPE.search(t) for t in c.get("type", ())):
            continue
        inc = year(first(c, "inception"))
        if inc and first_year and inc > first_year + 1:
            continue
        plausible.append(c)
    if len(plausible) != 1:
        return "none", None, {"candidates": len(cands), "plausible": len(plausible),
                              "reason": "ambiguous" if plausible else "no plausible candidate"}
    c = plausible[0]
    s = {
        "place_match": sorted(places & {norm_key(p) for p in c.get("place", ())}),
        "inception_known": bool(c.get("inception")),
        "authority_id": bool(c.get("viaf") or c.get("lcnaf") or c.get("isni")),
        "candidates": len(cands), "plausible": 1,
    }
    if s["place_match"] and (s["inception_known"] or s["authority_id"]):
        return "exact", c, s
    if s["place_match"] or s["inception_known"] or s["authority_id"]:
        return "close", c, s
    return "none", None, dict(s, reason="uncorroborated")


def split_place(label):
    parts = [p.strip() for p in label.split(",")]
    qual = QUALIFIERS.get(parts[-1].lower(), parts[-1]) if len(parts) > 1 else ""
    return parts[0], qual


def decide_place(entity, cands):
    city, qual = split_place(entity["label"])
    settle = [c for c in cands if any(SETTLEMENT.search(t) for t in c.get("type", ()))]
    pool = settle or [c for c in cands if any(REGION.search(t) for t in c.get("type", ()))]
    if not pool:
        return "none", None, {"candidates": len(cands), "reason": "no plausible candidate"}
    links = lambda c: max(int(x) for x in c.get("links", {"0"}))
    if qual:
        hits = [c for c in pool if norm_key(qual) in {norm_key(a) for a in c.get("admin", ())}]
        if len(hits) == 1:
            return "exact", hits[0], {"qualifier": qual, "candidates": len(cands)}
        return "none", None, {"qualifier": qual, "matching": len(hits),
                              "reason": "qualifier did not select one candidate"}
    pool.sort(key=links, reverse=True)
    top = links(pool[0])
    runner = links(pool[1]) if len(pool) > 1 else 0
    ratio = top / runner if runner else float("inf")
    s = {"sitelinks": top, "runner_up": runner, "candidates": len(cands)}
    if ratio >= 5:
        return "exact", pool[0], s
    if ratio >= 2:
        return "close", pool[0], s
    return "none", None, dict(s, reason="no dominant candidate")


# --------------------------------------------------------------------------- driver
def run(out_dir):
    out_dir = Path(out_dir)
    entities = []
    for name in ("entities.csv", "entities_evidence.csv"):      # graph entities + agents met in notes
        path = out_dir / "reconciliation" / name
        if path.exists():
            with open(path, encoding="utf-8") as f:
                entities += [r for r in csv.DictReader(f) if r["kind"] != "role"]

    # The anchor is resolved from the dataset's own LCNAF subject, not hard-coded.
    # If it does not resolve to Burroughs the "linked to Burroughs" signal is switched off.
    anchor = sparql(Q_ANCHOR % ANCHOR_LCNAF)
    ok = bool(anchor) and "burroughs" in anchor[0].get("label", "").lower()
    anchor_uri = anchor[0]["item"] if ok else "http://www.wikidata.org/entity/Q0"
    anchor_qid = anchor_uri.rsplit("/", 1)[-1]

    def names_of(e):
        return [e["label"]] + [v for v in e["variants"].split("|") if v]

    by_kind = {k: [e for e in entities if e["kind"] == k] for k in ("person", "publisher", "place")}
    cands = {
        "person": fetch(Q_PERSON, sorted({n for e in by_kind["person"] for n in names_of(e)}),
                        anchor=anchor_uri),
        "publisher": fetch(Q_ORG, sorted({n for e in by_kind["publisher"] for n in names_of(e)})),
        "place": fetch(Q_PLACE, sorted({split_place(e["label"])[0] for e in by_kind["place"]})),
    }

    today = datetime.date.today().isoformat()
    rows = []
    for e in entities:
        if e["kind"] == "place":
            pool = cands["place"].get(split_place(e["label"])[0], [])
            decision, c, sig = decide_place(e, pool)
        else:
            merged = {}
            for n in names_of(e):
                for c in cands[e["kind"]].get(n, []):
                    merged[c["qid"]] = c
            pool = list(merged.values())
            decision, c, sig = (decide_person(e, pool, anchor_qid) if e["kind"] == "person"
                                else decide_org(e, pool))
        rows.append({
            "uri": e["uri"], "kind": e["kind"], "label": e["label"], "decision": decision,
            "qid": c["qid"] if c else "", "wd_label": first(c, "label") if c else "",
            "wd_description": first(c, "desc") if c else "",
            "viaf": first(c, "viaf") if c else "", "lcnaf": first(c, "lcnaf") if c else "",
            "isni": first(c, "isni").replace(" ", "") if c else "",
            "signals": json.dumps(sig, ensure_ascii=False, sort_keys=True), "checked": today,
        })
    with open(out_dir / "reconciliation" / "matches.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for r in rows:
        summary.setdefault(r["kind"], {}).setdefault(r["decision"], 0)
        summary[r["kind"]][r["decision"]] += 1
    return summary


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1]), indent=2))
