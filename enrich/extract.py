"""Step 3a. Rule-based extraction of copy-level evidence from item notes.

Deterministic, no network, no model: safe to run in CI on every release.
Handles the formulaic facets only:
  limitation          "number 22 of 100", "lettered O of 26", "one of 500"
  housing             slipcase, dust jacket, clamshell box, frame ...
  condition           the collector's own condition statements
  dealer_description  'Per James Musser: "..."'
  signature           "Signed by Burroughs and Brion Gysin"

Anything needing judgement (inscriptions, former owners, laid-in material,
facts stated inside a dealer's quotation) is left to the LLM pass, whose output
lives in extractions/llm.jsonl and goes through the same verifier.

Every assertion carries the exact span of the note it was read from.
"""
import json
import re
import sys
from pathlib import Path

from rdflib import RDF

from .common import BF, DC, load, local

ABBREV = {"ltd", "inc", "co", "vol", "no", "nos", "pp", "ed", "eds", "st", "mr", "mrs", "dr",
          "calif", "mass", "ky", "minn", "int'l", "e.p", "n.p", "i.e"}
CITATION = re.compile(r"^(Schottlaender|Maynard (&|and) Miles|Also not in Schottlaender)\b")
NAME = r"[A-Z][\w.'’-]*(?: (?:[A-Z][\w.'’-]*|de|di|von|van))*"


# ----------------------------------------------------------------------------- loading
def load_items(data_path):
    g = load(data_path)
    items = []
    for s in sorted(set(g.subjects(RDF.type, BF.Item))):
        notes = [str(v) for n in g.objects(s, BF.note) for v in g.objects(n, RDF.value)]
        items.append({
            "item": local(s), "uri": str(s), "note": notes[0] if notes else "",
            "title": str(g.value(s, DC.title) or ""), "date": str(g.value(s, BF.originDate) or ""),
            "instances": sorted(str(o) for p in (BF.itemOf, BF.instanceOf) for o in g.objects(s, p)),
        })
    return items


# ----------------------------------------------------------------------------- text regions
def dealer_quotes(note):
    """[(attribution, name_start, quote_start, quote_end)] for 'Per X: "..."' blocks."""
    out = []
    pat = re.compile(r"\b(?:Per|From) (?:the [A-Za-z ]*?bookseller )?(" + NAME.replace(
        r"(?:[A-Z][\w.'’-]*|de|di|von|van)", r"(?:[A-Z][\w.'’-]*|of|de|di|von|van)") +
        r")(?:'s description)?(?:, [^\":]{0,120})?[:,] \"")
    for m in pat.finditer(note):
        start = m.end()
        if any(start < e for _, _, _, e in out):
            continue
        # the quotation closes at the last quote mark that ends a sentence
        ends = [i for i in range(start, len(note)) if note[i] == '"' and note[i - 1] in ".!?)"]
        if ends:
            out.append((m.group(1), m.start(1), start, ends[-1]))
    return out


def mask(note, regions, quoted=True):
    """Blank out dealer quotations (and optionally any quoted string), keeping offsets."""
    chars = list(note)
    for _, _, a, b in regions:
        chars[a:b] = " " * (b - a)
    if quoted:
        for m in re.finditer(r'"[^"]*"|“[^”]*”', "".join(chars)):
            chars[m.start() + 1:m.end() - 1] = "x" * (m.end() - m.start() - 2)
    return "".join(chars)


def sentences(masked, note):
    """(start, end) of sentences in the masked text; initials and abbreviations don't split."""
    cuts = []
    for m in re.finditer(r"[.!?][\"”)]*\s+", masked):
        before = re.findall(r"[\w'’.]+$", masked[:m.start()])
        word = before[0].lower() if before else ""
        if len(word) == 1 or word in ABBREV or re.fullmatch(r"(\w\.)+\w", word):
            continue
        cuts.append((m.start() + 1, m.end()))
    # a quoted string that itself ends a sentence: ... with love." In acetate dust jacket.
    for m in re.finditer(r"[\"”]\s+(?=[A-Z])", masked):
        if m.start() > 0 and note[m.start() - 1] in ".!?":
            cuts.append((m.start() + 1, m.end()))
    spans, start = [], 0
    for a, b in sorted(cuts):
        if a <= start:
            continue
        spans.append((start, a))
        start = b
    if start < len(masked):
        spans.append((start, len(masked)))
    return [(a, b) for a, b in spans if masked[a:b].strip()]


# ----------------------------------------------------------------------------- facets
ROMAN = re.compile(r"^[IVXLC]{2,}$")
LIMIT_PATTERNS = [
    re.compile(r"\b(?:[Nn]umber(?:ed)?|[Ll]etter(?:ed)?)\s+([A-Z]{1,6}|\d+)\s+of\s+(\d+)\b"),
    re.compile(r"\bnumbered by " + NAME + r", (?:number )?(\d+) of (\d+)\b"),
    re.compile(r"\b[Ll]etter ([A-Z]) of a limited edition of (\d+)\b"),
]
ONE_OF = re.compile(r"\b[Oo]ne of (\d+)\b")
EDITION_OF = re.compile(r"\b(?:[Ll]imited to (\d+) copies|limited edition of (\d+))\b")
UNNUMBERED = re.compile(r"\bun(?:lettered and un)?numbered\b", re.I)

HOUSING = [
    ("slipcase", re.compile(r"\bslip ?case\b", re.I)),
    ("clamshell box", re.compile(r"\bclamshell (?:case|box)\b", re.I)),
    ("box", re.compile(r"\b[Ii]n (?:a |the |original )?(?:custom[- ]made )?box\b")),
    ("dust jacket", re.compile(r"\bdust ?(?:jacket|wrapper)\b", re.I)),
    ("frame", re.compile(r"\bframe\b")),
    ("envelope", re.compile(r"\bin (?:\w+ ){0,3}envelope\b", re.I)),
    ("shrinkwrap", re.compile(r"\bshrinkwrap\b", re.I)),
]
NEGATED = {"dust jacket": re.compile(r"\bwithout (?:a |the )?dust ?(?:jacket|wrapper)", re.I),
           "slipcase": re.compile(r"\bwithout (?:a |the )?slip ?case", re.I)}

CONDITION = re.compile(
    r"\b(yellow\w*|worn|wear|tear|torn|soil\w*|rubb\w+|foxing|chipp\w+|creas\w+|scuff\w+|"
    r"faded|fading|sunn\w+|bend|bent|loose|crack\w*|fragile|mint|stain\w*|pencil mark|scrapes?|"
    r"spots|damage\w*|missing|lacking|cut off|sticker|inked out|blacked out|separated|toning|"
    r"fingermarks|lost adhesive|else fine|without dust jacket)\b", re.I)

SIGNED = re.compile(
    r"\b[Ss]igned(?: and (?:numbered|lettered|dated(?: \"[^\"]*\")?))?(?: on (?:the )?title page)? by ")
CUT = re.compile(r", (?:number|numbered|lettered|letter|dated|inscribed|one of|unnumbered|who|in |"
                 r"with|also|as well|but|I \(|\d)| and (?:inscribed|numbered|lettered|dated)\b|"
                 r" at | on | using | in spite |\(|\"|“|;")
LEAD_OK = re.compile(r"(?:^|,|\band|\balso|\bcopies|\d)\s*$")     # what may precede a lowercase "signed"
DESCRIPTOR = re.compile(r"^(?:the |his |her |its )?(?:[a-z]+,? )+")


def clause_bounds(masked, a, b):
    """Split a sentence into comma clauses (commas inside quotes are already masked)."""
    out, start = [], a
    for m in re.finditer(r", ", masked[a:b]):
        out.append((start, a + m.start()))
        start = a + m.end()
    out.append((start, b))
    return out


def extract_note(item):
    note = item["note"]
    quotes = dealer_quotes(note)
    own = mask(note, quotes)                       # the collector's own words only
    out = []

    def emit(facet, a, b, value):
        while a < b and note[a] in " ,;":
            a += 1
        while b > a and note[b - 1] in " ,;":
            b -= 1
        out.append({"item": item["item"], "facet": facet, "span": note[a:b], "offset": a,
                    "value": value, "method": "rules"})

    for name, _, a, b in quotes:
        emit("dealer_description", a, b, {"attributed_to": name})

    sents = [(a, b) for a, b in sentences(own, note) if not CITATION.match(own[a:b].strip())]
    for i, (a, b) in enumerate(sents):
        text = own[a:b]
        if i == 0 and re.match(r"^[^.]{0,120}(?:\d{4}|n\.p\.)", text):
            continue                               # the imprint line is not copy-level

        # ---- limitation
        found = False
        for pat in LIMIT_PATTERNS:
            for m in pat.finditer(text):
                des, size = m.group(1), int(m.group(2))
                kind = ("number" if des.isdigit() else "roman" if ROMAN.match(des)
                        else "letter" if len(des) == 1 else None)
                if kind:
                    emit("limitation", a + m.start(), a + m.end(),
                         {"designation": des, "designation_type": kind, "series_size": size})
                    found = True
        if not found:
            for m in ONE_OF.finditer(text):
                value = {"series_size": int(m.group(1))}
                if UNNUMBERED.search(text):
                    value["designation_type"] = "unnumbered"
                emit("limitation", a + m.start(), a + m.end(), value)
        for m in EDITION_OF.finditer(text):
            value = {"stated_edition_size": int(m.group(1) or m.group(2))}
            if not found and UNNUMBERED.search(text):
                value["designation_type"] = "unnumbered"
            emit("limitation", a + m.start(), a + m.end(), value)

        # ---- housing
        for kind, pat in HOUSING:
            if pat.search(text) and not (kind in NEGATED and NEGATED[kind].search(text)):
                value = {"type": kind}
                if re.search(r"\bas issued\b", text, re.I):
                    value["as_issued"] = True
                emit("housing", a, b, value)

        # ---- condition (clause level; neighbouring condition clauses merge)
        run = None
        as_issued = re.search(r"\bas issued\b", text, re.I)
        for ca, cb in clause_bounds(own, a, b) + [(None, None)]:
            hit = ca is not None and CONDITION.search(own[ca:cb]) and not SIGNED.search(own[ca:cb])
            if hit and as_issued and re.search(r"\bwithout\b", own[ca:cb], re.I):
                hit = False
            if hit:
                run = (run[0], cb) if run else (ca, cb)
            elif run:
                emit("condition", run[0], run[1], {})
                run = None

        # ---- signature (not inside "1) ...; 2) ..." inventories of an archive)
        for m in ([] if re.search(r"\b\d\) ", text) else SIGNED.finditer(text)):
            lead = text[:m.start()]
            if m.group(0)[0] == "s" and not LEAD_OK.search(lead):
                continue                           # "four prints signed by ...": a component
            if lead.count("(") > lead.count(")"):
                continue
            rest = text[m.end():]
            cut = CUT.search(rest)
            names_part = rest[:cut.start()] if cut else rest.rstrip(". ")
            end = a + m.end() + len(names_part)
            names_part = re.sub(r"the following [^:]*: ", "", names_part)
            for raw in re.split(r", and |, | and ", names_part):
                raw = raw.strip(" .,")
                name = DESCRIPTOR.sub("", raw) if not raw.startswith("the author") else raw
                if name == "the author":
                    value = {"signer": "the author"}
                elif re.fullmatch(NAME, name):
                    value = {"signer": name}
                else:
                    continue
                emit("signature", a + m.start(), end, value)
    return out


def run(data_path, out_dir):
    items = load_items(data_path)
    rows, seen = [], set()
    for item in items:
        for r in extract_note(item):
            key = (r["item"], r["facet"], json.dumps(r["value"], sort_keys=True),
                   r["span"] if not r["value"] else "")
            if key not in seen:
                seen.add(key)
                rows.append(r)
    path = Path(out_dir) / "extractions" / "rules.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    counts = {}
    for r in rows:
        counts[r["facet"]] = counts.get(r["facet"], 0) + 1
    return counts


if __name__ == "__main__":
    print(run(sys.argv[1], sys.argv[2]))
