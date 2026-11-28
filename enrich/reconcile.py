"""Step 1b. Reconcile agents and places against Wikidata. Needs network access.

Reads  reconciliation/entities.csv, entities_evidence.csv
Writes reconciliation/matches.csv   one row per entity: decision, QID, signals

The entities met only in the bibliography are a second run over the same code
(`run(out_dir, "abr50")`): entities_abr50.csv in, matches_abr50.csv out, with its own log
and candidate file, so reconciling one set never rewrites the other's decisions.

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
import logging
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from .common import norm_key

WDQS = "https://query.wikidata.org/sparql"
UA = "wsb-collection-enrich/0.1 (https://github.com/bradleypallen/wsb-collection)"
ANCHOR_LCNAF = "n79026862"      # William S. Burroughs, from the dataset's dcterms:subject
LANGS = ("en", "fr", "de", "nl", "it")
NAME_BATCH = 20                 # names per candidate query (each is tried in every language)
ITEM_BATCH = 100                # candidate items per detail query
TIMEOUT = 90                    # seconds; the service's own limit is 60
MAX_BYTES = 50_000_000          # no legitimate batch comes near this
PAUSE = 1                       # seconds between queries

log = logging.getLogger("enrich.reconcile")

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
class QueryFailed(Exception):
    """The service could not answer this query; a smaller batch might succeed."""


def sparql(query, label="query", retries=4):
    """POST one query. Every attempt is logged with its row count, size and duration."""
    data = urllib.parse.urlencode({"query": query}).encode()
    req = urllib.request.Request(WDQS, data=data, headers={
        "User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(1, retries + 1):
        started = time.time()
        wait = 5 * attempt
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                body = r.read(MAX_BYTES + 1)
            if len(body) > MAX_BYTES:
                # A result this large is a runaway join, not an answer. Never retry it as is.
                raise QueryFailed(f"{label}: response larger than {MAX_BYTES} bytes")
            try:
                rows = json.loads(body)["results"]["bindings"]
            except (ValueError, KeyError):
                # The service streams results and cuts the body off when it hits its time limit.
                raise QueryFailed(f"{label}: truncated response ({len(body)} bytes)")
            log.info("%s: %d rows, %d bytes, %.1fs", label, len(rows), len(body), time.time() - started)
            return [{k: v["value"] for k, v in row.items()} for row in rows]
        except QueryFailed as e:
            log.warning("%s after %.1fs", e, time.time() - started)
            raise
        except urllib.error.HTTPError as e:
            detail = e.read(2000).decode("utf-8", "replace")
            log.warning("%s: HTTP %s on attempt %d after %.1fs: %s", label, e.code, attempt,
                        time.time() - started, detail[:300].replace("\n", " "))
            if e.code == 400:                        # malformed query: a bug here, not a transient
                raise RuntimeError(f"{label}: the service rejected the query: {detail[:500]}") from e
            if "TimeoutException" in detail:         # too much work for one query
                raise QueryFailed(f"{label}: query timed out on the service") from e
            if e.code == 429 and e.headers.get("Retry-After", "").isdigit():
                wait = min(int(e.headers["Retry-After"]) + 1, 120)
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            log.warning("%s: %s on attempt %d after %.1fs", label, e, attempt, time.time() - started)
        if attempt < retries:
            time.sleep(wait)
    raise QueryFailed(f"{label}: no answer after {retries} attempts")


def name_values(names):
    lits = []
    for n in names:
        esc = n.replace("\\", "\\\\").replace('"', '\\"')
        lits += [f'"{esc}"@{lang}' for lang in LANGS]
    return " ".join(lits)


def item_values(uris):
    return " ".join("wd:" + u.rsplit("/", 1)[-1] for u in uris)


Q_ANCHOR = ('SELECT ?item ?label WHERE { ?item wdt:P244 "%s" ; rdfs:label ?label '
            'FILTER(LANG(?label) = "en") } LIMIT 1')

# Candidates are found in two steps. Step A only resolves names to items. Step B reads
# each candidate's properties as one (item, key, value) row per value. Asking for
# everything in one row per candidate multiplies every multi-valued property by every
# other, and one unbound variable in such a query matched every label in Wikidata.
A_PERSON = """
SELECT DISTINCT ?name ?item WHERE {
  VALUES ?name { %(values)s }
  ?item rdfs:label|skos:altLabel ?name ; wdt:P31 wd:Q5 .
}"""

A_ORG = """
SELECT DISTINCT ?name ?item WHERE {
  VALUES ?name { %(values)s }
  ?item rdfs:label|skos:altLabel ?name .
  FILTER EXISTS { ?item wdt:P31 [] }
  FILTER NOT EXISTS { ?item wdt:P31 wd:Q5 }
}"""

A_PLACE = """
SELECT DISTINCT ?name ?item WHERE {
  VALUES ?name { %(values)s }
  ?item rdfs:label|skos:altLabel ?name .
  FILTER EXISTS { ?item wdt:P31 [] }
}"""

B_COMMON = """
  { ?item wikibase:sitelinks ?v BIND("links" AS ?k) }
  UNION { ?item rdfs:label ?v FILTER(LANG(?v) = "en") BIND("label" AS ?k) }
  UNION { ?item schema:description ?v FILTER(LANG(?v) = "en") BIND("desc" AS ?k) }"""

B_AUTHORITY = """
  UNION { ?item wdt:P214 ?v BIND("viaf" AS ?k) }
  UNION { ?item wdt:P244 ?v BIND("lcnaf" AS ?k) }
  UNION { ?item wdt:P213 ?v BIND("isni" AS ?k) }"""

B_PERSON = """
SELECT ?item ?k ?v WHERE {
  VALUES ?item { %(values)s }""" + B_COMMON + B_AUTHORITY + """
  UNION { ?item wdt:P569 ?v BIND("born" AS ?k) }
  UNION { ?item wdt:P570 ?v BIND("died" AS ?k) }
  UNION { ?item wdt:P106 ?o . ?o rdfs:label ?v FILTER(LANG(?v) = "en") BIND("occ" AS ?k) }
  UNION { ?w wdt:P50|wdt:P98|wdt:P110|wdt:P655 ?item ; rdfs:label ?v
          FILTER(LANG(?v) IN ("en", "fr", "de")) BIND("work" AS ?k) }
  UNION { ?item ?p1 <%(anchor)s> BIND("anchored" AS ?k) BIND("true" AS ?v) }
  UNION { <%(anchor)s> ?p2 ?item BIND("anchored" AS ?k) BIND("true" AS ?v) }
}"""

B_ORG = """
SELECT ?item ?k ?v WHERE {
  VALUES ?item { %(values)s }""" + B_COMMON + B_AUTHORITY + """
  UNION { ?item wdt:P31 ?t . ?t rdfs:label ?v FILTER(LANG(?v) = "en") BIND("type" AS ?k) }
  UNION { ?item wdt:P571 ?v BIND("inception" AS ?k) }
  UNION { ?item wdt:P159|wdt:P131|wdt:P17 ?pl . ?pl rdfs:label ?v
          FILTER(LANG(?v) = "en") BIND("place" AS ?k) }
}"""

B_PLACE = """
SELECT ?item ?k ?v WHERE {
  VALUES ?item { %(values)s }""" + B_COMMON + """
  UNION { ?item wdt:P31 ?t . ?t rdfs:label ?v FILTER(LANG(?v) = "en") BIND("type" AS ?k) }
  UNION { ?item wdt:P131|wdt:P17 ?a1 . ?a1 rdfs:label ?v
          FILTER(LANG(?v) = "en") BIND("admin" AS ?k) }
  UNION { ?item wdt:P131|wdt:P17 ?a1 . ?a1 wdt:P131 ?a2 . ?a2 rdfs:label ?v
          FILTER(LANG(?v) = "en") BIND("admin" AS ?k) }
}"""

QUERIES = {"person": (A_PERSON, B_PERSON), "publisher": (A_ORG, B_ORG), "place": (A_PLACE, B_PLACE)}


def batches(template, values, fmt, size, label, **extra):
    """Run a query over values in batches. A batch the service cannot answer is halved
    until it can; values that fail even alone are returned so the caller can refuse to
    decide on incomplete data."""
    rows, failed = [], []
    queue = [values[i:i + size] for i in range(0, len(values), size)]
    while queue:
        chunk = queue.pop(0)
        try:
            rows += sparql(template % dict(values=fmt(chunk), **extra), f"{label} [{len(chunk)}]")
        except QueryFailed:
            if len(chunk) > 1:
                mid = len(chunk) // 2
                queue[:0] = [chunk[:mid], chunk[mid:]]
            else:
                log.error("%s: giving up on %s", label, chunk[0])
                failed.append(chunk[0])
        time.sleep(PAUSE)
    return rows, failed


def fetch(kind, names, **extra):
    """Candidates per name, plus the names whose lookup was incomplete."""
    q_names, q_details = QUERIES[kind]
    found, failed_names = batches(q_names, names, name_values, NAME_BATCH, f"{kind} names")
    items_of = {}
    for row in found:
        items_of.setdefault(row["name"], set()).add(row["item"])
    items = sorted({i for s in items_of.values() for i in s})
    details, failed_items = batches(q_details, items, item_values, ITEM_BATCH, f"{kind} details", **extra)
    props = {i: {} for i in items}
    for row in details:
        props[row["item"]].setdefault(row["k"], set()).add(row["v"])
    incomplete = set(failed_names) | {n for n, s in items_of.items() if s & set(failed_items)}
    cands = {n: [dict(qid=i.rsplit("/", 1)[-1], **props[i]) for i in sorted(s)]
             for n, s in items_of.items()}
    log.info("%s: %d names, %d with candidates, %d candidate items, %d incomplete",
             kind, len(names), len(cands), len(items), len(incomplete))
    return cands, incomplete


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


MIN_UNQUALIFIED = 20            # sitelinks: a place printed with no qualifier is a well-known one


def decide_place(entity, cands):
    city, qual = split_place(entity["label"])
    links = lambda c: max(int(x) for x in c.get("links", {"0"}))
    settle = [c for c in cands if any(SETTLEMENT.search(t) for t in c.get("type", ()))]
    regions = [c for c in cands if any(REGION.search(t) for t in c.get("type", ()))]
    pool = settle or regions
    # "Germany" is the country, not Germany Township: a region far better known than any
    # settlement of the name is what an unqualified name means.
    if settle and regions and not qual and max(map(links, regions)) >= 5 * max(map(links, settle)):
        pool = regions
    if not pool:
        return "none", None, {"candidates": len(cands), "reason": "no plausible candidate"}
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
    if ratio >= 5 and top >= MIN_UNQUALIFIED:
        return "exact", pool[0], s
    if ratio >= 2:                  # including a lone candidate too obscure to be sure of
        return "close", pool[0], s
    return "none", None, dict(s, reason="no dominant candidate")


# --------------------------------------------------------------------------- driver
# What each run reads and writes. Names are relative to reconciliation/ and build/.
SCOPES = {
    "collection": {"tables": ("entities.csv", "entities_evidence.csv"), "matches": "matches.csv",
                   "log": "reconcile.log", "candidates": "reconcile_candidates.json"},
    "abr50": {"tables": ("entities_abr50.csv",), "matches": "matches_abr50.csv",
              "log": "reconcile_abr50.log", "candidates": "reconcile_abr50_candidates.json"},
}


def start_log(out_dir, name="reconcile.log"):
    """Keep a record of the run under build/ (one line per query) for later analysis."""
    path = Path(out_dir) / "build" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, mode="w", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    log.addHandler(handler)
    log.setLevel(logging.INFO)
    return handler


def run(out_dir, scope="collection"):
    out_dir = Path(out_dir)
    handler = start_log(out_dir, SCOPES[scope]["log"])
    try:
        return _run(out_dir, SCOPES[scope])
    finally:
        log.removeHandler(handler)
        handler.close()


def _run(out_dir, files):
    entities = []
    for name in files["tables"]:                                # graph entities + agents met in notes
        path = out_dir / "reconciliation" / name
        if path.exists():
            with open(path, encoding="utf-8") as f:
                entities += [r for r in csv.DictReader(f) if r["kind"] != "role"]
    log.info("reconciling %d entities against %s", len(entities), WDQS)

    # The anchor is resolved from the dataset's own LCNAF subject, not hard-coded.
    # If it does not resolve to Burroughs the "linked to Burroughs" signal is switched off.
    try:
        anchor = sparql(Q_ANCHOR % ANCHOR_LCNAF, "anchor")
    except QueryFailed:
        anchor = []
    ok = bool(anchor) and "burroughs" in anchor[0].get("label", "").lower()
    anchor_uri = anchor[0]["item"] if ok else "http://www.wikidata.org/entity/Q0"
    anchor_qid = anchor_uri.rsplit("/", 1)[-1]
    log.info("anchor: %s", anchor_uri if ok else "not resolved; the linked-to-Burroughs signal is off")

    # Collection conventions ("Burroughs" means William S. Burroughs) apply to the names
    # looked up, as they do in verify.py. Without them a bare surname is matched against
    # every namesake in Wikidata.
    aliases = {}
    path = out_dir / "extractions" / "aliases.csv"
    if path.exists():
        with open(path, encoding="utf-8") as f:
            aliases = {r["as_written"]: r["name"] for r in csv.DictReader(f)}

    def names_of(e):
        if e["kind"] == "place":
            return [split_place(e["label"])[0]]
        names = [e["label"]] + [v for v in e["variants"].split("|") if v]
        if e["kind"] == "person":
            names = [aliases.get(n, n) for n in names]
        return names

    cands, incomplete = {}, {}
    for kind in ("person", "publisher", "place"):
        names = sorted({n for e in entities if e["kind"] == kind for n in names_of(e)})
        extra = {"anchor": anchor_uri} if kind == "person" else {}
        cands[kind], incomplete[kind] = fetch(kind, names, **extra)

    with open(out_dir / "build" / files["candidates"], "w", encoding="utf-8") as f:
        json.dump(cands, f, ensure_ascii=False, indent=1, sort_keys=True,
                  default=lambda v: sorted(v) if isinstance(v, (set, frozenset)) else str(v))

    decide = {"person": lambda e, pool: decide_person(e, pool, anchor_qid),
              "publisher": decide_org, "place": decide_place}
    today = datetime.date.today().isoformat()
    rows = []
    for e in entities:
        merged = {}
        for n in names_of(e):
            for c in cands[e["kind"]].get(n, []):
                merged[c["qid"]] = c
        pool = list(merged.values())
        if incomplete[e["kind"]] & set(names_of(e)):
            # Deciding on a partial candidate list could make an ambiguous name look unique.
            decision, c, sig = "none", None, {"candidates": len(pool), "reason": "lookup failed"}
        else:
            decision, c, sig = decide[e["kind"]](e, pool)
        log.info("%s %s -> %s %s %s", e["kind"], e["label"], decision, c["qid"] if c else "-",
                 json.dumps(sig, ensure_ascii=False, sort_keys=True))
        rows.append({
            "uri": e["uri"], "kind": e["kind"], "label": e["label"], "decision": decision,
            "qid": c["qid"] if c else "", "wd_label": first(c, "label") if c else "",
            "wd_description": first(c, "desc") if c else "",
            "viaf": first(c, "viaf") if c else "", "lcnaf": first(c, "lcnaf") if c else "",
            "isni": first(c, "isni").replace(" ", "") if c else "",
            "signals": json.dumps(sig, ensure_ascii=False, sort_keys=True), "checked": today,
        })
    with open(out_dir / "reconciliation" / files["matches"], "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = {}
    for r in rows:
        summary.setdefault(r["kind"], {}).setdefault(r["decision"], 0)
        summary[r["kind"]][r["decision"]] += 1
    summary["lookups_failed"] = sum(len(v) for v in incomplete.values())
    summary["anchor_resolved"] = ok
    log.info("summary: %s", json.dumps(summary, sort_keys=True))
    return summary


if __name__ == "__main__":
    print(json.dumps(run(sys.argv[1], *sys.argv[2:3]), indent=2))
