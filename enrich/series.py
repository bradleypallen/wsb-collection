"""Step 1e. Limitation series: the numbered and lettered copies within an edition.

Reads   bibliography/abr50.ttl            the notes on each edition (never modified)
        extractions/accepted.jsonl        each copy's own limitation fact, from its note
        extractions/series_refuted.json   readings a reviewer struck out (optional)
        data.ttl                          which edition each copy belongs to
Writes  series.ttl                        the series, and which copies belong to which
        extractions/series.jsonl          every series read, with the passage it came from
        extractions/series_rejected.jsonl what was read and dropped, and notes that mention
                                          numbered or lettered copies and yielded nothing

A bibliography entry is an edition. Below it, copies are sold and collected by the series
they belong to: "100 numbered copies signed by Burroughs", "26 lettered copies". The
bibliography says so in a note and gives the series no identifier, so a copy's "Z of 26"
has nothing to point at. This stage mints that thing, from the bibliography's own words.

A limitation series is an issue in the bibliographer's sense: copies planned as a distinct
group for sale. It is described in those terms, as a wsbv:LimitationSeries, which is a kind of
wsbv:Issue. No covering term for "any group below an entry" is used: a state and a later
printing are each named as what they are, and are read by enrich/impressions.py.

Precision over recall. A series is minted only when a note states a count and says the
copies are numbered or lettered, in one of a few plain forms; the passage is kept, and a
reading whose number or kind is not in its passage is dropped. A copy is tied to a series
only when its own note gives a number or letter of the same kind and a size that one
series of its edition has, and no other.
"""
import collections
import csv
import datetime
import json
import re
import sys
from pathlib import Path

from rdflib import BNode, Literal, RDF, RDFS, XSD

from .common import BF, BIBLIOGRAPHY_50, DCT, PROV, WSBD, WSBV, load, new_graph, write

SOURCE = "bibliography/abr50.ttl"
WORDS = {"five": 5, "seven": 7, "ten": 10, "thirty": 30, "fifty": 50, "one hundred": 100}
NUM = r"(\d[\d,]*|[Oo]ne [Hh]undred|[Ff]ive|[Ss]even|[Tt]en|[Tt]hirty|[Ff]ifty)"
# Words that may stand between the count and "copies" without changing what is counted.
MODIFIERS = {"numbered", "lettered", "signed", "and", "hand-numbered", "hand-printed", "hardbound", "softbound",
             "staplebound", "clothbound", "specially", "bound", "dated", "de", "luxe", "hors", "commerce",
             "arabic", "roman"}
KIND = {"numbered": "arabic numerals", "hand-numbered": "arabic numerals", "lettered": "letters"}
SLUG = {"arabic numerals": "numbered", "letters": "lettered", "roman numerals": "roman"}
# A note that says the numbering did not happen is not evidence of a series.
DENIED = re.compile(r"\bnone of\b|\bno copies\b|n[’']t believe|\bwere to have been\b", re.I)
MENTIONS = re.compile(r"\bnumbered\b|\blettered\b", re.I)
RANGE = re.compile(r"\s+(?:\[sic\]\s+)?((?:H\.C\.\s?)?[\dA-Za-z]+(?:,\d{3})?)\s?[–-]\s?((?:H\.C\.\s?)?[\dA-Za-z]+(?:,\d{3})?)")
DESIGNATION = {"number": "arabic numerals", "letter": "letters", "roman": "roman numerals"}


def count(text):
    text = text.replace(",", "")
    return int(text) if text.isdigit() else WORDS.get(text.lower())


def scheme_of_range(first, last):
    """What a printed range of designations is written in, or None if it cannot be told."""
    first, last = (re.sub(r"^H\.C\.\s?", "", x) for x in (first, last))
    if first.replace(",", "").isdigit() and last.replace(",", "").isdigit():
        return "arabic numerals"
    if re.fullmatch(r"[IVXLC]{2,}|[ivxlc]{2,}", last) and re.fullmatch(r"[IVXLCivxlc]+", first):
        return "roman numerals"
    if re.fullmatch(r"[A-Z]", first) and re.fullmatch(r"[A-Z]", last):
        return "letters"
    return None


def read_note(note):
    """The limitation series one note states: [{size, scheme, signed, quote, offset}].

    Three forms are read, and nothing else:
      a count, modifiers, "copies"                 "100 numbered and 26 lettered copies"
      a count, "copies", then numbered or lettered "50 copies, numbered 1–50"
      a count, "are numbered" or "are lettered"    "49 of which are numbered"
    """
    if DENIED.search(note):
        return []
    found = {}

    def add(size, scheme, start, end, signed=False):
        if size and scheme and start not in found:
            found[start] = {"size": size, "scheme": scheme, "signed": signed,
                            "quote": note[start:end], "offset": start}

    # ---- a count, modifiers, "copies"
    for m in re.finditer(NUM + r"((?:[\s,]+\[?[A-Za-z-]+\]?){1,6}?)[\s,]+copies\b", note):
        words = [w.strip("[],").lower() for w in m.group(2).split()]
        if not words or any(w not in MODIFIERS for w in words):
            continue
        kinds = {KIND[w] for w in words if w in KIND}
        if "roman" in words and "numbered" in words:
            kinds = {"roman numerals"}
        if len(kinds) != 1:                       # "126 lettered and numbered copies" is two kinds in one count
            continue
        end = m.end()
        after = re.match(r",? signed\b", note[end:])
        add(count(m.group(1)), kinds.pop(), m.start(), end + (after.end() if after else 0),
            signed="signed" in words or bool(after))
    # "125 numbered and 26 lettered copies": the first count shares the second's "copies"
    for m in re.finditer(NUM + r" (numbered|lettered)(?: and signed)? and " + NUM + r" (numbered|lettered)", note):
        if m.group(2) != m.group(4):
            tail = re.match(r"(?:[\s,]+\[?[A-Za-z-]+\]?){0,4}?[\s,]+copies\b", note[m.end():])
            if tail:
                add(count(m.group(1)), KIND[m.group(2)], m.start(1), m.end(2))

    # ---- a count, "copies", then numbered or lettered
    filler = r"((?:[\s,—]+\[?[\w’'-]+\]?){0,10}?)[\s,]+(?:\[)?(numbered|lettered)\b"
    for m in re.finditer(NUM + r"(?: hors commerce| de luxe)? copies\b" + filler, note):
        if re.search(r"\b(?:which|whom|none|not|first|some|most|them|each|plus|including|includes|with)\b|;",
                     m.group(2), re.I):
            continue
        end, scheme = m.end(), KIND[m.group(3)]
        span = RANGE.match(note[end:])
        if span:                                  # the range printed says what the copies bear
            scheme = scheme_of_range(span.group(1), span.group(2)) or scheme
            end += span.end()
        add(count(m.group(1)), scheme, m.start(), end, signed="signed" in note[m.start():end + 12])

    # ---- a count, "are numbered"
    for m in re.finditer(r"(?:\bthe first )?" + NUM + r"(?: of which)? are (numbered|lettered)\b", note):
        add(count(m.group(1)), KIND[m.group(2)], m.start(), m.end())
    return [found[k] for k in sorted(found)]


def grounded(reading, note):
    """A reading stands only on its passage: there at its offset, with its count and kind in it."""
    quote = reading["quote"]
    if note[reading["offset"]:reading["offset"] + len(quote)] != quote:
        return "the passage is not in the note at its offset"
    numbers = {count(n) for n in re.findall(NUM, quote)}
    if reading["size"] not in numbers:
        return "the count is not in the passage"
    word = {"arabic numerals": r"numbered|\d\s?[–-]\s?\d", "letters": r"lettered|[A-Z]\s?[–-]\s?[A-Z]",
            "roman numerals": r"[Rr]oman|[IVXivx]\s?[–-]\s?[IVXivx]"}[reading["scheme"]]
    if not re.search(word, quote):
        return "the passage does not say how the copies are marked"
    return None


def number(uri):
    m = re.search(r"abr50-([a-z])(\d+)(.*)$", str(uri))
    return (m.group(1), int(m.group(2)), m.group(3)) if m else ("", 0, str(uri))


def build(repo, out_dir, source=None):
    repo, out_dir = Path(repo), Path(out_dir)
    ex = out_dir / "extractions"
    book = source if source is not None else load(repo / SOURCE)
    data = load(repo / "data.ttl")
    refuted = {}
    if (ex / "series_refuted.json").exists():
        refuted = json.loads((ex / "series_refuted.json").read_text(encoding="utf-8"))

    # ---- 1. read and check ------------------------------------------------------------
    kept, rejected, silent = [], [], []
    editions = sorted((e for e in set(book.subjects(RDF.type, BF.Instance)) if not isinstance(e, BNode)), key=number)
    for edition in editions:
        local = str(edition).rsplit("/", 1)[-1]
        notes = sorted(str(book.value(n, RDF.value) or "") for n in book.objects(edition, BF.note)
                       if (n, BF.noteType, None) not in book)
        readings = []
        for note in notes:
            got = read_note(note)
            for r in got:
                why = grounded(r, note)
                (rejected if why else readings).append(dict(r, edition=local, note=note, **({"reason": why} if why else {})))
            if not got and MENTIONS.search(note):
                silent.append({"edition": local, "note": note,
                               "reason": "says the numbering did not happen" if DENIED.search(note)
                               else "mentions numbered or lettered copies in a form the rules do not read"})
        slugs = collections.Counter((r["scheme"], r["size"]) for r in readings)
        for r in readings:
            r["id"] = f"{local}.{SLUG[r['scheme']]}-{r['size']}"
            if slugs[(r["scheme"], r["size"])] > 1:
                rejected.append(dict(r, reason="two series of the same kind and size in one edition"))
            elif r["id"] in refuted:
                rejected.append(dict(r, reason="struck out by a reviewer: " + refuted[r["id"]]))
            else:
                kept.append(r)

    # ---- 2. the series ------------------------------------------------------------------
    g = new_graph()
    g.bind("wsbls", WSBD["Series/"])
    today = datetime.date.today().isoformat()
    run = WSBD["Run/series"]
    g.add((run, RDF.type, PROV.Activity))
    g.add((run, RDFS.label, Literal("Limitation series read by rule from the notes of Anything But Routine 5.0, "
                                    "and copies tied to them from their own limitation notes")))
    g.add((run, DCT.date, Literal(today, datatype=XSD.date)))
    by_edition = collections.defaultdict(list)
    for r in kept:
        series, edition = WSBD["Series/" + r["id"]], WSBD["Instance/" + r["edition"]]
        by_edition[edition].append((series, r))
        title = str(book.value(edition, RDFS.label) or r["edition"])
        what = {"arabic numerals": "numbered", "letters": "lettered", "roman numerals": "copies numbered in roman numerals"}
        label = f"{title}: {r['size']} {what[r['scheme']]}" + ("" if r["scheme"] == "roman numerals" else " copies")
        # A series is an issue of its edition and is not typed as an edition in its own right: its copies
        # stay copies of the edition (ONTOLOGY.md, "What these terms attach to").
        for cls in (WSBV.LimitationSeries, WSBV.Issue):
            g.add((series, RDF.type, cls))
        g.add((series, RDFS.label, Literal(label)))
        g.add((series, WSBV.subdivisionOf, edition))
        g.add((series, WSBV.seriesSize, Literal(r["size"])))
        g.add((series, WSBV.designationScheme, Literal(r["scheme"])))
        if r["signed"]:
            g.add((series, WSBV.issuedSigned, Literal(True)))
        g.add((series, WSBV.establishedBy, BIBLIOGRAPHY_50))
        g.add((series, WSBV.sourceQuote, Literal(r["quote"])))
        g.add((series, WSBV.sourceOffset, Literal(r["offset"])))
        g.add((series, WSBV.sourceNote, Literal(r["note"])))      # a note on an entry has no address to point at
        g.add((series, PROV.wasDerivedFrom, edition))
        g.add((series, PROV.wasGeneratedBy, run))

    # ---- 3. which copy belongs to which -------------------------------------------------
    facts = []
    if (ex / "accepted.jsonl").exists():
        facts = [json.loads(line) for line in (ex / "accepted.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assigned, unassigned = [], []
    for fact in facts:
        value = fact.get("value", {})
        if fact["facet"] != "limitation" or not value.get("series_size"):
            continue
        item = WSBD["Item/" + fact["item"]]
        edition = data.value(item, BF.itemOf)
        scheme = DESIGNATION.get(value.get("designation_type"))
        candidates = [(u, r) for u, r in by_edition.get(edition, []) if r["size"] == value["series_size"]]
        row = {"item": fact["item"], "edition": str(edition).rsplit("/", 1)[-1] if edition else None,
               "said": fact["span"], "size": value["series_size"], "designation": value.get("designation")}
        if not scheme:
            unassigned.append(dict(row, reason="the copy's note gives no number or letter"))
        elif not edition:
            unassigned.append(dict(row, reason="the copy is not recorded against an edition"))
        elif not by_edition.get(edition):
            unassigned.append(dict(row, reason="the bibliography's notes yield no series for this edition"))
        else:
            match = [(u, r) for u, r in candidates if r["scheme"] == scheme]
            if len(match) != 1:
                unassigned.append(dict(row, reason="no series of this edition has that size and kind" if not match
                                       else "more than one series fits"))
                continue
            series, _ = match[0]
            node = WSBD[f"Evidence/{fact['item']}/series-1"]
            g.add((item, WSBV.inSeries, series))
            g.add((node, RDF.type, WSBV.SeriesAssignment))
            g.add((node, WSBV.assigns, item))
            g.add((node, WSBV.toSeries, series))
            g.add((node, WSBV.assignmentBasis, Literal("stated")))
            g.add((node, WSBV.sourceQuote, Literal(fact["span"])))
            g.add((node, WSBV.sourceOffset, Literal(fact["offset"])))
            g.add((node, PROV.wasDerivedFrom, item))
            g.add((node, PROV.wasGeneratedBy, run))
            if value.get("certainty"):
                g.add((node, WSBV.certainty, Literal(value["certainty"])))
            assigned.append(dict(row, series=str(series).rsplit("/", 1)[-1]))
    write(g, out_dir / "series.ttl")

    # ---- 4. the record -------------------------------------------------------------------
    ex.mkdir(parents=True, exist_ok=True)
    keys = ("id", "edition", "size", "scheme", "signed", "quote", "offset", "note")
    (ex / "series.jsonl").write_text(
        "".join(json.dumps({k: r[k] for k in keys}, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    dropped = [{k: r.get(k) for k in ("edition", "size", "scheme", "quote", "note", "reason")} for r in rejected] + silent
    (ex / "series_rejected.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dropped), encoding="utf-8")
    with open(ex / "series_assignments.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["item", "edition", "said", "size", "designation", "series", "reason"])
        for r in assigned + unassigned:
            w.writerow([r["item"], r["edition"], r["said"], r["size"], r["designation"],
                        r.get("series", ""), r.get("reason", "")])
    unused = sorted(set(refuted) - {r["id"] for r in rejected})
    return {
        "editions_with_a_series": len(by_edition), "series": len(kept),
        "by_kind": dict(sorted(collections.Counter(r["scheme"] for r in kept).items())),
        "signed": sum(1 for r in kept if r["signed"]),
        "readings_dropped": dict(sorted(collections.Counter(r["reason"].split(":")[0] for r in rejected).items())),
        "notes_not_read": dict(sorted(collections.Counter(r["reason"] for r in silent).items())),
        "copies_tied_to_a_series": len(assigned),
        "copies_not_tied": dict(sorted(collections.Counter(r["reason"] for r in unassigned).items())),
        "refutations_that_matched_nothing": unused,
        "triples": len(g),
    }


if __name__ == "__main__":
    print(json.dumps(build(sys.argv[1], sys.argv[2]), indent=1, ensure_ascii=False))
