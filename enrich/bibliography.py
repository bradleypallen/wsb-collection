"""Step 1d. Give the bibliography's publishers, places and authors the collection's entity URIs.

Reads   bibliography/abr50.ttl                 Anything But Routine 5.0 (never modified)
        reconciliation/entities.csv            the entities the collection already has,
        reconciliation/entities_evidence.csv   from data.ttl and from item notes
        reconciliation/abr50_refuted.csv       strings a reviewer struck out (optional)
Writes  build/abr50.linked.ttl                 the bibliography with one URI per entity
        reconciliation/entities_abr50.csv      entities met only in the bibliography, with
                                               the context the reconciler needs
        reconciliation/abr50_skipped.csv       every name left as text, and why

A name the collection already has keeps the collection's URI, so Grove Press is one
resource whether a copy is held or not. A new name gets a URI in the same namespaces.

The publication statements were split from each citation by rule and have not been
reviewed, so not every string is a name. Precision over recall, as everywhere in this
pipeline: a string is left as the text it was when
  - it belongs to a periodical issue, which prints no imprint (the rules took part of the
    issue's citation for one);
  - "place: publisher" is printed in the title of the work or the edition, so it is
    title text;
  - it names more than one body ("X; distributed by Y"), or nothing ("????");
  - a reviewer struck it out;
  - it is an author the heading does not print, or whose statement cannot be read into
    names without guessing.
Each such string stays on its blank node and is listed in abr50_skipped.csv.
"""
import collections
import csv
import re
import sys
import unicodedata
from pathlib import Path

from rdflib import BNode, Literal, RDF, RDFS, URIRef

from .common import BF, DCT, SKOS, SLUG_FOLD, WSBD, clean_label, load, new_graph, norm_key, slugify, write
from .entities import NO_ENTITY, ranked, rewrite, split_place, years_of

SOURCE = "bibliography/abr50.ttl"
VOID_DATASET = URIRef("http://rdfs.org/ns/void#Dataset")
LINKED = "build/abr50.linked.ttl"
DASH = "———"
AUTHOR_SECTIONS = "efghi"               # arranged by author; a to d are Burroughs's own
ISSUE_SECTION = "c"                     # contributions to periodicals: an issue has no imprint

# The same place is printed "Lawrence, Kansas", "Lawrence, Kans." and "Lawrence, KS".
# Only the qualifier after the comma is expanded, and only forms that have one reading.
QUALIFIERS = {
    "calif": "California", "colo": "Colorado", "fla": "Florida", "ill": "Illinois", "kans": "Kansas",
    "ks": "Kansas", "ky": "Kentucky", "mass": "Massachusetts", "md": "Maryland", "mich": "Michigan",
    "minn": "Minnesota", "miss": "Mississippi", "mo": "Missouri", "nj": "New Jersey", "nm": "New Mexico",
    "ny": "New York", "oh": "Ohio", "or": "Oregon", "ore": "Oregon", "pa": "Pennsylvania",
    "ri": "Rhode Island", "tex": "Texas", "tx": "Texas", "va": "Virginia", "vt": "Vermont",
    "wis": "Wisconsin", "wva": "West Virginia", "eng": "England", "uk": "United Kingdom",
}
COMPOUND = re.compile(r";|\bdistributed by\b|\bmanufactured\b|\bin association with\b|^Printed at\b|^Published for\b",
                      re.I)
INITIAL_END = re.compile(r"(?:^|[\s.])[A-Z]$")
INITIALS = re.compile(r"(?:[A-Z]\.)*[A-Z]")
PARTICLES = {"de", "del", "della", "der", "di", "du", "la", "le", "van", "von"}
PATH = {"person": "Agent", "publisher": "Agent", "place": "Place", "role": "Role"}
CLASSES = {"person": [BF.Agent, BF.Person], "publisher": [BF.Agent], "place": [BF.Place], "role": [BF.Role]}


# ---------------------------------------------------------------------------- names
def fold(text):
    """Without diacritics or the primes of romanised Cyrillic. The bibliography prints the
    same body as "Christian Bourgois Éditeur" and "Christian Bourgois Editeur", "Júcar" and
    "Jucar", "Ulʹtra Kulʹtura" and "Ultra Kultura"; the collection has "Christof Kohlhöfer"
    where a heading has "Kohlhofer"."""
    text = unicodedata.normalize("NFKD", text.translate(SLUG_FOLD))
    return "".join(c for c in text if not unicodedata.combining(c))


def place_key(label):
    """The matching key of a place: folded, with the qualifier after a comma written out."""
    parts = [p.strip() for p in fold(clean_label(label)).split(",")]
    parts = parts[:1] + [QUALIFIERS.get(norm_key(p), p) for p in parts[1:]]
    return norm_key(" ".join(parts))


def tidy_place(label):
    """"Bussum [Netherlands" is "Bussum, Netherlands": the rules dropped the closing bracket."""
    return re.sub(r"(?<=\w),?\s*\[", ", ", label)


def agent_key(label):
    """The matching key of a person or publisher. Initials are the same with or without a
    space between them: "J.G. Ballard" in one citation is "J. G. Ballard" in another, and
    "T.O.P.Y." is "TOPY"."""
    return re.sub(r"\b(\w) (?=\w\b)", r"\1", norm_key(fold(label)))


def preferred(counts):
    """The name to show: the commonest spelling, and of two as common the one with its accents."""
    return sorted(counts.items(), key=lambda kv: (-kv[1], -sum(ord(c) > 127 for c in kv[0]), kv[0]))[0][0]


def publisher_reason(label):
    """Why a publisher string is not one body's name, or None."""
    if not re.search(r"\w", label):
        return "not a name"
    if COMPOUND.search(label):
        return "names more than one body"
    return None


def _name_words(text):
    return all(w[:1].isupper() or w.lower() in PARTICLES for w in text.split()) and not re.search(r"[\d:;]", text)


def people(label, heading, known=lambda name: False):
    """The people an author statement names, in direct order: (names, None) or (None, reason).

    `label` is the statement as the rules cut it, `heading` the entry heading that prints
    it. The rules stopped at the first full stop, so "Schottlaender, Brian E" is completed
    from the heading ("Brian E. C."), and "William S" at the end of a statement is
    completed with the next word printed only if that makes a name `known` already.
    """
    label = label.strip()
    if not heading.startswith(label):
        return None, "not printed at the head of the entry"
    rest = heading[len(label):]
    for m in re.finditer(r"\. ", label):                    # the rules ran past the name into the title
        if not INITIALS.fullmatch(label[:m.start()].split()[-1]):
            label, rest = label[:m.start()], ""
            break
    suffix = ""
    if INITIAL_END.search(label):
        m = re.match(r"(?:\. [A-Z](?=\.[ ,]))+", rest)      # "Brian E" + ". C" + ". Anything but…"
        if m:
            label, rest = label + m.group(0), rest[m.end():]
        m = re.match(r"\. (Jr|Sr)\.", rest)                 # William S. Burroughs Jr. is another man
        if m:
            suffix = f" {m.group(1)}."
    if "," not in label:
        return ([label], None) if _name_words(label) else (None, "not a name")
    # "Surname, Given", then any further names in direct order, joined by "and", "with" or
    # commas: "Maynard, Joe, and Barry Miles"; "Wilson, Robert, Tom Waits, and William S. Burroughs".
    first = re.match(r"([^,]+), ", label)
    pieces = re.split(r",? (?:and|with) |, ", label[first.end():]) if first else []
    if len(pieces) > 1 and pieces[1] in ("Jr.", "Sr.", "Jr", "Sr"):       # "Miller, Gerald Alva, Jr."
        pieces[:2] = [f"{pieces[0]}, {pieces[1]}"]
    parts = [f"{first.group(1)}, {pieces[0]}"] + pieces[1:] if first else [label]
    m = re.fullmatch(r"([^,]+), ([^,]+(?:, [JS]r\.?)?)", parts[0])
    if not m or not _name_words(m.group(1)) or not _name_words(m.group(2).split(",")[0]):
        return None, "not one name written surname first"
    surname, given = m.group(1).strip(), m.group(2).strip()
    if INITIAL_END.search(given):
        given += "."
    names = [f"{given} {surname}{suffix}"]
    for n, part in enumerate(parts[1:], start=2):
        part = part.strip()
        if "," in part or not _name_words(part):
            return None, "a second name that cannot be read"
        if INITIAL_END.search(part):                        # cut short: "… and William S"
            m = re.match(r"\. ([^\W\d_][\w’'-]+)\.", rest) if n == len(parts) else None
            full = f"{part}. {m.group(1)}" if m else None
            if not full or not known(full):
                return None, "a second name cut short at a full stop"
            part = full
        elif len(part.split()) < 2:
            return None, "a second name that cannot be read"
        names.append(part)
    return names, None


# ---------------------------------------------------------------------------- the entries
def number(uri):
    """(section, number, rest) of an abr50 identifier, for printed order."""
    m = re.search(r"abr50-([a-z])(\d+)(.*)$", str(uri))
    return (m.group(1), int(m.group(2)), m.group(3)) if m else ("", 0, str(uri))


def repeated_headings(g):
    """Per work, the heading that prints its author: its own, or for "———." the nearest
    heading before it in the section that is not a dash (bibliography/scripts/review.py)."""
    out, last, section = {}, "", None
    works = [w for w in set(g.subjects(RDF.type, BF.Work)) if not isinstance(w, BNode)]
    for w in sorted(works, key=number):
        if number(w)[0] != section:
            section, last = number(w)[0], ""
        head = re.sub(r"\s+", " ", str(g.value(w, DCT.bibliographicCitation) or "")).strip()
        if head.startswith(DASH):
            out[w] = last
        else:
            out[w] = last = head
    return out


def with_editions(g, node):
    """Years on a work are the years of its editions."""
    return years_of(g, node) + [y for i in g.objects(node, BF.hasInstance) for y in years_of(g, i)]


def read(path):
    if not Path(path).exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


# ---------------------------------------------------------------------------- the stage
def build(repo, out_dir):
    repo, out_dir = Path(repo), Path(out_dir)
    rec = out_dir / "reconciliation"
    g = load(repo / SOURCE)

    # ---- 1. what the collection already has -------------------------------------------
    existing, existing_label = {}, {}
    for row in read(rec / "entities.csv") + read(rec / "entities_evidence.csv"):
        key_of = place_key if row["kind"] == "place" else agent_key if row["kind"] != "role" else norm_key
        existing_label.setdefault(row["uri"], row["label"])
        for name in [row["label"]] + [v for v in row["variants"].split("|") if v]:
            existing.setdefault((row["kind"], key_of(name)), row["uri"])
    refuted = {(r["kind"], r["label"]): r["reason"] for r in read(rec / "abr50_refuted.csv")}
    # A person's full name that the bibliography prints another way ("Alan Ginsberg") is the
    # person the alias names. Only full names: "Miles" and "Ginsberg" alone are conventions of
    # the collector's notes, not of a bibliography's headings.
    every_alias = {r["as_written"]: r["name"] for r in read(out_dir / "extractions" / "aliases.csv")}
    aliases = {k: v for k, v in every_alias.items() if len(k.split()) > 1}

    def person_key(name):
        return agent_key(aliases.get(name, name))

    # ---- 2. which blank nodes name an entity, and which entity ---------------------------
    node_keys, skipped = {}, []          # skipped: (kind, label, reason, where)
    repeated = repeated_headings(g)

    def where(uri):
        return str(uri).rsplit("abr50-", 1)[-1]

    def skip(kind, label, reason, uri):
        skipped.append((kind, label, reason, where(uri)))

    for pa in set(g.subjects(RDF.type, BF.ProvisionActivity)):
        edition = next(g.subjects(BF.provisionActivity, pa), None)
        work = g.value(edition, BF.instanceOf)
        nodes = [("place", n, str(g.value(n, RDFS.label) or "")) for n in g.objects(pa, BF.place)]
        nodes += [("publisher", n, str(g.value(n, RDFS.label) or "")) for n in g.objects(pa, BF.agent)]
        nodes = [x for x in nodes if isinstance(x[1], BNode)]
        # The titles, not the heading: an entry with one edition prints its imprint in the heading.
        titles = [str(g.value(work, RDFS.label) or ""), str(g.value(edition, RDFS.label) or "")]
        joined = [f"{p[2]}: {a[2]}" for p in nodes if p[0] == "place" for a in nodes if a[0] == "publisher"]
        reason = None
        if number(edition)[0] == ISSUE_SECTION:
            reason = "on a periodical issue, which prints no imprint"
        elif any(j in t for j in joined for t in titles):
            reason = "printed in the title, so not an imprint"
        for kind, node, label in nodes:
            why = reason or (refuted.get((kind, label)) and "struck out by a reviewer: " + refuted[(kind, label)])
            if not why and kind == "publisher" and norm_key(label) not in NO_ENTITY:
                why = publisher_reason(label)
            if not why and kind == "place" and not re.search(r"\w", label):
                why = "not a name"
            if why:
                skip(kind, label, why, edition)
            elif kind == "place":
                node_keys[node] = [("place", place_key(p), p) for p in map(tidy_place, split_place(label))]
            else:
                node_keys[node] = [("publisher", agent_key(label), label)]

    for c in set(g.subjects(RDF.type, BF.Contribution)):
        work = next(g.subjects(BF.contribution, c), None)
        # A contribution on an edition is a statement of responsibility ("Edited by …"): the name
        # is printed in direct order, and "Burroughs" alone there is the bibliography's own way
        # of writing William S. Burroughs, so the whole alias list applies.
        stated = (work, RDF.type, BF.Instance) in g
        for role in g.objects(c, BF.role):
            if isinstance(role, BNode):
                label = str(g.value(role, RDFS.label) or "")
                node_keys[role] = [("role", norm_key(label), label)]
        for agent in g.objects(c, BF.agent):
            if not isinstance(agent, BNode):
                continue
            label = str(g.value(agent, RDFS.label) or "")
            kind = "person" if (agent, RDF.type, BF.Person) in g else "publisher"
            if (kind, label) in refuted:
                skip(kind, label, "struck out by a reviewer: " + refuted[(kind, label)], work)
            elif stated:
                node_keys[agent] = [("person", agent_key(every_alias.get(label, label)), label)]
            elif kind == "person" and number(work)[0] in AUTHOR_SECTIONS:
                names, why = people(label, repeated.get(work, ""),
                                    known=lambda n: ("person", agent_key(n)) in existing)
                if why:
                    skip(kind, label, why, work)
                else:
                    node_keys[agent] = [("person", person_key(n), n) for n in names]
            else:
                node_keys[agent] = [(kind, person_key(label) if kind == "person" else agent_key(label), label)]

    # The file's own description names who made the bibliography and who holds the rights in it.
    for ds in set(g.subjects(RDF.type, VOID_DATASET)):
        for p in (DCT.creator, DCT.rightsHolder):
            for agent in g.objects(ds, p):
                if isinstance(agent, BNode):
                    label = str(g.value(agent, RDFS.label) or "")
                    node_keys[agent] = [("person", person_key(label), label)]

    # ---- 3. one entity per (kind, key): the collection's where it has one ----------------
    labels = collections.defaultdict(collections.Counter)
    for keys in node_keys.values():
        for kind, key, label in keys:
            if key and key not in NO_ENTITY:
                labels[(kind, key)][clean_label(label)] += 1
    uri_of, taken, shared = {}, set(existing_label), set()
    for kind, key in sorted(labels, key=lambda k: (k[0] != "person", k)):
        if (kind, key) in existing:
            uri_of[(kind, key)] = WSBD[existing[(kind, key)].split("/data/", 1)[1]]
            shared.add((kind, key))
            continue
        slug = slugify(preferred(labels[(kind, key)]))
        uri = str(WSBD[f"{PATH[kind]}/{slug}"])
        if uri in taken:                 # same name as person and as imprint
            uri = str(WSBD[f"{PATH[kind]}/{slug}-{kind}"])
        n = 2
        while uri in taken:              # two distinct names that slug alike
            uri = str(WSBD[f"{PATH[kind]}/{slug}-{n}"])
            n += 1
        taken.add(uri)
        uri_of[(kind, key)] = WSBD[uri.split("/data/", 1)[1]]

    # ---- 4. rewrite the graph --------------------------------------------------------------
    out = new_graph()
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns, override=False)
    for triple in g:
        out.add(triple)
    ctx = rewrite(g, out, node_keys, uri_of, years=with_editions)

    def name_of(kind, key):
        uri = str(uri_of[(kind, key)])
        return existing_label[uri] if (kind, key) in shared else preferred(labels[(kind, key)])

    for (kind, key), uri in uri_of.items():
        pref = name_of(kind, key)
        for cls in CLASSES[kind]:
            out.add((uri, RDF.type, cls))
        out.add((uri, RDFS.label, Literal(pref)))
        for alt in labels[(kind, key)]:
            if alt != pref:
                out.add((uri, SKOS.altLabel, Literal(alt)))
    write(out, out_dir / LINKED)

    # ---- 5. the tables ---------------------------------------------------------------------
    rows = []
    for (kind, key), uri in sorted(uri_of.items(), key=lambda kv: str(kv[1])):
        if (kind, key) in shared:
            continue
        if kind == "role":                 # a role the collection does not use: listed, so that it is linked
            rows.append({"uri": str(uri), "kind": kind, "label": name_of(kind, key), "variants": "",
                         "nodes": sum(labels[(kind, key)].values()), "first_year": "", "last_year": "",
                         "titles": "", "places": ""})
            continue
        counts, c = labels[(kind, key)], ctx[uri]
        pref = name_of(kind, key)
        rows.append({
            "uri": str(uri), "kind": kind, "label": pref,
            "variants": "|".join(a for a in ranked(counts) if a != pref),
            "nodes": sum(counts.values()),
            "first_year": min(c["years"]) if c["years"] else "",
            "last_year": max(c["years"]) if c["years"] else "",
            "titles": "|".join(ranked(c["titles"])[:8]),
            "places": "|".join(p for p in ranked(c["places"])[:4] if p),
        })
    rec.mkdir(parents=True, exist_ok=True)
    fields = ["uri", "kind", "label", "variants", "nodes", "first_year", "last_year", "titles", "places"]
    with open(rec / "entities_abr50.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    grouped = collections.defaultdict(list)
    for kind, label, reason, at in skipped:
        grouped[(kind, label, reason)].append(at)
    with open(rec / "abr50_skipped.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["kind", "label", "reason", "count", "where"])
        for (kind, label, reason), at in sorted(grouped.items()):
            w.writerow([kind, label, reason, len(at), " ".join(sorted(at, key=lambda a: number("abr50-" + a))[:6])])

    # ---- 6. checks and report ------------------------------------------------------------
    problems = []
    for cls in (BF.Work, BF.Instance):
        named = lambda graph: {s for s in graph.subjects(RDF.type, cls) if not isinstance(s, BNode)}  # noqa: E731
        if named(g) != named(out):
            problems.append(f"{cls.rsplit('/', 1)[-1]} resources differ between the bibliography and its linked graph")
    left = collections.Counter(kind for kind, _, _, _ in skipped)
    unused = sorted(set(refuted) - {(k, lab) for k, lab, _, _ in skipped})
    by_kind = collections.Counter(kind for kind, _ in uri_of)
    return {
        "ok": not problems, "problems": problems,
        "blank_nodes_collapsed": len(node_keys),
        "entities": dict(sorted(by_kind.items())),
        "shared_with_the_collection": dict(sorted(collections.Counter(kind for kind, _ in shared).items())),
        "new": dict(sorted(collections.Counter(r["kind"] for r in rows).items())),
        "left_as_text": dict(sorted(left.items())),
        "left_as_text_by_reason": dict(sorted(collections.Counter(
            reason.split(":")[0] for _, _, reason, _ in skipped).items())),
        "refutations_that_matched_nothing": [f"{k}: {lab}" for k, lab in unused],
        "triples_in": len(g), "triples_out": len(out),
    }


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))
