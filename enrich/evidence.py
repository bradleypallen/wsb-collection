"""Step 3c. Turn verified assertions into RDF (evidence.ttl).

Uses ARM 1.0 and BIBFRAME terms where they exist and wsbv: terms where they do not (see
vocab.ttl; ONTOLOGY.md says what each was needed for). Every node says which span of which note it was read from
and which run produced it.

The shapes are ARM 1.0's (ARM_MIGRATION.md has the decisions):

  a signature      an arm:Autograph the copy is arm:markedBy, with the signer as contributor
  an inscription   an arm:Inscription, with its inscriber and the person it is to as contributors
  another mark     arm:Bookplate, arm:Annotation, arm:Autograph or arm:Marking, by what the note calls it
  ownership        an arm:Event in the copy's arm:CustodialHistory, with the former owner as contributor
  a limitation     a bf:Note typed with ARM's limitation-note concept
  housing          an arm:Enclosure, typed with an RBMS term where there is one; arm:Frame; arm:Mount

Who did what is a bf:Contribution with a role, as in the rest of the dataset. Each role is a
record under /data/Role/ and links.py ties it to its relator term (reconciliation/roles.csv).
"""
import datetime
import json
import sys
from pathlib import Path

from rdflib import Literal, RDF, RDFS, URIRef, XSD

from .common import (ARM, ARMNOTE, BF, DCT, PROV, RBMS, WSBD, WSBV, edition_records, load, new_graph, slugify, write)

# Housing: the class, and the RBMS term that types an enclosure where the note's word has one.
HOUSING_CLASS = {"frame": ARM.Frame, "mount": ARM.Mount}
HOUSING_TYPE = {"dust jacket": RBMS.cv00514, "slipcase": RBMS.cv00737}
# Kinds of copy, as RBMS terms. The second value is the name the term had at ARM 0.1's address:
# it is part of an evidence record's own address (…/term-rbprov36) and so is kept.
COPY_TERM = {
    "presentation copy": (RBMS.cv01761, "rbprov42"), "association copy": (RBMS.cv00148, "rbprov21"),
    "author's copy": (RBMS.cv00149, "rbprov22"), "proof": (RBMS.cv00774, "rbpri124"),
    "uncorrected proof": (RBMS.cv02001, "rbpri245"), "advance copy": (RBMS.cv00052, "rbpub22"),
    "review copy": (RBMS.cv01421, "rbpub25"), "made-up copy": (RBMS.cv01337, "rbpub178"),
}
# These five follow from other facts and have no word of the note's, so the third value is the
# term's own label at id.loc.gov, which the record of the term on a copy carries for a reader.
AUTOGRAPHS, AUTHORS_AUTOGRAPHS = (RBMS.cv00177, "rbprov37", "Autographs"), (RBMS.cv00176, "rbprov36", "Authors' autographs")
INSCRIPTIONS = (RBMS.cv00180, "rbprov40", "Inscriptions")
AUTHORS_INSCRIPTIONS = (RBMS.cv00179, "rbprov38", "Authors' inscriptions")
BOOKPLATES = (RBMS.cv00138, "rbprov19", "Bookplates")
# A mark by what the note calls it, and what the person who made it is to it.
MARK_CLASS = {"drawing": ARM.Marking, "bookplate": ARM.Bookplate, "ownership signature": ARM.Autograph,
              "notation": ARM.Annotation, "correction": ARM.Annotation}
MARK_ROLE = {"drawing": "artist", "ownership signature": "signer"}
# The roles people play on a copy. Each is a term of a relator list (reconciliation/roles.csv).
ROLES = ("signer", "inscriber", "dedicatee", "annotator", "artist", "former owner", "transferer", "dealer")


def build(data_path, out_dir):
    out_dir = Path(out_dir)
    with open(out_dir / "extractions" / "accepted.jsonl", encoding="utf-8") as f:
        records = [json.loads(line) for line in f]
    data = load(data_path)
    g = new_graph()
    today = datetime.date.today().isoformat()
    item_uri = lambda slug: WSBD[f"Item/{slug}"]

    runs = {"rules": WSBD["Run/rules"], "llm": WSBD["Run/llm"]}
    g.add((runs["rules"], RDF.type, PROV.Activity))
    g.add((runs["rules"], RDFS.label, Literal("Rule-based extraction from item notes (enrich/extract.py)")))
    g.add((runs["llm"], RDF.type, PROV.Activity))
    g.add((runs["llm"], RDFS.label, Literal(
        "Language-model extraction from item notes, kept only where the automated verifier "
        "and an independent review pass found no fault")))
    for r in runs.values():
        g.add((r, DCT.date, Literal(today, datatype=XSD.date)))

    minted = set()

    def describe(a):
        """Agents first met in a note (not in data.ttl) are described here."""
        if a.get("new") and a["uri"] not in minted:
            minted.add(a["uri"])
            u = URIRef(a["uri"])
            g.add((u, RDF.type, BF.Agent))
            # What kind of agent it is, as far as the name says: a name with "Books", "Press" or
            # the like in it is a body, any other a person (verify.ORG_WORDS).
            if a.get("kind") in ("person", "organization"):
                g.add((u, RDF.type, BF.Person if a["kind"] == "person" else BF.Organization))
            g.add((u, RDFS.label, Literal(a["label"])))
            g.add((u, WSBV.mintedFrom, Literal("item note")))

    def agent(node, a, as_written=None):
        """Link node to an agent; keep the written form when it differs or is all we have."""
        if a and a.get("uri"):
            g.add((node, BF.agent, URIRef(a["uri"])))
            describe(a)
        unresolved = not (a and a.get("uri"))
        written = as_written or (a["label"] if a else None)
        if written and (unresolved or written != a["label"]):
            g.add((node, WSBV.agentAsWritten, Literal(written)))

    def base(rec, classes):
        node = WSBD["Evidence/" + rec["id"]]
        for c in classes:
            g.add((node, RDF.type, c))
        g.add((node, WSBV.sourceQuote, Literal(rec["span"])))
        g.add((node, WSBV.sourceOffset, Literal(rec["offset"], datatype=XSD.integer)))
        g.add((node, PROV.wasDerivedFrom, item_uri(rec["item"])))
        for m in rec["method"].split("+"):
            g.add((node, PROV.wasGeneratedBy, runs[m]))
        if rec.get("stated_by"):
            if rec["stated_by"].get("uri"):
                describe(rec["stated_by"])
                g.add((node, WSBV.statedBy, URIRef(rec["stated_by"]["uri"])))
        if rec["value"].get("certainty"):
            g.add((node, WSBV.certainty, Literal(rec["value"]["certainty"])))
        return node

    used = set()

    def contribution(parent, suffix, role, a, as_written=None):
        """Who did something to or with `parent`, and as what: a bf:Contribution with a role."""
        node = URIRef(f"{parent}/{suffix}")
        g.add((parent, BF.contribution, node))
        g.add((node, RDF.type, BF.Contribution))
        g.add((node, BF.role, WSBD["Role/" + slugify(role)]))
        used.add(role)
        agent(node, a, as_written)
        return node

    genre = {}                                        # (item, term) -> evidence nodes

    def contributors(slug):
        names = set()
        it = item_uri(slug)
        for inst in edition_records(data, it):
            for res in [inst] + list(data.objects(inst, BF.instanceOf)):
                for c in data.objects(res, BF.contribution):
                    for a in data.objects(c, BF.agent):
                        names.add(str(data.value(a, RDFS.label)))
        return names

    histories = {}
    for rec in records:
        it, v, ag, facet = item_uri(rec["item"]), rec["value"], rec["agents"], rec["facet"]

        if facet == "signature":
            node = base(rec, [ARM.Autograph])
            g.add((it, ARM.markedBy, node))
            contribution(node, "signer", "signer", ag.get("signer"), v.get("as_written"))
            if v.get("date"):
                g.add((node, BF.date, Literal(v["date"])))
            if v.get("location"):
                g.add((node, WSBV.location, Literal(v["location"])))
            by_author = ag.get("signer", {}).get("label") in contributors(rec["item"])
            genre.setdefault((it, AUTHORS_AUTOGRAPHS if by_author else AUTOGRAPHS), []).append(node)

        elif facet == "inscription":
            node = base(rec, [ARM.Inscription])
            g.add((it, ARM.markedBy, node))
            if v.get("text"):
                g.add((node, RDF.value, Literal(v["text"])))
            if v.get("date"):
                g.add((node, BF.date, Literal(v["date"])))
            if v.get("location"):
                g.add((node, WSBV.location, Literal(v["location"])))
            if ag.get("inscriber"):
                contribution(node, "inscriber", "inscriber", ag["inscriber"], v.get("as_written"))
            recips = ([ag["recipient"]] if ag.get("recipient") else []) + ag.get("recipients", [])
            for n, a in enumerate(recips, 1):
                contribution(node, f"addressee-{n}", "dedicatee", a)
            if v.get("recipient_text"):
                contribution(node, "addressee-1", "dedicatee", None, v["recipient_text"])
            by_author = ag.get("inscriber", {}).get("label") in contributors(rec["item"])
            genre.setdefault((it, AUTHORS_INSCRIPTIONS if by_author else INSCRIPTIONS), []).append(node)

        elif facet == "annotation":
            node = base(rec, [MARK_CLASS.get(v["kind"], ARM.Marking)])
            g.add((it, ARM.markedBy, node))
            g.add((node, WSBV.markKind, Literal(v["kind"])))
            if v.get("text"):
                g.add((node, RDF.value, Literal(v["text"])))
            if ag.get("by"):
                contribution(node, "by", MARK_ROLE.get(v["kind"], "annotator"), ag["by"], v.get("as_written"))
            if v["kind"] == "bookplate":
                genre.setdefault((it, BOOKPLATES), []).append(node)

        elif facet == "limitation":
            node = base(rec, [BF.Note])
            g.add((node, ARM.hasType, ARMNOTE.limitationNote))
            g.add((it, BF.note, node))
            g.add((node, RDF.value, Literal(rec["span"])))
            for key, prop in (("designation", WSBV.copyDesignation),
                              ("designation_type", WSBV.designationType)):
                if v.get(key):
                    g.add((node, prop, Literal(v[key])))
            for key, prop in (("series_size", WSBV.seriesSize),
                              ("stated_edition_size", WSBV.statedEditionSize)):
                if v.get(key):
                    g.add((node, prop, Literal(v[key], datatype=XSD.integer)))

        elif facet in ("ownership", "acquisition"):
            if it not in histories:
                histories[it] = WSBD[f"Evidence/{rec['item']}/custodial-history"]
                g.add((it, ARM.hasItemHistory, histories[it]))
                g.add((histories[it], RDF.type, ARM.CustodialHistory))
            # Each claim of ownership, and each change of hands, is an event in the copy's history.
            node = base(rec, [ARM.Event])
            if facet == "ownership":
                contribution(node, "owner", "former owner", ag.get("owner"), v.get("as_written"))
                if v.get("basis"):
                    g.add((node, WSBV.basis, Literal(v["basis"])))
            else:
                contribution(node, "from", "transferer", ag.get("source"))
                if ag.get("source_org"):
                    contribution(node, "dealer", "dealer", ag["source_org"])
                if v.get("when"):
                    g.add((node, BF.date, Literal(v["when"])))
            g.add((histories[it], BF.hasPart, node))

        elif facet == "laid_in":
            node = base(rec, [BF.Note, WSBV.LaidInNote])
            g.add((it, BF.note, node))
            g.add((node, RDF.value, Literal(rec["span"])))

        elif facet == "housing":
            node = base(rec, [HOUSING_CLASS.get(v["type"], ARM.Enclosure)])
            if v["type"] in HOUSING_TYPE:
                g.add((node, ARM.hasType, HOUSING_TYPE[v["type"]]))
            g.add((it, BF.hasPart, node))
            g.add((node, RDFS.label, Literal(v["type"])))
            if v.get("as_issued"):
                g.add((node, WSBV.asIssued, Literal(True)))

        elif facet == "condition":
            node = base(rec, [ARM.PhysicalCondition])
            g.add((it, ARM.hasPhysicalCondition, node))
            g.add((node, RDF.value, Literal(rec["span"])))

        elif facet == "dealer_description":
            node = base(rec, [BF.Note, WSBV.DealerDescription])
            g.add((it, BF.note, node))
            g.add((node, RDF.value, Literal(rec["span"])))
            a = ag.get("attributed_to")
            if a and a.get("uri"):
                describe(a)
                g.add((node, PROV.wasAttributedTo, URIRef(a["uri"])))
            elif a:
                g.add((node, WSBV.agentAsWritten, Literal(a["label"])))

        elif facet == "copy_type":
            node = base(rec, [RDF.Statement])
            term, _ = COPY_TERM[v["type"]]
            g.add((it, BF.genreForm, term))
            g.add((node, RDF.subject, it))
            g.add((node, RDF.predicate, BF.genreForm))
            g.add((node, RDF.object, term))
            g.add((node, RDFS.label, Literal(v["type"])))

    # provenance-evidence terms that follow from the assertions above
    derive = WSBD["Run/derive"]
    g.add((derive, RDF.type, PROV.Activity))
    g.add((derive, RDFS.label, Literal("Provenance-evidence terms derived from accepted assertions")))
    for n, ((it, (term, name, label)), nodes) in enumerate(sorted(genre.items()), 1):
        g.add((it, BF.genreForm, term))
        st = WSBD[f"Evidence/{str(it).rsplit('/', 1)[-1]}/term-{name}"]
        g.add((st, RDF.type, RDF.Statement))
        g.add((st, RDF.subject, it))
        g.add((st, RDF.predicate, BF.genreForm))
        g.add((st, RDF.object, term))
        g.add((st, RDFS.label, Literal(label)))
        g.add((st, PROV.wasGeneratedBy, derive))
        for node in nodes:
            g.add((st, PROV.wasDerivedFrom, node))

    for role in sorted(used):                         # the roles used, as records to link to their relator terms
        node = WSBD["Role/" + slugify(role)]
        g.add((node, RDF.type, BF.Role))
        g.add((node, RDFS.label, Literal(role)))

    write(g, out_dir / "evidence.ttl")
    return {"triples": len(g), "assertions": len(records), "new_agents": len(minted),
            "items": len({r["item"] for r in records})}


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))
