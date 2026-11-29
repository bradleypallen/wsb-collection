"""Statements of responsibility in Anything But Routine 5.0: who edited, translated, introduced,
illustrated, narrated or directed an edition.

  python contributors.py read      ../abr50.ttl -> review/contributors.jsonl, contributors_rejected.jsonl
  python contributors.py review OUT  the statements read, as a reviewer is given them
  python contributors.py authors   review/llm_authors.jsonl -> review/authors.jsonl, authors_rejected.jsonl

The bibliography prints these in the citation ("Edited by James Grauerholz and Barry Miles.") and
in notes ("Translated by Maria Emília Ferros Moura."). Until now only the author at the head of
an entry was a record; everyone else was inside the text.

A statement is read only where it has a plain form: a phrase from PHRASES, "by", and one or more
names that end where the statement ends. The role is not read by anyone: it follows from the
phrase by the table below, and each role is a term of the Library of Congress relator list
(reconciliation/roles.csv says which). A statement with a phrase that is not in the table, or
with names that cannot be read as names, is not read, and is listed with the reason.

`review.py apply` writes what is read here onto the edition that prints it, as bf:contribution.
A reading listed in review/contributors_refuted.json is left out.

The people at the head of an entry are a second matter. In the sections arranged by author the
rules recognised one name written surname first; a heading that names several ("Maynard, Joe,
and Barry Miles, comps.") or opens with a title, a band or a periodical was left with nobody.
Telling a person's name from a title takes a reader, so those headings were read by a language
model (review/llm_authors.jsonl: for each, the opening that names people and what they are, or
"none"). `check_author` keeps a reading only where the statement is the exact opening of the
heading and what follows is what its role prints: a full stop for an author, "ed." or "eds." for
an editor, "comp." or "comps." for a compiler.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BIB = HERE.parent
REVIEW = BIB / "review"

# A phrase, and the role or roles it gives the people named after "by". Order matters: the
# longer phrase is tried first. Every role is the label of an LC relator term.
WITH = r"(?:With (?:an?|the) (?:new |brief |short )?)?"
PHRASES = [
    (r"Edited(?:,)? and with an [Ii]ntroduction", ["editor", "writer of introduction"]),
    (r"Edited and with (?:an? )?[Pp]refaces?", ["editor", "writer of preface"]),
    (r"Edited and introduced", ["editor", "writer of introduction"]),
    (r"Edited and translated", ["editor", "translator"]),
    (r"Selected and edited|Compiled and edited|Edited", ["editor"]),
    (r"Translated and with an [Ii]ntroduction", ["translator", "writer of introduction"]),
    (r"(?:[A-Z][a-z]+ )?[Tt]ranslation(?: and notes)?|Translated(?: (?:in)?to [A-Z][a-z]+| from the [A-Z][a-z]+)?", ["translator"]),
    (WITH + r"[Ii]ntroduction|Introduced", ["writer of introduction"]),
    (WITH + r"[Ff]oreword", ["writer of foreword"]),
    (WITH + r"[Pp]reface", ["writer of preface"]),
    (WITH + r"[Aa]fterword|" + WITH + r"[Pp]ostscript", ["writer of supplementary textual content"]),
    (r"Illustrated|(?:With )?[Ii]llustrations?|(?:With )?[Dd]rawings|With etchings", ["illustrator"]),
    (r"Read|Narrated", ["narrator"]),
    (r"Produced", ["producer"]),
    (r"Directed", ["director"]),
    (r"(?:With )?[Pp]hotos|(?:With )?[Pp]hotographs|Photography|Photographed", ["photographer"]),
    (r"(?:Cover|Frontispiece|Dustjacket) photo(?:graph)?(?: of Burroughs)?", ["photographer"]),
    (r"Written, directed,? and produced", ["screenwriter", "director", "producer"]),
    (r"Written and directed", ["screenwriter", "director"]),
    (r"Written", ["screenwriter"]),
    (r"A film", ["filmmaker"]),
    (r"Texts?", ["author"]),
    (r"(?:Original )?[Mm]usic|(?:Original )?[Ss]core|Composed", ["composer"]),
    (r"Collection compiled|Compiled", ["compiler"]),
    (r"Curated", ["curator"]),
    (r"Cover design|Cover designed", ["cover designer"]),
    (r"Designed", ["designer"]),
]
ROLES = sorted({role for _, roles in PHRASES for role in roles})
# What a name is made of: a word with a capital, an initial, or (inside a name) a particle.
# Letters may carry a combining mark ("Sertabiboğlu" is printed with one), and initials may be
# printed with no space between them ("J.G. Ballard").
LETTER = r"[\w’'ʹ\u0300-\u036f-]"
WORD = rf"(?:[A-Z\u00C0-\u00DE]\.)+|[A-Z\u00C0-\u00DE\u0100-\u017F]{LETTER}*[\w’'ʹ\u0300-\u036f]"
PARTICLE = r"de|del|della|di|da|dos|van|von|der|den|ter|la|le|y|e|af|al|el|bin|ibn"
NAME = rf"(?:{WORD})(?: ?(?:{WORD})| (?:{PARTICLE})(?= ))*"
JOIN = r", and | and |, | & "
NAMES = re.compile(rf"({NAME})((?:(?:{JOIN}){NAME})*)")
# A statement starts the text, or follows the end of another part of the citation.
START = r"(?:^|(?<=[.;)\]”] ))"
LEAD = re.compile(START + r"(" + "|".join(f"(?:{p})" for p, _ in PHRASES) + r") by ")
ANY = re.compile(START + r"([A-Z][A-Za-z,&’' -]{2,60}?) by (?=[A-Z])")
# "Written by" and "A film by" are credits on a film, and are read only in the section of films.
FILM_ONLY = {"screenwriter", "filmmaker"}
# A name of one word is read only where the bibliography uses it throughout for one person.
SHORT = {"Burroughs": "William S. Burroughs"}


def roles_of(phrase):
    for pattern, roles in PHRASES:
        if re.fullmatch(pattern, phrase):
            return roles
    return None


def read_names(text, at):
    """The names that begin at `at` and where they end: ([(name, offset)], end) or (None, reason)."""
    m = NAMES.match(text, at)
    if not m:
        return None, "no name after 'by'"
    end = m.end()
    if not re.match(r"[.;]|\s*[(\[]|$| of |, with ", text[end:]):
        return None, "the names run on into other words"
    names, pos = [], at
    for part in re.split(f"({JOIN})", text[at:end]):
        if not re.fullmatch(JOIN, part):
            names.append((part, pos))
        pos += len(part)
    for name, _ in names:
        words = name.split()
        if len(words) == 1 and name not in SHORT:
            return None, "a name of one word"
        if len(words) > 5 or re.search(r"\d", name) or re.fullmatch(PARTICLE, words[-1]):
            return None, "not a name"
    return names, end


def read_statements(text):
    """The statements of responsibility one citation or note prints.

    Returns (read, not_read). Each one read is {offset, quote, phrase, roles, names: [{name, offset}]};
    each one not read is {offset, quote, reason}.
    """
    read, not_read, taken = [], [], set()
    for m in LEAD.finditer(text):
        names, end = read_names(text, m.end())
        stop = text.find(".", m.end())
        if names is None:
            not_read.append({"offset": m.start(1), "quote": text[m.start(1):(stop + 1) if stop > 0 else len(text)][:160],
                             "reason": end})
        else:
            read.append({"offset": m.start(1), "quote": text[m.start(1):end], "phrase": m.group(1),
                         "roles": roles_of(m.group(1)), "names": [{"name": n, "offset": o} for n, o in names]})
        taken.add(m.start(1))
    for m in ANY.finditer(text):                 # a statement of the same shape with another phrase
        if m.start(1) not in taken:
            stop = text.find(".", m.end())
            not_read.append({"offset": m.start(1), "quote": text[m.start(1):(stop + 1) if stop > 0 else len(text)][:160],
                             "reason": "a phrase with no role assigned"})
    return read, not_read


def grounded(row, text):
    """A reading stands only on its passage: the statement and every name are in the text where
    the reading says, the role is the one its phrase gives, and each name is inside the statement."""
    quote = row["quote"]
    if text[row["offset"]:row["offset"] + len(quote)] != quote:
        return "the statement is not in the text at its offset"
    if roles_of(row["phrase"]) != row["roles"] or not quote.startswith(row["phrase"] + " by "):
        return "the role is not the one the phrase gives"
    for n in row["names"]:
        if text[n["offset"]:n["offset"] + len(n["name"])] != n["name"]:
            return "a name is not in the text at its offset"
        if not row["offset"] <= n["offset"] < row["offset"] + len(quote):
            return "a name is outside the statement"
    return None


def key(row):
    """What a reviewer's refutation names: the edition and the statement as printed. (An offset
    would not do: two notes on one edition can each open with a statement.)"""
    return f"{row['id']}|{row['quote']}"


def sources(path=None):
    """Each edition's texts that may print a statement: its citation, and each of its notes that
    is not a periodical contribution. Yields (id, 'cite' or 'note', text)."""
    from rdflib import BNode, Graph, Namespace, RDF
    bf = Namespace("http://id.loc.gov/ontologies/bibframe/")
    dct = Namespace("http://purl.org/dc/terms/")
    g = Graph().parse(path or (BIB / "abr50.ttl"))
    with open(BIB / "abr50_instances.csv", encoding="utf-8", newline="") as f:
        ids = {"abr50-" + r["id"].lower(): r["id"] for r in csv.DictReader(f)}
    for edition in sorted(e for e in g.subjects(RDF.type, bf.Instance) if not isinstance(e, BNode)):
        local = str(edition).rsplit("/", 1)[-1]
        ident = ids.get(local, local)
        cite = str(g.value(edition, dct.bibliographicCitation) or "")
        if cite:
            yield ident, "cite", cite
        for text in sorted(str(g.value(n, RDF.value) or "") for n in g.objects(edition, bf.note)
                           if (n, bf.noteType, None) not in g):
            if text:
                yield ident, "note", text


def read_all(path=None):
    kept, dropped = [], []
    refuted = {}
    if (REVIEW / "contributors_refuted.json").exists():
        refuted = json.loads((REVIEW / "contributors_refuted.json").read_text(encoding="utf-8"))
    for ident, where, text in sources(path):
        read, not_read = read_statements(text)
        for row in read:
            row = dict(id=ident, **{"in": where}, **row, text=text)
            why = grounded(row, text)
            if not why and FILM_ONLY & set(row["roles"]) and not ident.startswith("F"):
                why = "a film credit outside the section of films"
            if not why and key(row) in refuted:
                why = "struck out by a reviewer: " + refuted[key(row)]
            (dropped if why else kept).append(dict(row, **({"reason": why} if why else {})))
        dropped += [dict(id=ident, **{"in": where}, **row, text=text) for row in not_read]
    return kept, dropped, sorted(set(refuted) - {key(r) for r in dropped if "phrase" in r})


def write():
    kept, dropped, unused = read_all()
    REVIEW.mkdir(exist_ok=True)
    (REVIEW / "contributors.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    (REVIEW / "contributors_rejected.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dropped), encoding="utf-8")
    people = collections.Counter(n["name"] for r in kept for n in r["names"])
    return {
        "statements_read": len(kept), "in_citations": sum(1 for r in kept if r["in"] == "cite"),
        "in_notes": sum(1 for r in kept if r["in"] == "note"),
        "editions": len({r["id"] for r in kept}),
        "contributions": sum(len(r["names"]) * len(r["roles"]) for r in kept),
        "distinct_names": len(people),
        "by_role": dict(sorted(collections.Counter(role for r in kept for role in r["roles"] for _ in r["names"]).items())),
        "not_read": dict(sorted(collections.Counter(r["reason"].split(":")[0] for r in dropped).items())),
        "refutations_that_matched_nothing": unused,
    }


# What is printed straight after the names, for each thing the people at the head may be.
AFTER = {"author": r"\. ", "editor": r", eds?\.", "compiler": r", comps?\.",
         "editor and compiler": r", (?:comps?\. and eds?\.|eds?\. and comps?\.)"}
HEAD_ROLES = {"author": ["author"], "editor": ["editor"], "compiler": ["compiler"],
              "editor and compiler": ["editor", "compiler"]}


def check_author(row, heading):
    """Why a reading of the people at the head of an entry does not stand, or None."""
    statement, role = row.get("statement"), row.get("role")
    if not statement or role not in AFTER:
        return "no statement, or a role that is not one of the four"
    if not heading.startswith(statement):
        return "the statement is not the opening of the heading"
    rest = heading[len(statement):]
    ends_in_initial = bool(re.search(r"(?:^|[ .])[A-Z]\.$", statement))
    if re.match(AFTER[role], rest) or (role == "author" and ends_in_initial and rest.startswith(" ")):
        return None
    return "what follows the names is not what the role prints"


def write_authors():
    with open(BIB / "abr50_entries.csv", encoding="utf-8", newline="") as f:
        heads = {r["id"]: r["heading"] for r in csv.DictReader(f)}
    refuted = {}
    if (REVIEW / "authors_refuted.json").exists():
        refuted = json.loads((REVIEW / "authors_refuted.json").read_text(encoding="utf-8"))
    kept, dropped, none = [], [], collections.Counter()
    for line in (REVIEW / "llm_authors.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "none" in row:
            none[row["none"]] += 1
            continue
        heading = heads.get(row["id"])
        why = "no such entry" if heading is None else check_author(row, heading)
        if not why and row["id"] in refuted:
            why = "struck out by a reviewer: " + refuted[row["id"]]
        out = {"id": row["id"], "statement": row["statement"], "role": row["role"], "heading": heading}
        (dropped if why else kept).append(dict(out, **({"reason": why} if why else {})))
    (REVIEW / "authors.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in kept), encoding="utf-8")
    (REVIEW / "authors_rejected.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in dropped), encoding="utf-8")
    return {"headings_read": len(kept) + len(dropped) + sum(none.values()), "open_with_people": len(kept) + len(dropped),
            "kept": len(kept), "by_role": dict(sorted(collections.Counter(r["role"] for r in kept).items())),
            "dropped": {r["id"]: r["reason"] for r in dropped}, "open_with_something_else": sum(none.values())}


def write_review(out_file):
    rows = [json.loads(line) for line in (REVIEW / "contributors.jsonl").read_text(encoding="utf-8").splitlines()]
    with open(out_file, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps({"key": key(r), "text": r["text"], "statement": r["quote"], "roles": r["roles"],
                                "names": [n["name"] for n in r["names"]]}, ensure_ascii=False) + "\n")
    return len(rows)


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "read":
        print(json.dumps(write(), indent=1, ensure_ascii=False))
    elif command == "authors":
        print(json.dumps(write_authors(), indent=1, ensure_ascii=False))
    elif command == "review" and len(sys.argv) > 2:
        print(write_review(sys.argv[2]), "statements written")
    else:
        sys.exit(__doc__)
