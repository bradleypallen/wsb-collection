"""Write the reviewed values into ../abr50.ttl. Called as `python review.py apply`.

The file is edited as text, one subject block at a time, so that a diff shows the labels
that changed and nothing else: re-serializing 108,000 triples reorders every list of blank
nodes. Each edit is to a line whose shape build_ttl.py always writes; a block that does not
have that shape is left alone and reported.

What is written:
  - on every work, the entry heading as printed (dcterms:bibliographicCitation), so that a
    title taken from the heading can be checked against the published data;
  - the accepted title of an edition (rdfs:label and its bf:title), and of a work;
  - for an edition the rules left with a citation only, the accepted publication statement.

  - on an edition, the people its citation or its notes credit, with the role each is given
    (bf:contribution), as contributors.py read them and no reviewer refuted.

What is taken out: in sections E to I, an author that the heading an entry repeats does not
print (see review.repeated_headings). The rules had carried it forward through "———.". And a
date of origin that is the copyright year printed after a publication date with no full year
of its own ("[197?], ©1959"): the rules took the first four digits they met.

Values are set by identifier, whatever is there now, so applying twice changes nothing more.
"""
import collections
import csv
import datetime
import json
import re
from pathlib import Path

from review import author_is_printed, repeated_headings

BIB = Path(__file__).resolve().parent.parent
AUTHOR_SECTIONS = "EFGHI"                 # arranged by author; A to D are Burroughs's own
REVIEW = BIB / "review"
YEAR = re.compile(r"(?<!\d)((?:1[89]|20)\d\d)(?!\d)")
DESCRIPTION = ("A machine-made rendering of Brian E. C. Schottlaender, Anything But Routine: A Selectively Annotated"
               " Bibliography of William S. Burroughs, version 5.0 (2023). Every numbered entry is a bf:Work; every lettered"
               " edition, or the entry itself when it has none, is a bf:Instance. Version 5.0 itself, which the bibliography"
               " does not list, has a bf:Instance too. Fields were split from the citations by"
               " rule. Titles and publication statements were then read by a language model, and a value was kept only"
               " where it is found word for word in the citation or the entry heading; the physical description has not"
               " been reviewed. Each edition the bibliography lists carries its citation, and each work its entry heading,"
               " as printed.")


def year_of(printed):
    """The year an edition was published, from its date as printed: the first full year before
    any copyright sign. The copyright year stands in only where it is the only date printed
    ("©1996"); "[197?], ©1959" gives none, because the edition is of the 1970s.
    """
    core = (printed or "").split("©")[0]
    found = YEAR.search(core)
    if found:
        return found.group(1)
    if core.strip(" ,[]"):
        return None
    found = YEAR.search(printed or "")
    return found.group(1) if found else None


def origin_is_copyright_year(printed, origin):
    """Is the year given as an edition's date of origin the copyright year printed after a
    publication date that has no full year of its own?

    "[197?], ©1959" with 1959 is: the edition is of the 1970s. "[1964], ©1953" with 1964 is not,
    and nor is "©1996" with 1996, where the copyright year is the only date printed and there
    is nothing better to give.
    """
    m = re.match(r"^(.*?),?\s*©\s?(\d{4})", printed or "")
    return bool(m and m.group(1).strip() and not YEAR.search(m.group(1)) and m.group(2) == origin)


def lit(text):
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'

# Version 5.0 is not an entry of itself: I12 lists versions 1.0 to 4.0. Its record is made here and is
# the one edition in the file that the bibliography does not print, so it has no entry number, no
# section and no citation. Everything on it is from the sheet that opens the PDF (title, permalink,
# publication date) and the notice that closes it. The rendering names it as its source, and so
# does anything read from the bibliography's notes (wsbv:establishedBy, in enrich/).
EDITION_50 = "wsbi:anything-but-routine-5.0"
RECORD_50 = EDITION_50 + """ a bf:Instance ;
    rdfs:label "Anything but Routine: A Selectively Annotated Bibliography of William S. Burroughs 5.0" ;
    bf:electronicLocator <https://escholarship.org/uc/item/61h5s0mr> ;
    bf:instanceOf wsbw:abr50-i12 ;
    bf:provisionActivity [ a bf:ProvisionActivity,
                bf:Publication ;
            bf:date "2023-08-15" ] ;
    bf:title [ a bf:Title ;
            rdfs:label "Anything but Routine: A Selectively Annotated Bibliography of William S. Burroughs 5.0" ] ;
    dcterms:rights "© 2023 Brian E. C. Schottlaender CC BY-NC-SA 4.0 International License" ."""
POSTED = re.compile(r"Posted at: (https?://[^\s\"<>{}]+?)\.?$")


def posted_at(cite):
    """The address a citation gives as where the edition is posted, or None.

    Only an address that closes the citation after the words "Posted at:" is taken, as printed.
    An address printed anywhere else may be a publisher's site or a source, not the edition.
    A full stop that closes the citation closes the sentence and is not part of the address."""
    found = POSTED.search(cite.strip())
    return found.group(1) if found else None


I12_LISTED = ("    bf:hasInstance wsbi:abr50-i12a,\n        wsbi:abr50-i12b,\n        wsbi:abr50-i12c,\n"
              "        wsbi:abr50-i12d")
RECORD_BLOCK = re.compile(r"\n\n" + re.escape(EDITION_50) + r" a bf:Instance ;\n(?:.*\n)*?.* \.(?=\n\n|\n?\Z)")


def with_record(text):
    """The file's text with version 5.0's record in it, and what was done as a list of words.

    The rendering names the record as its source and as what it is derived from; the record is
    written whole, in place of whatever stands under its name (wherever in the file that is, the
    end included), or after the rendering's own block if it is not there; and the work I12 lists
    it beside the four editions the bibliography prints. Pure, and the same text comes back from
    a second call. A file in a shape this does not know raises an AssertionError and is not written."""
    done = []
    for was in ("    dcterms:source <https://escholarship.org/uc/item/61h5s0mr> ;",
                "    prov:wasDerivedFrom <https://escholarship.org/uc/item/61h5s0mr> ."):
        if was in text:
            text = text.replace(was, was.split("<")[0] + EDITION_50 + was[-2:], 1)
            done.append("pointed " + was.split()[0] + " at the record")
    assert f"    dcterms:source {EDITION_50} ;" in text and f"    prov:wasDerivedFrom {EDITION_50} ." in text, \
        "the rendering does not name version 5.0 as its source as expected"
    records = list(RECORD_BLOCK.finditer(text))
    assert len(records) <= 1, "version 5.0 has more than one record"
    if records:
        record = records[0]
        if text[record.start():record.end()] != "\n\n" + RECORD_50:
            done.append("replaced the record")
        text = text[:record.start()] + "\n\n" + RECORD_50 + text[record.end():]
    else:
        head = text.index("wsb:abr50 a void:Dataset ;")
        after = text.index("\n\n", head)                # the end of the dataset's block
        text = text[:after] + "\n\n" + RECORD_50 + text[after:]
        done.append("wrote the record")
    # It is an edition of the work the bibliography enters itself under, beside the four it lists.
    if I12_LISTED + " ;" in text:
        text = text.replace(I12_LISTED + " ;", I12_LISTED + ",\n        " + EDITION_50 + " ;", 1)
        done.append("listed the record under I12")
    assert I12_LISTED + ",\n        " + EDITION_50 + " ;" in text, "the work I12 does not list its editions as expected"
    return text, done


def slug(ident):
    return "abr50-" + ident.lower()


def blocks(lines):
    """Index of the subject line of every top-level block -> index of its last line."""
    out, start = {}, None
    for i, line in enumerate(lines):
        if start is None and line and not line[0].isspace() and not line.startswith("@"):
            start = i
        if start is not None and line.endswith(" ."):
            out[start] = i
            start = None
    return out


def set_label(lines, start, end, value):
    """The block's own rdfs:label (four spaces in) and the label inside its bf:title."""
    done = 0
    for i in range(start + 1, end + 1):
        m = re.match(r'^( {4}rdfs:label )".*"( [;.])$', lines[i])
        if m:
            done += lines[i] != m.group(1) + lit(value) + m.group(2)
            lines[i] = m.group(1) + lit(value) + m.group(2)
        if lines[i] == "    bf:title [ a bf:Title ;" and i + 1 <= end:
            m = re.match(r'^( {12}rdfs:label )".*"( \] [;.])$', lines[i + 1])
            if m:
                done += lines[i + 1] != m.group(1) + lit(value) + m.group(2)
                lines[i + 1] = m.group(1) + lit(value) + m.group(2)
    return done


def insert_before(lines, start, end, prefixes, new):
    """Put new lines before the first top-level statement starting with one of prefixes;
    with none, after the block's last line, which then ends ';' instead of '.'."""
    for i in range(start + 1, end + 1):
        if any(lines[i].startswith("    " + p) for p in prefixes):
            lines[i:i] = [line + " ;" for line in new]
            return len(new)
    lines[end] = lines[end][:-2] + " ;"
    lines[end + 1:end + 1] = [line + (" ." if n == len(new) - 1 else " ;") for n, line in enumerate(new)]
    return len(new)


def provision(pairs, date):
    """Lines for bf:provisionActivity, in the shape rdflib writes (no terminator on the last)."""
    out = []
    for n, pair in enumerate(pairs):
        opening = "    bf:provisionActivity [ a bf:ProvisionActivity," if n == 0 else "        [ a bf:ProvisionActivity,"
        node = [opening, "                bf:Publication ;"]
        if pair.get("publisher"):
            node += ["            bf:agent [ a bf:Agent ;", f"                    rdfs:label {lit(pair['publisher'])} ] ;"]
        node.append(f"            bf:date {lit(date)}" + (" ;" if pair.get("place") else " ]"))
        if pair.get("place"):
            node += ["            bf:place [ a bf:Place ;", f"                    rdfs:label {lit(pair['place'])} ] ]"]
        out.append(node)
    lines = []
    for n, node in enumerate(out):
        if n < len(out) - 1:
            node[-1] += ","
        lines += node
    # insert_before adds the terminator to every line it is given, so hand it one logical line
    return ["\n".join(lines)]


def contributions(people):
    """Lines for bf:contribution on an edition, one node per (name, role), in the shape rdflib
    writes (no terminator on the last)."""
    out = []
    for n, (name, role) in enumerate(people):
        out.append(["    bf:contribution [ a bf:Contribution ;" if n == 0 else "        [ a bf:Contribution ;",
                    "            bf:agent [ a bf:Agent,",
                    "                        bf:Person ;",
                    f"                    rdfs:label {lit(name)} ] ;",
                    "            bf:role [ a bf:Role ;",
                    f"                    rdfs:label {lit(role)} ] ]"])
    lines = []
    for n, node in enumerate(out):
        if n < len(out) - 1:
            node[-1] += ","
        lines += node
    return ["\n".join(lines)]


def head_contribution(statement, roles):
    """One line for bf:contribution on a work: the people at the head of its entry, as printed,
    with the role or roles the heading gives them. The shape is the one build_ttl.py writes."""
    lines = ["    bf:contribution [ a bf:Contribution ;",
             "            bf:agent [ a bf:Agent,",
             "                        bf:Person ;",
             f"                    rdfs:label {lit(statement)} ] ;"]
    for n, role in enumerate(roles):
        lines += ["            bf:role [ a bf:Role ;" if n == 0 else "                [ a bf:Role ;",
                  f"                    rdfs:label {lit(role)} ]" + ("," if n < len(roles) - 1 else " ]")]
    return "\n".join(lines)


def head_people():
    """The people at the head of an entry that the rules did not read, by the heading that names
    them: {heading: (statement, [role])}. Read from review/authors.jsonl."""
    out = {}
    path = REVIEW / "authors.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                out[row["heading"]] = (row["statement"], {"author": ["author"], "editor": ["editor"], "compiler": ["compiler"],
                                                         "editor and compiler": ["editor", "compiler"]}[row["role"]])
    return out


def stated_contributors():
    """Who each edition's citation and notes credit, and as what: {id: [(name, role)]}, in the
    order printed, each pair once. Read from review/contributors.jsonl."""
    out = collections.defaultdict(list)
    path = REVIEW / "contributors.jsonl"
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                for person in row["names"]:
                    for role in row["roles"]:
                        if (person["name"], role) not in out[row["id"]]:
                            out[row["id"]].append((person["name"], role))
    return out


def apply():
    path = BIB / "abr50.ttl"
    lines = path.read_text(encoding="utf-8").split("\n")
    accepted = collections.defaultdict(dict)
    for line in (REVIEW / "accepted.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            accepted[row["id"]][row["field"]] = row
    with open(BIB / "abr50_entries.csv", encoding="utf-8", newline="") as f:
        heads = {r["id"]: r for r in csv.DictReader(f)}
    with open(BIB / "abr50_instances.csv", encoding="utf-8", newline="") as f:
        units = list(csv.DictReader(f))
    lead = {}
    for u in units:
        lead.setdefault(u["entry"], u)

    stats, skipped, removed_authors, removed_origins = collections.Counter(), [], [], []
    credited = stated_contributors()
    at_head = head_people()
    repeated = repeated_headings(heads)

    index = None

    def find(subject):
        nonlocal index
        if index is None:
            index = {lines[i].split(" ", 1)[0]: i for i in blocks(lines)}
        start = index.get(subject)
        if start is None:
            return None
        end = start
        while not lines[end].endswith(" ."):
            end += 1
        return start, end

    def changed():
        nonlocal index
        index = None

    # ---- editions
    def statement(start, end, opening):
        """Line range [i, j) of the top-level statement that begins with `opening`, or None."""
        for i in range(start + 1, end + 1):
            if lines[i].startswith("    " + opening):
                j = i + 1
                while j <= end and not re.match(r"^ {4}\S", lines[j]):
                    j += 1
                return i, j
        return None

    def binding_after(cite, date_row):
        """The physical description: what the citation prints after the date, as build_ttl.py takes it."""
        rest = cite[date_row["offset"] + len(date_row["value"]):]
        rest = re.sub(r"\{M&M[^}]*\}", "", rest)
        rest = re.sub(r"\s+", " ", rest).strip(" .,")
        return rest if rest and len(rest) < 160 else None

    for u in units:
        got = accepted.get(u["id"], {})
        at = find("wsbi:" + slug(u["id"]))
        if at is None:
            skipped.append(u["id"])
            continue
        start, end = at
        if "title" in got:
            n = set_label(lines, start, end, got["title"]["value"])
            stats["edition titles set"] += 1
            stats["edition titles that changed the file"] += bool(n)
        if "drop_rule_imprint" in got or "replace_rule_imprint" in got:
            # What the rules took for an imprint was part of the title, or a second reading
            # found a different statement and a reviewer did not refute it. The date and the
            # physical description the rules read after it go with it. Take all three out;
            # the reviewed statement is written below.
            for opening in ("bf:provisionActivity ", "bf:originDate ", "bf:hasPart [ a arm:Binding"):
                found = statement(start, end, opening)
                if found:
                    assert found[1] <= end, f"{u['id']}: {opening} is the block's last statement"
                    del lines[found[0]:found[1]]
                    end -= found[1] - found[0]
            stats["rule imprints removed" if "drop_rule_imprint" in got else "rule imprints replaced after review"] += 1
            changed()
        if "remove_rule_imprint" in got:
            # The rules took part of the entry's title for an imprint. The statement and the
            # year read from it go; the physical description is the item's own and stays.
            for opening in ("bf:provisionActivity ", "bf:originDate "):
                found = statement(start, end, opening)
                if found:
                    assert found[1] <= end, f"{u['id']}: {opening} is the block's last statement"
                    del lines[found[0]:found[1]]
                    end -= found[1] - found[0]
            stats["rule imprints removed after review"] += 1
            changed()
        # A copyright year is not when an edition was published. Where the publication date
        # printed before it has no full year ("[197?], ©1959"), the rules gave the copyright
        # year as the date of origin; an edition dated only to a decade has none.
        found, origin = statement(start, end, "bf:provisionActivity "), statement(start, end, "bf:originDate ")
        if found and origin:
            printed = next((m.group(1) for i in range(*found) for m in [re.search(r'bf:date "([^"]*)"', lines[i])] if m), None)
            given = re.search(r'bf:originDate "(\d{4})"', lines[origin[0]])
            if given and origin_is_copyright_year(printed, given.group(1)):
                assert origin[1] <= end, f"{u['id']}: the date of origin is the block's last statement"
                del lines[origin[0]:origin[1]]
                end -= origin[1] - origin[0]
                removed_origins.append({"id": u["id"], "removed": given.group(1), "date_printed": printed,
                                        "reason": "the copyright year, printed after a publication date with no full year"})
                stats["dates of origin that were a copyright year removed"] += 1
                changed()
        issue = u["sec"] == "C" or bool(u["periodical"])
        date = got.get("date")
        year = year_of(date["value"]) if date else None
        if issue and (u["place"] or u["publisher"]):
            # An issue of a periodical prints no imprint. Where its title has a colon in it
            # ("Rat: Subterranean News"), the rules took the two halves for place and publisher.
            found = statement(start, end, "bf:provisionActivity ")
            if found and any("bf:agent " in lines[i] or "bf:place " in lines[i] for i in range(*found)):
                assert found[1] <= end, f"{u['id']}: the publication statement is the block's last"
                del lines[found[0]:found[1]]
                end -= found[1] - found[0]
                stats["imprints removed from periodical issues"] += 1
                changed()
            if year is None and YEAR.search(u["year"] or u["date"] or ""):
                year = YEAR.search(u["year"] or u["date"]).group(1)
        has_statement = statement(start, end, "bf:provisionActivity ") is not None
        new, binding = [], None
        if not has_statement and "imprint" in got and date:
            new = provision(got["imprint"]["value"], date["value"])
            binding = binding_after(re.sub(r"\s+", " ", u["cite"]).strip(), date)
            stats["publication statements added"] += 1
        elif not has_statement and issue and year:
            new = provision([{}], year)                    # an issue: its date, as build_ttl.py writes it
            stats["issue dates added"] += 1
        if year and (new or not issue) and statement(start, end, "bf:originDate ") is None:
            new = [f"    bf:originDate {lit(year)}"] + new
            stats["dates of origin added"] += 1
        if new:
            insert_before(lines, start, end, ["bf:title ", "dcterms:"], new)
            changed()
            start, end = find("wsbi:" + slug(u["id"]))
        if binding and statement(start, end, "bf:hasPart [ a arm:Binding") is None:
            insert_before(lines, start, end, ["bf:identifiedBy ", "bf:instanceOf ", "bf:note ", "bf:originDate "],
                          ["    bf:hasPart [ a arm:Binding ;\n            bf:note [ a bf:Note ;\n"
                           "                    arm:hasType armnote:descriptiveNote ;\n"
                           f"                    rdf:value {lit(binding + '.')} ] ]"])
            stats["physical descriptions added"] += 1
            changed()
        # The people the edition's citation and notes credit. Whatever is there is replaced, so
        # that a reading withdrawn later goes out of the file as well.
        start, end = find("wsbi:" + slug(u["id"]))
        found = statement(start, end, "bf:contribution ")
        if found:
            assert found[1] <= end, f"{u['id']}: the contributions are the block's last statement"
            del lines[found[0]:found[1]]
            end -= found[1] - found[0]
            changed()
        if credited.get(u["id"]):
            insert_before(lines, start, end, ["bf:copyrightDate ", "bf:hasPart ", "bf:identifiedBy ", "bf:instanceOf "],
                          contributions(credited[u["id"]]))
            stats["editions given their contributors"] += 1
            stats["contributions written on editions"] += len(credited[u["id"]])
            changed()
        # Where the citation says the edition is posted. The bibliography prints this for its own
        # earlier versions (I12a to I12d) and for nothing else.
        posted = posted_at(u["cite"])
        if posted:
            start, end = find("wsbi:" + slug(u["id"]))
            want = f"    bf:electronicLocator <{posted}>"
            found = statement(start, end, "bf:electronicLocator ")
            if found is None:
                insert_before(lines, start, end, ["bf:hasPart ", "bf:identifiedBy ", "bf:instanceOf "], [want])
                changed()
            elif lines[found[0]][:-2] != want:        # the citation was corrected since: it decides
                assert found[1] - found[0] == 1, f"{u['id']}: unexpected bf:electronicLocator"
                lines[found[0]] = want + lines[found[0]][-2:]
                changed()
            stats["editions given the address their citation says they are posted at"] += 1

    # ---- works
    for entry, head in heads.items():
        at = find("wsbw:" + slug(entry))
        if at is None:
            skipped.append("work:" + entry)
            continue
        start, end = at
        first = lead[entry]
        title = None
        if "work:" + entry in accepted and "title" in accepted["work:" + entry]:
            title = accepted["work:" + entry]["title"]["value"]
        elif not int(head["lettered"]) and "title" in accepted.get(first["id"], {}) \
                and not (first["sec"] == "C" or first["periodical"]):
            title = accepted[first["id"]]["title"]["value"]            # one edition: the work is named as it is
        if title:
            n = set_label(lines, start, end, title)
            stats["work titles set"] += 1
            stats["work titles that changed the file"] += bool(n)
        serial = accepted.get(first["id"], {}).get("periodical", {}).get("value")
        if serial and not any(lines[i].startswith("    bf:partOf") for i in range(start, end + 1)):
            insert_before(lines, start, end, ["dcterms:"], [
                "    bf:partOf [ a bf:Serial,\n                bf:Work ;\n            rdfs:label " + lit(serial) + " ]"])
            stats["periodical titles added"] += 1
            changed()
            start, end = find("wsbw:" + slug(entry))
        if head["sec"] in AUTHOR_SECTIONS:
            found = statement(start, end, "bf:contribution ")
            if not found and repeated[entry] in at_head:
                # The rules read nobody at the head of this entry, or of the one it repeats; a
                # reader did, and the reading passed the check (contributors.check_author).
                who, roles = at_head[repeated[entry]]
                insert_before(lines, start, end, ["bf:hasInstance ", "bf:identifiedBy "], [head_contribution(who, roles)])
                stats["works given the people at the head of their entry"] += 1
                lines[:] = "\n".join(lines).split("\n")       # what was inserted is one string of several lines
                changed()
                start, end = find("wsbw:" + slug(entry))
                found = statement(start, end, "bf:contribution ")
            if found:
                names = [m.group(1) for i in range(*found)
                         for m in [re.match(r'^ {20}rdfs:label "(.*)" \] ;$', lines[i])] if m]
                assert len(names) == 1 and found[1] <= end, f"{entry}: unexpected contribution"
                name = names[0].replace('\\"', '"').replace("\\\\", "\\")
                if not author_is_printed(name, repeated[entry]):
                    del lines[found[0]:found[1]]
                    removed_authors.append({"entry": entry, "author": name,
                                            "heading_repeated": repeated[entry][:80]})
                    changed()
                    start, end = find("wsbw:" + slug(entry))
                else:
                    stats["authors printed in the heading the entry repeats"] += 1
        cite = "    dcterms:bibliographicCitation " + lit(head["heading"])
        present = [i for i in range(start, end + 1) if lines[i].startswith("    dcterms:bibliographicCitation ")]
        if present:
            lines[present[0]] = cite + lines[present[0]][-2:]
        else:
            insert_before(lines, start, end, ["dcterms:replaces"], [cite])
            stats["entry headings added"] += 1
            changed()

    # ---- the dataset's own description
    text = "\n".join(lines)
    # The description says what has and has not been reviewed, so it is set whole each time.
    head = text.index("wsb:abr50 a void:Dataset ;")
    described = re.search(r'\n    dcterms:description "(?:[^"\\]|\\.)*" ;', text[head:head + 6000])
    assert described, "the dataset node has no description"
    text = text[:head + described.start()] + "\n    dcterms:description " + lit(DESCRIPTION) + " ;" \
        + text[head + described.end():]
    # The rendering is made from version 5.0, which has a record of its own here. That record says
    # where the bibliography is published; the rendering names the record.
    text, record_changes = with_record(text)
    stats["the record of version 5.0, written whole"] = 1
    stats["changes made for that record"] = len(record_changes)
    today = datetime.date.today().isoformat()
    if "    dcterms:modified " in text:
        text = re.sub(r'    dcterms:modified "[^"]*"\^\^xsd:date ;',
                      f'    dcterms:modified "{today}"^^xsd:date ;', text, count=1)
    else:
        text = text.replace(f"    dcterms:source {EDITION_50} ;",
                            f'    dcterms:modified "{today}"^^xsd:date ;\n'
                            f"    dcterms:source {EDITION_50} ;", 1)

    # ---- the text must parse before it is written, and says how many triples it holds
    from rdflib import Graph
    g = Graph()
    g.parse(data=text, format="turtle")
    text = re.sub(r"    void:triples \d+ ;", f"    void:triples {len(g)} ;", text, count=1)
    path.write_text(text, encoding="utf-8")
    fields = collections.Counter(field for got in accepted.values() for field in got)
    # Once an author is out of the file a later run cannot see that it was there, so the
    # record of what was removed is kept and added to, never rebuilt.
    log = REVIEW / "authors_removed.jsonl"
    record = {}
    if log.exists():
        record = {r["entry"]: r for r in map(json.loads, log.read_text(encoding="utf-8").splitlines())}
    for row in removed_authors:
        record.setdefault(row["entry"], dict(row, date=today))
    log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in record.values()), encoding="utf-8")
    # The same for dates of origin taken out: a later run finds nothing to remove.
    origins_log = REVIEW / "origin_dates_removed.jsonl"
    origins = {}
    if origins_log.exists():
        for line in origins_log.read_text(encoding="utf-8").splitlines():
            if line.strip():
                row = json.loads(line)
                origins[row["id"]] = row
    for row in removed_origins:
        origins.setdefault(row["id"], dict(row, date=today))
    origins_log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in origins.values()), encoding="utf-8")
    report = {
        "date": today, "triples": len(g),
        # what the file now holds from the review, however many runs it took to get there
        "in_file": {"entry headings": len(heads), "reviewed titles": fields["title"],
                    "reviewed publication statements": fields["imprint"], "reviewed periodical titles": fields["periodical"],
                    "rule imprints replaced": fields["drop_rule_imprint"],
                    "imprints read a second time": sum(1 for got in accepted.values() if "changed" in got.get("imprint", {})),
                    "of those, replaced": fields["replace_rule_imprint"],
                    "of those, removed": fields["remove_rule_imprint"]},
        # what this run did; a second run sets the same values again and adds nothing
        "this_run": dict(sorted(stats.items())),
        "authors_removed": len(record),
        "dates_of_origin_removed": len(origins),
        "blocks_not_found": skipped,
    }
    (REVIEW / "apply_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report
