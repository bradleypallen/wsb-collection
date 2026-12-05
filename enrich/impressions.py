"""Step 1f. Impressions, issues, states and variants: what the bibliography's notes tell apart
within an edition, and the copies whose own notes say which they are.

Reads   bibliography/abr50.ttl                 the notes on each edition (never modified)
        extractions/impressions_llm.jsonl      readings of notes the rules do not read (optional)
        extractions/impressions_refuted.json   readings a reviewer struck out (optional)
        data.ttl                               each copy's note, date and edition
Writes  impressions.ttl                        the impressions, issues, states and variants, and
                                               which copies are of which
        extractions/impressions.jsonl          every one kept, with the passage it came from
        extractions/impressions_rejected.jsonl what was read and dropped, and notes that name a
                                               printing, state, issue or variant and yielded nothing
        extractions/impressions_assignments.csv  every copy whose note names one, tied or not, and why

The terms are the bibliographer's, and the vocabulary cites a source for each (vocab.ttl):

  impression  all the copies of an edition printed at one time; a "printing"
  issue       a group of published copies planned as a distinct publishing unit
  state       a copy or copies of a sheet or casing that differ in a way the publisher does not
              call attention to
  variant     a copy or copies that differ, where what the difference amounts to is not settled
  point       the peculiarity whose presence or absence tells such copies apart

Which of these a thing is follows the word the note uses, and nothing here re-judges it: "1st
state" is a state, "2nd printing" and "Reprinted in 1970" are impressions, "Reissued in 1974" is an
issue. Where the bibliography itself hedges the word ("issues" in quotation marks, "so-called"),
or says "variant", the thing is a variant. An order is recorded only where the note gives a number;
the order in which a note lists two things is not an order.

Precision over recall. A few plain forms are read by rule, the rest of the notes that name such a
thing are logged as not read, and a reading stands only on a passage that is in the note at its
offset and contains its number, date and point. A copy is tied only when its own note names a
printing or a state and exactly one of its edition answers to that.
"""
import collections
import csv
import datetime
import json
import re
import sys
from pathlib import Path

from rdflib import BNode, Literal, RDF, RDFS, XSD

from .common import BF, BIBLIOGRAPHY_50, DCT, PROV, WSBD, WSBV, load, new_graph, slugify, write
from .extract import load_items

SOURCE = "bibliography/abr50.ttl"
WORDS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6}
ORDINAL = r"(\d{1,2})(?:st|nd|rd|th)"
CITATION = r"(?:\s*\[[^\]]+\])?"                  # "[Shoaf 1]", "[M&M]": where the bibliography had it from
CLASS = {"impression": "Impression", "issue": "Issue", "state": "State", "variant": "Variant"}
# The word a passage must use for a reading of that level to stand on it.
NAMES = {"impression": r"printing|reprint|impression", "issue": r"issue", "state": r"\bstates?\b",
         "variant": r"variant|variation"}
# A note worth logging when nothing is read from it. "Issue" alone is not enough: section C is
# full of periodical issues.
MENTIONS = re.compile(r"\bprintings?\b|^Reprinted|^Reissued|\b(?:1st|2nd|first|second|later|two) (?:states?|issues?)\b"
                      r"|“(?:(?:first|second) )?issues?|\bvariants?\b|\bvariations\b|\breprint", re.I)
ELSEWHERE = re.compile(r"\b[Rr]eprint(?:ed|s)? (?:of|from|here)\b|\breprinted here\b")
# The bibliography putting the trade's word at arm's length.
HEDGE = re.compile(r"so-called “[^”]*\b(issue|state)|“(?:(?:first|second|1st|2nd) )?(issue|state)s?:?”", re.I)


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def trim(note, start, end):
    """The passage between two offsets without the punctuation that frames it: (text, start)."""
    text = note[start:end]
    lead = len(text) - len(text.lstrip(" :,;—"))
    text = text.strip(" :,;—")
    if text.endswith(".") and not re.search(r"(?:^|[ .])[A-Z]\.$", text):      # keep "N.Y."
        text = text[:-1]
    return text, start + lead


def reading(note, level, start, end, number=None, date=None, point=None, designation=None):
    return {"level": level, "ordinal": number, "date": date, "designation": designation,
            "point": point or None, "quote": note[start:end], "offset": start}


def read_reprints(note):
    """"Reprinted in 1970 and 1973 (the latter with a different cover)." One reading per year.

    The whole note has to be a list of years, or nothing is read. What stands in parentheses
    after a year belongs to that year; "with different covers" belongs to the years of its clause.
    A year printed more than once ("1965 (3 times: …)") is reported, not read.
    """
    lead = re.match(r"Reprinted(?: \(by [^)]+\))?,? (?:in )?", note)
    if not lead:
        return [], []
    pos, items, clause = lead.end(), [], 0
    while True:
        year = re.compile(r"\d{4}\b").match(note, pos)
        if not year:
            return [], []
        item = {"year": year.group(), "clause": clause, "point": None, "times": False}
        pos = year.end()
        tail = re.compile(r" (with different covers?)").match(note, pos)
        if tail:
            pos = tail.end()
            for other in items + [item] if tail.group(1).endswith("s") else [item]:
                if other["clause"] == clause:
                    other["point"] = tail.group(1)
        aside = re.compile(r" \(([^)]*)\)").match(note, pos)
        if aside:
            pos, said = aside.end(), aside.group(1)
            if re.match(r"\d+ times\b", said):
                item["times"] = True
            elif not said.startswith("per "):
                item["point"] = re.sub(r", per .*$", "", re.sub(r"^the latter ", "", said))
        items.append(item)
        more = re.compile(r", and in |, and |, in | and |, ").match(note, pos)
        if not more:
            break
        if " in " in more.group() + " ":                       # ", in 1978": a new clause, with its own source
            clause += 1
        pos = more.end()
    stop = re.compile(r"\." + CITATION + "$").match(note, pos)
    if not stop:
        return [], []
    kept = [reading(note, "impression", 0, pos + 1, date=i["year"], point=i["point"]) for i in items if not i["times"]]
    return kept, [i["year"] for i in items if i["times"]]


def read_note(note):
    """What one note tells apart: [{level, ordinal, date, designation, point, quote, offset}].

    The forms read, and nothing else:
      a numbered printing     "2nd printing, 1965."   "3rd printing (1965) issued without dustjacket"
      a run of printings      "3rd–7th printings: lower-case Roman numeral printing enumeration"
      a dated printing        "1978 printing: title misspelled"   "Later 1977 printing issued with"
      a list of reprints      "Reprinted in 1970 and 1973 (the latter with a different cover)."
      a reissue               "Reissued in 1974 with different cover."
      numbered states, issues "1st state: .50¢ cover price; 2nd state: …"   "1st issue dj, …"
      an unordered pair       "Two states: one with copyright statement and date, one without."
    """
    out = []
    # ---- a numbered printing, at the head of the note
    m = re.match(rf"(?:{ORDINAL}|(First|Second|Third|Fourth|Fifth|Sixth)) printing\b", note)
    if m:
        number = int(m.group(1)) if m.group(1) else WORDS[m.group(2).lower()]
        pos, date = m.end(), None
        dated = re.compile(r", (\d{4})\.|\s\((?:also )?(\d{4})\)").match(note, pos)
        if dated:
            pos, date = dated.end(), dated.group(1) or dated.group(2)
        aside = re.compile(r" \[[^\]]*\]").match(note, pos)          # "[not to be confused with …]"
        if aside and aside.end() < len(note):
            pos = aside.end()
        end = len(note) - len(re.search(CITATION + "$", note).group())
        point, start = trim(note, pos, end)
        if point.startswith("comprised"):                             # says what it contains, not what marks it
            point = ""
        out.append(reading(note, "impression", 0, start + len(point) if point else pos, number, date, point))
        return out
    # ---- a run of printings that share what marks them
    m = re.match(rf"{ORDINAL}[–-]{ORDINAL} printings:", note)
    if m and int(m.group(1)) < int(m.group(2)) <= 40:
        end = len(note) - len(re.search(CITATION + "$", note).group())
        point, start = trim(note, m.end(), end)
        return [reading(note, "impression", 0, start + len(point), n, None, point)
                for n in range(int(m.group(1)), int(m.group(2)) + 1)]
    # ---- a printing known by its year
    m = re.match(r"(?:Later )?(\d{4}) printing\b", note)
    if m:
        end = len(note) - len(re.search(CITATION + "$", note).group())
        point, start = trim(note, m.end(), end)
        return [reading(note, "impression", 0, start + len(point) if point else m.end(), None, m.group(1), point)]
    # ---- a list of reprints
    reprints, _ = read_reprints(note)
    if reprints:
        return reprints
    # ---- a reissue
    m = re.match(r"Reissued in (\d{4})(?: (with [^.]+))?\.$", note)
    if m:
        return [reading(note, "issue", 0, len(note) - 1, None, m.group(1), m.group(2))]
    # ---- numbered states or issues, one to a clause
    heads = list(re.finditer(rf"(?:^|; ){ORDINAL} (state|issue)\b", note))
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(note)
        end = end - len(re.search(r"(?:\s*\[[^\]]+\]\.?)?$", note[:end]).group())
        point, start = trim(note, m.end(), end)
        out.append(reading(note, m.group(2), m.start(1), start + len(point) if point else m.end(),
                           int(m.group(1)), None, point))
    if out:
        return out
    # ---- two, told apart and not put in order
    m = re.match(r"Two (states|variants|“issues”)(?: of first printing)?(?::|—) ?one (.+?), one (.+?)\."
                 + CITATION + "$", note)
    if m:
        level = {"states": "state", "variants": "variant", "“issues”": "issue"}[m.group(1)]
        return [reading(note, level, 0, m.end(3) + 1, point=m.group(k)) for k in (2, 3)]
    return out


def grounded(r, note):
    """A reading stands only on its passage: there at its offset, naming what it is, and holding
    the number, the date and the point the reading gives."""
    quote = r["quote"]
    if not quote or note[r["offset"]:r["offset"] + len(quote)] != quote:
        return "the passage is not in the note at its offset"
    if r["level"] not in NAMES:
        return "not a level the vocabulary has"
    if not re.search(NAMES[r["level"]], note[:r["offset"] + len(quote)], re.I):
        return "the note does not use the word for this level at or before the passage"
    if r.get("ordinal"):
        n = r["ordinal"]
        word = next((w for w, k in WORDS.items() if k == n), None)
        run = re.search(rf"{ORDINAL}[–-]{ORDINAL}", quote)
        said = re.search(rf"\b{ordinal(n)}\b", quote) or (word and re.search(rf"\b{word}\b", quote, re.I))
        if not said and not (run and int(run.group(1)) <= n <= int(run.group(2))):
            return "the number is not in the passage"
    if r.get("date") and r["date"] not in quote:
        return "the date is not in the passage"
    if r.get("designation") and not re.search(rf"\b{re.escape(r['designation'])}\.", quote):
        return "the designation is not in the passage"
    if r.get("point") and r["point"] not in quote:
        return "the point is not in the passage"
    return None


def hedged(notes):
    """The words ("issue", "state") the bibliography uses of this edition at arm's length."""
    return {(m.group(1) or m.group(2)).lower() for note in notes for m in HEDGE.finditer(note)}


def read_copy(note):
    """What a copy's own note says it is: [{level, ordinal, quote, offset}].
    "First American, second state."   "Second printing."   "third printing"
    """
    out = []
    for m in re.finditer(rf"\b(?:{ORDINAL}|(first|second|third|fourth|fifth|sixth)) (state|printing|impression|issue)\b",
                         note, re.I):
        number = int(m.group(1)) if m.group(1) else WORDS[m.group(2).lower()]
        level = "impression" if m.group(3).lower() in ("printing", "impression") else m.group(3).lower()
        out.append({"level": level, "ordinal": number, "quote": m.group(), "offset": m.start()})
    return out


def number(uri):
    m = re.search(r"abr50-([a-z])(\d+)(.*)$", str(uri))
    return (m.group(1), int(m.group(2)), m.group(3)) if m else ("", 0, str(uri))


def tail(r):
    """What follows the edition in the address: the number given, else the year, else the
    letter the note lists it under, else the first words of what marks it."""
    if r.get("ordinal"):
        return str(r["ordinal"])
    return r.get("date") or r.get("designation") or slugify(" ".join((r.get("point") or "").split()[:5]))


def label(title, entry, r, cls):
    word = {"Impression": "printing", "Issue": "issue", "State": "state", "Variant": "variant"}[cls]
    if cls == "Variant" and r["level"] != "variant":
        word = f"“{r['level']}”"                                  # the bibliography's own quotation marks
    if r.get("ordinal"):
        what = f"{ordinal(r['ordinal'])} {word}" + (f", {r['date']}" if r.get("date") else "")
    elif r.get("date"):
        what = f"{r['date']} {'reissue' if cls == 'Issue' else word}"
    elif r.get("designation"):
        what = f"{word} {r['designation']}"
    else:
        what = f"{word}: {r['point']}"
    return f"{title} ({entry}): {what}"


def build(repo, out_dir, source=None):
    repo, out_dir = Path(repo), Path(out_dir)
    ex = out_dir / "extractions"
    book = source if source is not None else load(repo / SOURCE)
    data = load(repo / "data.ttl")
    refuted, supplied = {}, collections.defaultdict(list)
    if (ex / "impressions_refuted.json").exists():
        refuted = json.loads((ex / "impressions_refuted.json").read_text(encoding="utf-8"))
    if (ex / "impressions_llm.jsonl").exists():
        for line in (ex / "impressions_llm.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                supplied[row["edition"]].append(row)

    # ---- 1. read and check ------------------------------------------------------------
    kept, rejected, silent = [], [], []
    editions = sorted((e for e in set(book.subjects(RDF.type, BF.Instance)) if not isinstance(e, BNode)), key=number)
    for edition in editions:
        local = str(edition).rsplit("/", 1)[-1]
        notes = sorted(str(book.value(n, RDF.value) or "") for n in book.objects(edition, BF.note)
                       if (n, BF.noteType, None) not in book)
        readings, read_from = [], set()
        for note in notes:
            got = [dict(r, by="rule") for r in read_note(note)]
            for year in read_reprints(note)[1]:
                rejected.append({"edition": local, "level": "impression", "date": year, "note": note,
                                 "reason": "printed more than once in the year"})
            for r in got:
                why = grounded(r, note)
                (rejected if why else readings).append(dict(r, edition=local, note=note, **({"reason": why} if why else {})))
            if got:
                read_from.add(note)
        for row in supplied.pop(local, []):                 # a reading of a note the rules do not read
            r = dict({"ordinal": None, "date": None, "designation": None, "point": None}, **row, by="model")
            note = next((n for n in notes if n[r["offset"]:r["offset"] + len(r["quote"])] == r["quote"]), None)
            why = "the passage is not in a note of the edition at its offset" if note is None else grounded(r, note)
            (rejected if why else readings).append(dict(r, note=note, **({"reason": why} if why else {})))
            if not why:
                read_from.add(note)
        for note in notes:
            if note not in read_from and MENTIONS.search(note):
                silent.append({"edition": local, "note": note,
                               "reason": "text reprinted from another publication, not a printing of this entry"
                               if ELSEWHERE.search(note) else
                               "names a printing, state, issue or variant in a form that is not read"})
        doubted = hedged(notes)
        for r in readings:
            r["class"] = "Variant" if r["level"] in doubted else CLASS[r["level"]]
            r["id"] = f"{r['class']}/{local}.{tail(r)}"
        # One printing read twice (a list of reprints, and a note of its own): the fuller reading stands.
        chosen = {}
        for r in sorted(readings, key=lambda r: (r["id"], not r["point"], r["note"])):
            first = chosen.setdefault(r["id"], r)
            if first is r:
                continue
            if r["class"] == "Impression" and not r["point"]:
                rejected.append(dict(r, reason="the same printing is read from another note, which says more"))
            else:
                first["clash"] = True
                rejected.append(dict(r, reason="two of the same designation in one edition"))
        years = {r["date"] for r in chosen.values() if r["class"] == "Impression" and r["ordinal"] and r["date"]}
        for r in chosen.values():
            if r.get("clash"):
                rejected.append(dict(r, reason="two of the same designation in one edition"))
            elif r["id"] in refuted:
                rejected.append(dict(r, reason="struck out by a reviewer: " + refuted[r["id"]]))
            elif r["class"] == "Impression" and not r["ordinal"] and r["date"] in years:
                rejected.append(dict(r, reason="a numbered printing of the same year is already read"))
            else:
                kept.append(r)
    for local, rows in supplied.items():
        rejected.extend(dict(r, reason="no such edition in the bibliography") for r in rows)

    # ---- 2. the impressions, issues, states and variants ---------------------------------
    g = new_graph()
    for prefix, cls in (("wsbim", "Impression"), ("wsbis", "Issue"), ("wsbst", "State"), ("wsbva", "Variant")):
        g.bind(prefix, WSBD[cls + "/"])
    today = datetime.date.today().isoformat()
    run = WSBD["Run/impressions"]
    g.add((run, RDF.type, PROV.Activity))
    g.add((run, RDFS.label, Literal("Impressions, issues, states and variants read from the notes of Anything But "
                                    "Routine 5.0, and copies tied to them from their own notes")))
    g.add((run, DCT.date, Literal(today, datatype=XSD.date)))
    by_edition = collections.defaultdict(list)
    for r in kept:
        node, edition = WSBD[r["id"]], WSBD["Instance/" + r["edition"]]
        by_edition[edition].append((node, r))
        entry = r["edition"][len("abr50-"):]
        title = str(book.value(edition, RDFS.label) or r["edition"])
        g.add((node, RDF.type, WSBV[r["class"]]))
        g.add((node, RDFS.label, Literal(label(title, entry[0].upper() + entry[1:], r, r["class"]))))
        g.add((node, WSBV.subdivisionOf, edition))
        if r["ordinal"]:
            g.add((node, WSBV.ordinal, Literal(r["ordinal"])))
        if r["date"]:
            g.add((node, BF.originDate, Literal(r["date"])))
        if r["point"]:
            g.add((node, WSBV.point, Literal(r["point"])))
        g.add((node, WSBV.establishedBy, BIBLIOGRAPHY_50))
        g.add((node, WSBV.sourceQuote, Literal(r["quote"])))
        g.add((node, WSBV.sourceOffset, Literal(r["offset"])))
        g.add((node, WSBV.sourceNote, Literal(r["note"])))        # a note on an entry has no address to point at
        g.add((node, PROV.wasDerivedFrom, edition))
        g.add((node, PROV.wasGeneratedBy, run))

    # ---- 3. which copy is of which --------------------------------------------------------
    tie = {"Impression": WSBV.inImpression, "State": WSBV.inState}
    assigned, unassigned = [], []
    for copy in load_items(repo / "data.ttl"):                  # the note every other stage quotes from
        item, local, year = WSBD["Item/" + copy["item"]], copy["item"], copy["date"]
        edition = data.value(item, BF.itemOf)
        for note in [copy["note"]]:
            for fact in read_copy(note):
                row = {"item": local, "edition": str(edition).rsplit("/", 1)[-1] if edition else None,
                       "said": fact["quote"], "level": fact["level"], "ordinal": fact["ordinal"], "year": year}
                of_level = [(u, r) for u, r in by_edition.get(edition, []) if r["level"] == fact["level"]]
                numbered = [(u, r) for u, r in of_level if r["ordinal"] == fact["ordinal"]]
                dated = [(u, r) for u, r in of_level if not r["ordinal"] and r["date"] == year] \
                    if fact["level"] == "impression" and fact["ordinal"] > 1 and year else []
                match, basis, reason = None, None, None
                if not edition:
                    reason = "the copy is not recorded against an edition"
                elif not of_level:
                    reason = f"the bibliography's notes yield no {fact['level']} for this edition"
                elif len(numbered) == 1:
                    match, basis = numbered[0], "stated"
                elif not numbered and len(dated) == 1:
                    match, basis = dated[0], "dated"
                else:
                    reason = "more than one fits" if numbered or dated \
                        else f"no {fact['level']} of this edition has that number, or that year"
                if match and match[1]["class"] not in tie:
                    reason = f"copies are not yet tied to a {match[1]['class'].lower()}"
                elif match and (item, tie[match[1]["class"]], None) in g:
                    reason = "the copy is already tied on another passage"
                if reason:
                    unassigned.append(dict(row, reason=reason))
                    continue
                target, r = match
                node = WSBD[f"Evidence/{local}/{r['class'].lower()}-1"]
                g.add((item, tie[r["class"]], target))
                g.add((node, RDF.type, RDF.Statement))                 # the record of why: one statement, and its grounds
                g.add((node, RDF.subject, item))
                g.add((node, RDF.predicate, tie[r["class"]]))
                g.add((node, RDF.object, target))
                g.add((node, WSBV.assignmentBasis, Literal(basis)))
                g.add((node, WSBV.sourceQuote, Literal(fact["quote"])))
                g.add((node, WSBV.sourceOffset, Literal(fact["offset"])))
                g.add((node, PROV.wasDerivedFrom, item))
                g.add((node, PROV.wasGeneratedBy, run))
                assigned.append(dict(row, to=r["id"], basis=basis))
    write(g, out_dir / "impressions.ttl")

    # ---- 4. the record -------------------------------------------------------------------
    ex.mkdir(parents=True, exist_ok=True)
    keys = ("id", "edition", "class", "level", "ordinal", "date", "designation", "point", "quote", "offset", "by", "note")
    (ex / "impressions.jsonl").write_text(
        "".join(json.dumps({k: r.get(k) for k in keys}, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    dropped = [{k: r.get(k) for k in ("edition", "level", "ordinal", "date", "point", "quote", "by", "note", "reason")}
               for r in rejected] + silent
    (ex / "impressions_rejected.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dropped), encoding="utf-8")
    with open(ex / "impressions_assignments.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["item", "edition", "said", "level", "ordinal", "year", "tied_to", "basis", "reason"])
        for r in assigned + unassigned:
            w.writerow([r["item"], r["edition"], r["said"], r["level"], r["ordinal"], r["year"],
                        r.get("to", ""), r.get("basis", ""), r.get("reason", "")])
    unused = sorted(set(refuted) - {r["id"] for r in rejected if "id" in r})
    return {
        "editions_with_one": len(by_edition), "read": len(kept),
        "by_class": dict(sorted(collections.Counter(r["class"] for r in kept).items())),
        "read_by": dict(sorted(collections.Counter(r["by"] for r in kept).items())),
        "with_a_point": sum(1 for r in kept if r["point"]),
        "with_a_number": sum(1 for r in kept if r["ordinal"]),
        "hedged_by_the_bibliography": sum(1 for r in kept if r["class"] == "Variant" and r["level"] != "variant"),
        "readings_dropped": dict(sorted(collections.Counter(r["reason"].split(":")[0] for r in rejected).items())),
        "notes_not_read": dict(sorted(collections.Counter(r["reason"] for r in silent).items())),
        "copies_tied": dict(sorted(collections.Counter(r["to"].split("/")[0] + ", " + r["basis"] for r in assigned).items())),
        "copies_not_tied": dict(sorted(collections.Counter(r["reason"] for r in unassigned).items())),
        "refutations_that_matched_nothing": unused,
        "triples": len(g),
    }


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2]), indent=1, ensure_ascii=False))
