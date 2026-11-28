"""Final gate: structural checks on everything the pipeline wrote.

Fails (non-zero exit) if any check fails, so a broken layer cannot be published.
"""
import json
import sys
from pathlib import Path

from pyshacl import validate as shacl
from rdflib import BNode, RDF, RDFS, URIRef

from .common import BF, SKOS, WSBV, load, new_graph
from .extract import load_items


def run(data_path, out_dir):
    out_dir = Path(out_dir)
    problems = []

    linked = load(out_dir / "build" / "data.linked.ttl")
    for cls in (BF.Agent, BF.Place, BF.Role):
        blank = [n for n in set(linked.subjects(RDF.type, cls)) if isinstance(n, BNode)]
        if blank:
            problems.append(f"{len(blank)} blank {cls.rsplit('/', 1)[-1]} nodes left in the linked graph")
    source = load(data_path)
    for cls in (BF.Item, BF.Instance, BF.Work):
        a, b = set(source.subjects(RDF.type, cls)), set(linked.subjects(RDF.type, cls))
        if a != b:
            problems.append(f"{cls.rsplit('/', 1)[-1]} resources differ between data.ttl and the linked graph")

    evidence = load(out_dir / "evidence.ttl")
    links = load(out_dir / "links.ttl")
    notes = {i["uri"]: i["note"] for i in load_items(data_path)}
    for node, quote in evidence.subject_objects(WSBV.sourceQuote):
        item = evidence.value(node, URIRef("http://www.w3.org/ns/prov#wasDerivedFrom"))
        offset = evidence.value(node, WSBV.sourceOffset)
        note = notes.get(str(item), "")
        if offset is None or note[int(offset):int(offset) + len(str(quote))] != str(quote):
            problems.append(f"{node}: source quote does not match the note at its offset")

    # The bibliography's entities: each URI its statements name is described in the same graph.
    known = set(linked.subjects()) | set(evidence.subjects())
    book_path = out_dir / "build" / "abr50.linked.ttl"
    named = 0
    if book_path.exists():
        book = load(book_path)
        described = set(book.subjects(RDFS.label, None))
        used = {o for p in (BF.agent, BF.place, BF.role) for o in book.objects(None, p) if isinstance(o, URIRef)}
        named = len(used)
        if used - described:
            problems.append(f"{len(used - described)} entities named in the bibliography have no label there")
        known |= set(book.subjects())
    else:
        problems.append("build/abr50.linked.ttl is missing: the bibliography stage did not run")
    dangling = {o for g in (evidence, links) for o in g.objects(None, BF.agent) if o not in known}
    dangling |= {s for s in links.subjects(SKOS.exactMatch) if s not in known}
    dangling |= {s for s in links.subjects(SKOS.closeMatch) if s not in known}
    if dangling:
        problems.append(f"{len(dangling)} references to entities that are not described anywhere")

    # Limitation series, and impressions, issues, states and variants: each quotes a note that
    # its edition carries, at the offset it gives, and each copy tied to one is tied by a
    # passage of its own note.
    read, checked = [], {}
    for name in ("series", "impressions"):
        path = out_dir / f"{name}.ttl"
        layer = load(path) if path.exists() else new_graph()
        read.append(layer)
        if not path.exists():
            problems.append(f"{name}.ttl is missing: the {name} stage did not run")
        checked[name] = 0
        for node, quote in layer.subject_objects(WSBV.sourceQuote):
            offset = int(layer.value(node, WSBV.sourceOffset))
            whole = layer.value(node, WSBV.sourceNote)
            if whole is not None:                                    # read from a note on a bibliography entry
                checked[name] += 1
                edition = layer.value(node, WSBV.subdivisionOf)
                carried = book_path.exists() and any(str(book.value(n, RDF.value)) == str(whole)
                                                     for n in book.objects(edition, BF.note))
                if str(whole)[offset:offset + len(str(quote))] != str(quote) or not carried:
                    problems.append(f"{node}: the passage is not in a note of its edition at its offset")
            else:                                                    # a tie, read from the copy's own note
                item = layer.value(node, WSBV.assigns) or layer.value(node, RDF.subject)
                note = notes.get(str(item), "")
                if note[offset:offset + len(str(quote))] != str(quote):
                    problems.append(f"{node}: source quote does not match the note at its offset")
        for node, edition in layer.subject_objects(WSBV.subdivisionOf):
            if book_path.exists() and (edition, RDF.type, BF.Instance) not in book:
                problems.append(f"{node}: is of an edition the bibliography does not have")

    both = new_graph()
    for g in (evidence, links, *read):
        for t in g:
            both.add(t)
    shapes = load(out_dir / "shapes.ttl")
    conforms, _, text = shacl(both, shacl_graph=shapes, inference="none")
    if not conforms:
        problems.append("SHACL: " + text[:1500])

    return {"ok": not problems, "problems": problems, "bibliography_entities_named": named, "series_checked": checked["series"],
            "impressions_issues_states_and_variants_checked": checked["impressions"],
            "source_quotes_checked": len(list(evidence.subject_objects(WSBV.sourceQuote)))}


if __name__ == "__main__":
    result = run(sys.argv[1], sys.argv[2])
    print(json.dumps(result, indent=1))
    sys.exit(0 if result["ok"] else 1)
