"""Model review of the fields split from Anything But Routine 5.0, under a verify-or-drop rule.

The rules in fields.py get the title wrong for about one edition in seven, and leave 197
editions with no imprint. A language model reads each citation and says what the title (and
missing imprint) is; this script then checks every answer against the printed text and keeps
only what is found there, as enrich/verify.py does for item notes.

  python review.py entries WORK_DIR                 write ../abr50_entries.csv (each entry's heading as printed)
  python review.py input WORK_DIR OUT_DIR [SIZE]    write the batches a model is asked to read
  python review.py imprint-input OUT_DIR [SIZE]     write the batches for the imprints the rules did split
  python review.py imprint-review OUT_FILE          write the imprint readings that would change something, for a reviewer
  python review.py verify                           ../review/llm.jsonl (+ llm_imprints.jsonl) -> accepted.jsonl,
                                                    rejected.jsonl, report.json
  python review.py apply                            write the accepted values into ../abr50.ttl

`entries` and `input` need the parse made from the PDF (work/abr50.json, work/units50.json).
`verify` and `apply` need only the files in this directory's parent, so they can be rerun
anywhere. `apply` sets values by edition, so running it twice changes nothing more.

What the model said is an input that code cannot reproduce: ../review/llm.jsonl. A reviewer's
refutations go in ../review/refuted.json and are dropped before anything is applied.

One correction needs no model: `apply` also takes out an author the rules attached to an
entry in sections E to I when the heading that entry repeats does not print that name.
"""
import collections
import csv
import datetime
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIB = HERE.parent
REVIEW = BIB / "review"
DASH = "———"


def clean(text):
    return re.sub(r"\s+", " ", text or "").strip()


def is_periodical(unit):
    """Issues of periodicals are labelled with the whole citation, so there is no title to check."""
    return unit["sec"] == "C" or bool(unit["periodical"])


def has_imprint(unit):
    return bool(unit["place"] and unit["publisher"] and unit["date"]) or bool(unit["periodical"] and unit["year"])


def read_units():
    with open(BIB / "abr50_instances.csv", encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def read_entries():
    with open(BIB / "abr50_entries.csv", encoding="utf-8", newline="") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


# ------------------------------------------------------------------- entries, input
def entries(work):
    parsed = json.load(open(Path(work) / "abr50.json", encoding="utf-8"))
    with open(BIB / "abr50_entries.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "sec", "heading", "lettered"])
        for e in parsed:
            w.writerow([e["id"], e["sec"], clean(e["cite"]), len(e["subs"])])
    return {"entries": len(parsed)}


def tasks():
    """One record per thing a model is asked about. `ask` says which fields are wanted."""
    heads = read_entries()
    out, lettered = [], set()
    for u in read_units():
        head, cite = heads[u["entry"]]["heading"], clean(u["cite"])
        rec = {"id": u["id"], "sec": u["sec"], "level": u["level"], "cite": cite}
        if head != cite:
            rec["head"] = head
        if u["sec"] == "D" and u["ctx_work"]:
            rec["translation_of"] = u["ctx_work"]          # context only: never a source for a title
        if is_periodical(u):
            if has_imprint(u):
                continue
            rec["ask"] = ["periodical", "date"]
        else:
            rec["ask"] = ["title"] + ([] if has_imprint(u) else ["imprint"])
            rec["rule_title"] = u["title"]
            if int(heads[u["entry"]]["lettered"]) and u["level"] != "sub-item":
                lettered.add(u["entry"])
        out.append(rec)
    for entry in sorted(lettered, key=lambda i: (i[0], int(re.match(r"[A-I](\d+)", i).group(1)), i)):
        h = heads[entry]
        out.append({"id": "work:" + entry, "sec": h["sec"], "level": "work", "cite": h["heading"], "ask": ["title"]})
    return out


def imprint_tasks():
    """The editions whose publication statement the rules split, and which no reading has
    yet replaced. The reader is given the citation and nothing the rules made of it, so the
    two readings are independent."""
    done = set()
    if (REVIEW / "accepted.jsonl").exists():
        for line in (REVIEW / "accepted.jsonl").read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if (row["field"] == "imprint" and "changed" not in row) or row["field"] == "drop_rule_imprint":
                done.add(row["id"])                                       # settled in the first pass
    return [{"id": u["id"], "sec": u["sec"], "cite": clean(u["cite"])}
            for u in read_units() if not is_periodical(u) and has_imprint(u) and u["id"] not in done]


def write_imprint_input(out_dir, size=120):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    recs = imprint_tasks()
    names = []
    for n, start in enumerate(range(0, len(recs), size), 1):
        name = f"imprint-{n:02d}.jsonl"
        (out_dir / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs[start:start + size]), encoding="utf-8")
        names.append(name)
    return {"records": len(recs), "batches": len(names)}


def write_input(work, out_dir, size=120):
    entries(work)
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    recs = tasks()
    recs.sort(key=lambda r: (r["sec"], r["level"] == "work", r["id"]))      # a batch stays within a section
    names = []
    for n, start in enumerate(range(0, len(recs), size), 1):
        name = f"batch-{n:02d}.jsonl"
        (out_dir / name).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in recs[start:start + size]), encoding="utf-8")
        names.append(name)
    return {"records": len(recs), "batches": len(names),
            "asked": dict(collections.Counter(a for r in recs for a in r["ask"]))}


# ------------------------------------------------------------------- verify
FOLD = {"“": '"', "”": '"', "„": '"', "«": '"', "»": '"', "‘": "'", "’": "'", "ʹ": "'", "ʼ": "'", "′": "'",
        "–": "-", "—": "-", "−": "-", "‐": "-", "‑": "-", " ": " ", "…": "..."}


def fold(text):
    """Text for comparison, and for each folded character the index it came from.

    A model may give a straight quote for a curly one, or one character for a letter the
    PDF prints as a letter followed by a combining accent. Matching is done on the folded
    text (accents left out), but what is kept is the span of the printed text, so an
    accepted value is always the source's own characters.
    """
    chars, index = [], []
    for i, ch in enumerate(text):
        for c in FOLD.get(ch, unicodedata.normalize("NFKD", ch)):
            if unicodedata.combining(c):
                continue
            c = " " if c.isspace() else c.lower()
            if c == " " and chars and chars[-1] == " ":
                continue
            chars.append(c)
            index.append(i)
    return "".join(chars), index


def locate(value, source, after=0):
    """The first span of source at or after `after` that the value matches, as (start, end, text), or None."""
    want, _ = fold(clean(value))
    want = want.strip()
    have, index = fold(source)
    if not want:
        return None
    at = have.find(want, next((n for n, i in enumerate(index) if i >= after), len(have)))
    if at < 0:
        return None
    start, end = index[at], index[at + len(want) - 1] + 1
    while end < len(source) and unicodedata.combining(source[end]):      # an accent printed after its letter
        end += 1
    return start, end, source[start:end]


def paired(text):
    """Every closing quotation mark has its opening one before it, and none is left open."""
    depth = 0
    for ch in text:
        depth += (ch == "“") - (ch == "”")
        if depth < 0:
            return False
    return depth == 0


def balanced(span, source):
    """A span that leaves quotation marks unpaired, widened to take in the marks that enclose it.

    Asked for a title without its quotation marks, a reader strips the outer pair from
    “One”/“Two.” and leaves One”/“Two, which a reviewer rightly refuted. The printed text
    settles it: if the marks just outside the span pair the ones inside, they belong to it.
    """
    start, end, text = span
    if paired(text):
        return span
    left = start - 1 if start > 0 and source[start - 1] == "“" else start
    tail = re.match(r"[.,]?”", source[end:])
    right = end + tail.end() if tail else end
    wider = source[left:right]
    return (left, right, wider) if paired(wider) else span


YEARISH = re.compile(r"(1[89]|20)\d\d|n\.d\.|\d\d-\??|19--|20--|\dx\?", re.I)
NOT_A_TITLE = re.compile(r"^(———|\{M&M)|^(Translated|Edited|Illustrated|Introduction|Foreword|Preface|Afterword) by\b", re.I)


def check(rec, unit, head):
    """Check one answer against the printed text.

    Returns (fields, dropped). A title is returned as up to two candidate spans, "own" (in
    the edition's citation) and "head" (in the entry heading); which one names the edition
    is decided afterwards, with its siblings in view. Other fields are spans of the citation.
    """
    cite = clean(unit["cite"]) if unit else head
    got, dropped = {}, []
    title = rec.get("title")
    if title:
        spans = {"own": locate(title, cite), "head": locate(title, head) if head != cite else None}
        spans = {"own": spans["own"] and balanced(spans["own"], cite), "head": spans["head"] and balanced(spans["head"], head)}
        if not spans["own"] and not spans["head"]:
            dropped.append(("title", "not found in the citation or the entry heading"))
        for name, span in spans.items():
            if not span:
                continue
            if NOT_A_TITLE.search(span[2]) or len(span[2]) > 300:
                dropped.append(("title", "reads as a statement of responsibility or runs on, not a title"))
            elif name == "own" and rec.get("from") == "head" and span[0] > 0:
                continue                   # said to be the heading's title; the citation only happens to contain it
            else:
                got["title_" + name] = {"value": span[2], "offset": span[0]}
    if rec.get("periodical"):
        span = locate(rec["periodical"], cite)
        if span is None:
            dropped.append(("periodical", "not found in the citation"))
        else:
            got["periodical"] = {"value": span[2], "in": "cite", "offset": span[0]}
    # A publication statement is read in printed order: each place after the publisher
    # before it, and the date after them all. "1993" in a title is then not the date.
    at = got["title_own"]["offset"] + len(got["title_own"]["value"]) if "title_own" in got else 0
    imprint = []
    for pair in rec.get("imprint") or []:
        place = locate(pair.get("place") or "", cite, at)
        publisher = locate(pair.get("publisher") or "", cite, place[1]) if place else None
        if not place or not publisher:
            dropped.append(("imprint", "place then publisher not found in that order in the citation"))
            imprint = None
            break
        imprint.append({"place": place[2], "publisher": publisher[2], "offset": place[0]})
        at = publisher[1]
    if rec.get("date"):
        span = locate(rec["date"], cite, at)
        if span is None:
            dropped.append(("date", "not found in the citation after the title and imprint"))
        elif not YEARISH.search(span[2]):
            dropped.append(("date", "no year in it"))
        else:
            got["date"] = {"value": span[2], "in": "cite", "offset": span[0]}
    if imprint:
        if "date" not in got:
            dropped.append(("imprint", "no verified date to go with it"))
        else:
            got["imprint"] = {"value": imprint}
    # The rules sometimes took part of a title for the imprint ("Cash Cow: The Best of ...").
    # If the imprint they made lies inside the verified title, it is not an imprint.
    if unit and unit["place"] and unit["publisher"] and "title_own" in got:
        made = cite.find(f"{unit['place']}: {unit['publisher']}")
        if 0 <= made < got["title_own"]["offset"] + len(got["title_own"]["value"]):
            got["drop_rule_imprint"] = {"value": f"{unit['place']}: {unit['publisher']}", "in": "cite", "offset": made}
    return got, dropped


def bare(text):
    """A place, publisher or date without the marks a bibliographer puts round it. "[Bussum,
    Netherlands?]" and "Bussum, Netherlands" name the same thing; only that is compared."""
    return re.sub(r"\s+", " ", re.sub(r"[\[\]?]", "", text or "")).strip(" .,;:")


def check_imprint(rec, unit, after=0):
    """Check a reading of a publication statement the rules had also split.

    Returns (fields, dropped). The statement is found in printed order after the edition's
    own title: each place, then a colon, then its publisher, and the date after them all.
    `changed` says whether it differs from what the rules made, brackets and question marks
    aside. A reading that fails any check is dropped and the rule-made statement stays,
    unverified.
    """
    cite = clean(unit["cite"])
    pairs, at = [], after
    for pair in rec.get("imprint") or []:
        if not pair.get("publisher"):
            return {}, [("imprint", "no publisher given")]
        # A place name may also stand in the title ("Tangier: City of the Dream. London: …"),
        # so each printing of it is tried until one is followed by a colon and the publisher.
        place = publisher = None
        seek, found_any = at, False
        while True:
            place = locate(pair.get("place") or "", cite, seek)
            if not place:
                break
            found_any = True
            publisher = locate(pair.get("publisher") or "", cite, place[1])
            if publisher and re.fullmatch(r"[\]\?\s]*:\s*\[?", cite[place[1]:publisher[0]]):
                break
            seek, publisher = place[0] + 1, None
        if not place or not publisher:
            return {}, [("imprint", "the place and the publisher are not printed as place: publisher" if found_any
                         else "place not found in the citation")]
        pairs.append({"place": place[2], "publisher": publisher[2], "offset": place[0]})
        at = publisher[1]
        # The reader stops at a semicolon. What follows it is a distributor or manufacturer,
        # which is not a publisher, or further publishers at the same place, which are.
        while True:
            more = re.match(r";\s*([^;,]+?)(?=[;,])", cite[at:])
            if not more or re.match(r"(?:manufactured|distributed|distribution|printed)\b", more.group(1), re.I):
                break
            pairs.append({"place": place[2], "publisher": more.group(1), "offset": place[0]})
            at += more.end()
    if not pairs:
        return {}, [("imprint", "no publication statement given")]
    date = locate(rec.get("date") or "", cite, at)
    if date is None or not YEARISH.search(date[2]):
        return {}, [("imprint", "no date found in the citation after the publisher")]
    # "1966, ©1959": the first is when this edition was published, which is what the
    # statement records; the copyright date stays in the citation.
    core = re.sub(r"\s*\[or\b.*$", "", date[2])                 # "©2003 [or ©2005?]": the bibliographer's doubt
    core = re.split(r",\s*(?:©|\(p\))", core, maxsplit=1)[0]
    if core.strip():
        date = (date[0], date[0] + len(core), core)
    # Two publishers are two statements, so a rule-made one that runs them together is changed.
    same = len(pairs) == 1 and bare(pairs[0]["place"]) == bare(unit["place"]) \
        and bare(pairs[0]["publisher"]) == bare(unit["publisher"]) and bare(date[2]) == bare(unit["date"])
    got = {"imprint": {"value": pairs, "changed": not same},
           "date": {"value": date[2], "in": "cite", "offset": date[0]}}
    if not same:
        got["imprint"]["rule"] = {"place": unit["place"], "publisher": unit["publisher"], "date": unit["date"]}
        got["replace_rule_imprint"] = {"value": f"{unit['place']}: {unit['publisher']}, {unit['date']}"}
    return got, []


def unstated(unit, head, title_end):
    """What to make of a rule-made imprint when the reader finds no statement in the citation.

    Returns (outcome, row). The rules gave "[n.p.]" where the citation prints "[N.p., 1968?]":
    that is no place and no publisher, and it stands. A lettered item under a heading that
    prints the statement was given the heading's: that stands if it is printed there after
    the title. If what the rules took is inside the title, it was never an imprint.
    """
    cite = clean(unit["cite"])
    absent = {"n.p", "s.n", "np", "sn"}
    if bare(unit["place"]).lower() in absent and bare(unit["publisher"]).lower() in absent:
        return ("confirmed: neither place nor publisher is printed", None) if re.search(r"\bN\.p\.", cite, re.I) \
            else ("left as the rules had it: no publication statement given", None)
    place = locate(bare(unit["place"]), head)
    publisher = locate(bare(unit["publisher"]), head, place[1]) if place else None
    if place and publisher and re.fullmatch(r"[\]\?.\s]*:\s*\[?", head[place[1]:publisher[0]]):
        if place[0] < title_end:
            return "removed: what the rules took for an imprint is in the entry's title", \
                {"value": f"{unit['place']}: {unit['publisher']}, {unit['date']}"}
        return "confirmed: printed in the entry heading, which the item sits under", None
    return "left as the rules had it: no publication statement given", None


def imprint_said(row):
    """An imprint as one line, for a reviewer to quote and for a refutation to name."""
    return "; ".join(f"{p['place']}: {p['publisher']}" for p in row["value"])


def resolve_titles(units, heads, checked):
    """Decide each edition's title from the verified spans. Returns {id: (span, where)} and notes.

    The bibliography prints a title once and then a dash: "———." repeats the title printed
    just before it, which is the entry heading or an earlier edition's own variant title
    (A1f "Junky." is followed by A1g "———."). So the editions of an entry are read in
    printed order. `where` is "cite", "head", or the id of the edition whose citation prints it.
    """
    titles, notes = {}, collections.Counter()
    by_entry = collections.defaultdict(list)
    for u in units:
        by_entry[u["entry"]].append(u)
    for entry, members in by_entry.items():
        lettered = int(heads[entry]["lettered"]) > 0
        head = checked.get("work:" + entry, {}).get("title_own")        # the heading read as a work
        if head:
            titles["work:" + entry] = (head, "cite")
        current = None                                                  # the variant title last printed
        for u in members:
            if is_periodical(u):
                continue
            got = checked.get(u["id"], {})
            own, in_head = got.get("title_own"), got.get("title_head")
            sequenced = lettered and u["level"] == "edition"
            if not sequenced:
                if own:
                    titles[u["id"]] = (own, "cite")
                elif in_head:
                    titles[u["id"]] = (in_head, "head")
                continue
            dash = clean(u["cite"]).startswith(DASH)
            if own:
                titles[u["id"]] = (own, "cite")
                if not own["value"].startswith("["):                    # "[Promotional Postcard]" names that
                    current = (own, u["id"])                            # item only; a dash after it is the entry
            elif dash and current:
                titles[u["id"]] = (current[0], current[1])
                notes["dash editions given the preceding edition's title"] += 1
            elif current is None and (head or in_head):
                titles[u["id"]] = (head or in_head, "head")
            elif current is not None:
                notes["left as the rules had it: no title of its own after a variant title"] += 1
            else:
                notes["left as the rules had it: the entry heading's title was not verified"] += 1
    return titles, notes


def write_imprint_review(out_file):
    """The readings that would change a rule-made imprint, each with the citation, for a reviewer."""
    by_id = {u["id"]: u for u in read_units()}
    rows = [json.loads(line) for line in (REVIEW / "accepted.jsonl").read_text(encoding="utf-8").splitlines()]
    dates = {r["id"]: r["value"] for r in rows if r["field"] == "date"}
    out = []
    for r in rows:
        if r["field"] == "imprint" and r.get("changed"):
            out.append({"id": r["id"], "cite": clean(by_id[r["id"]]["cite"]),
                        "rule": r["rule"], "proposed": {"imprint": imprint_said(r), "date": dates.get(r["id"])}})
        elif r["field"] == "remove_rule_imprint":
            u = by_id[r["id"]]
            out.append({"id": r["id"], "cite": clean(u["cite"]), "head": read_entries()[u["entry"]]["heading"],
                        "rule": {"place": u["place"], "publisher": u["publisher"], "date": u["date"]},
                        "proposed": {"imprint": None, "date": None}})
    Path(out_file).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out), encoding="utf-8")
    return {"proposals": len(out)}


def repeated_headings(heads):
    """For each entry, the heading that prints its author. Returns {id: heading}.

    Sections E to I are arranged by author, and an entry whose author is the one before it
    is headed "———." So an entry's author is printed in its own heading or, for a dash, in
    the nearest heading before it in the section that is not itself a dash. The rules
    carried a name forward only when it was written surname first, so a run of dashes
    under "Various Artists." or "Takis." was given the last such name before it (E83 to
    E128 were all Tony Trischka's). Entries are read in printed order, which is the order
    of abr50_entries.csv.
    """
    out, last, section = {}, None, None
    for ident, head in heads.items():
        if head["sec"] != section:
            section, last = head["sec"], None
        if head["heading"].startswith(DASH):
            out[ident] = last or ""
        else:
            out[ident] = last = head["heading"]
    return out


def author_is_printed(label, heading):
    """Whether the heading that an entry repeats opens with this author statement."""
    return bool(label) and clean(heading).startswith(clean(label))


def verify():
    units = read_units()
    by_id = {u["id"]: u for u in units}
    heads = read_entries()
    # "id/field" -> what was said and why a reviewer refuted it. A refutation is of that value:
    # if a later reading gives a different one, it is judged afresh.
    refuted = json.loads((REVIEW / "refuted.json").read_text(encoding="utf-8")) \
        if (REVIEW / "refuted.json").exists() else {}
    accepted, rejected, checked = [], [], {}
    stats = collections.Counter()
    for n, line in enumerate((REVIEW / "llm.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
            key = rec["id"]
        except (ValueError, KeyError, TypeError):
            rejected.append({"line": n, "reason": "not a JSON record with an id"})
            continue
        work = key.startswith("work:")
        unit = None if work else by_id.get(key)
        entry = key[5:] if work else (unit["entry"] if unit else None)
        if entry not in heads or key in checked:
            rejected.append({"id": key, "reason": "unknown or repeated id"})
            continue
        checked[key], dropped = check(rec, unit, heads[entry]["heading"])
        for field, why in dropped:
            rejected.append({"id": key, "field": field, "said": rec.get(field), "reason": why})
            stats["dropped: " + why] += 1

    def keep(row):
        against = refuted.get(f"{row['id']}/{row['field']}")
        if against and against["said"] == row.get("value"):
            rejected.append({"id": row["id"], "field": row["field"], "said": row.get("value"),
                             "reason": "refuted in review: " + against["reason"]})
            stats["dropped: refuted in review"] += 1
        else:
            accepted.append(row)
            stats["accepted " + row["field"]] += 1

    titles, notes = resolve_titles(units, heads, checked)

    # ---- the imprints the rules did split, read a second time without the rules' answer
    imprint_notes = collections.Counter()
    seen = set()
    if (REVIEW / "llm_imprints.jsonl").exists():
        for line in (REVIEW / "llm_imprints.jsonl").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            unit = by_id.get(rec.get("id"))
            if not unit or rec["id"] in seen or is_periodical(unit) or not has_imprint(unit) \
                    or {"imprint", "drop_rule_imprint"} & set(checked.get(rec["id"], {})):
                rejected.append({"id": rec.get("id"), "field": "imprint",
                                 "reason": "not an edition whose imprint is under review"})
                continue
            seen.add(rec["id"])
            own = titles.get(rec["id"])
            after = own[0]["offset"] + len(own[0]["value"]) if own and own[1] == "cite" else 0
            got, dropped = check_imprint(rec, unit, after)
            for field, why in dropped:
                if why in ("no publication statement given", "no publisher given"):
                    head = heads[unit["entry"]]["heading"]
                    in_head = titles.get("work:" + unit["entry"])
                    outcome, row = unstated(unit, head, in_head[0]["offset"] + len(in_head[0]["value"]) if in_head else 0)
                    imprint_notes[outcome] += 1
                    if row:
                        checked.setdefault(rec["id"], {})["remove_rule_imprint"] = row
                    if outcome.startswith("left"):
                        rejected.append({"id": rec["id"], "field": field, "said": rec.get("imprint"), "reason": why})
                    continue
                rejected.append({"id": rec["id"], "field": field, "said": rec.get("imprint"), "reason": why})
                imprint_notes["left as the rules had it: " + why] += 1
            if got:
                against = refuted.get(f"{rec['id']}/imprint")
                if got["imprint"]["changed"] and against and against["said"] == imprint_said(got["imprint"]):
                    rejected.append({"id": rec["id"], "field": "imprint", "said": imprint_said(got["imprint"]),
                                     "reason": "refuted in review: " + against["reason"]})
                    imprint_notes["left as the rules had it: refuted in review"] += 1
                    continue
                imprint_notes["changed" if got["imprint"]["changed"] else "confirmed"] += 1
                checked.setdefault(rec["id"], {}).update(got)
        for u in units:
            if not is_periodical(u) and has_imprint(u) and u["id"] not in seen \
                    and not {"imprint", "drop_rule_imprint"} & set(checked.get(u["id"], {})):
                imprint_notes["left as the rules had it: not read"] += 1

    for key, (span, where) in titles.items():
        work = key.startswith("work:")
        sec = heads[key[5:] if work else by_id[key]["entry"]]["sec"]
        row = {"id": key, "field": "title", "sec": sec, "value": span["value"], "in": where, "offset": span["offset"]}
        if not work:
            row["rule"] = by_id[key]["title"]
            row["changed"] = clean(by_id[key]["title"]) != span["value"]
        keep(row)
    for key, got in checked.items():
        sec = heads[key[5:] if key.startswith("work:") else by_id[key]["entry"]]["sec"]
        for field in ("periodical", "date", "imprint", "drop_rule_imprint", "replace_rule_imprint", "remove_rule_imprint"):
            if field in got:
                keep(dict({"id": key, "field": field, "sec": sec}, **got[field]))
    order = {u["id"]: n for n, u in enumerate(units)}
    accepted.sort(key=lambda r: (order.get(r["id"], len(order)), r["id"], r["field"]))

    asked = {t["id"]: t for t in tasks()}
    changed = [a for a in accepted if a["field"] == "title" and a.get("changed")]
    report = {
        "date": datetime.date.today().isoformat(),
        "asked": len(asked), "answered": len(checked), "not_answered": sorted(set(asked) - set(checked)),
        "counts": dict(sorted(stats.items())),
        "sequence": dict(sorted(notes.items())),
        "edition_titles_confirmed": sum(1 for a in accepted if a["field"] == "title" and a.get("changed") is False),
        "edition_titles_changed": len(changed),
        "edition_titles_changed_by_section": dict(sorted(collections.Counter(a["sec"] for a in changed).items())),
        "imprints_the_rules_split": dict(sorted(imprint_notes.items())),
        "title_taken_from": dict(collections.Counter(
            a["in"] if a["in"] in ("cite", "head") else "an earlier edition" for a in accepted if a["field"] == "title")),
    }
    for name, rows in (("accepted.jsonl", accepted), ("rejected.jsonl", rejected)):
        (REVIEW / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    (REVIEW / "report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    command, args = (sys.argv[1] if len(sys.argv) > 1 else ""), sys.argv[2:]
    if command == "entries":
        print(json.dumps(entries(*args)))
    elif command == "input":
        print(json.dumps(write_input(args[0], args[1], *(int(a) for a in args[2:]))))
    elif command == "imprint-input":
        print(json.dumps(write_imprint_input(args[0], *(int(a) for a in args[1:]))))
    elif command == "imprint-review":
        print(json.dumps(write_imprint_review(args[0])))
    elif command == "verify":
        print(json.dumps(verify(), indent=1, ensure_ascii=False))
    elif command == "apply":
        from review_apply import apply
        print(json.dumps(apply(), indent=1, ensure_ascii=False))
    else:
        sys.exit(__doc__)
