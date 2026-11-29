"""Step 3c. Turn verified assertions into RDF (evidence.ttl).

Uses ARM and BIBFRAME terms where they exist and wsbv: terms where they do not
(see vocab.ttl, which records each gap). Every node says which span of which
note it was read from and which run produced it.
"""
import datetime
import json
import sys
from pathlib import Path

from rdflib import Literal, Namespace, RDF, RDFS, URIRef, XSD

from .common import (ARM, ARMA, ARMC, BF, DCT, PROV, RBPROV, WSBD, WSBV, edition_records, load, new_graph, write)

RBPUB = Namespace("https://w3id.org/arm/core/vocabularies/rbms_printing_and_publishing/")
HOUSING_CLASS = {"slipcase": ARM.SlipCase, "dust jacket": ARM.DustJacket, "frame": ARM.Frame,
                 "mount": ARM.Mount}
COPY_TERM = {
    "presentation copy": RBPROV.rbprov42, "association copy": RBPROV.rbprov21,
    "author's copy": RBPROV.rbprov22, "proof": RBPUB.rbpri124,
    "uncorrected proof": RBPUB.rbpri245, "advance copy": RBPUB.rbpub22,
    "review copy": RBPUB.rbpub25, "made-up copy": RBPUB.rbpub178,
}
AUTOGRAPHS, AUTHORS_AUTOGRAPHS = RBPROV.rbprov37, RBPROV.rbprov36
INSCRIPTIONS, AUTHORS_INSCRIPTIONS = RBPROV.rbprov40, RBPROV.rbprov38
BOOKPLATES = RBPROV.rbprov19
MARK_CLASS = {"drawing": ARM.Marking, "bookplate": ARM.Label}


def build(data_path, out_dir):
    out_dir = Path(out_dir)
    with open(out_dir / "extractions" / "accepted.jsonl", encoding="utf-8") as f:
        records = [json.loads(line) for line in f]
    data = load(data_path)
    g = new_graph()
    g.bind("rbpub", RBPUB)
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

    def activity(parent, suffix, cls, a, as_written=None):
        act = URIRef(f"{parent}/{suffix}")
        g.add((parent, ARMA.hasActivity, act))
        g.add((act, RDF.type, cls))
        agent(act, a, as_written)
        return act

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
            node = base(rec, [ARMA.SignerActivity])
            g.add((it, ARMA.hasActivity, node))
            agent(node, ag.get("signer"), v.get("as_written"))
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
                activity(node, "inscriber", ARMA.InscriberActivity, ag["inscriber"], v.get("as_written"))
            recips = ([ag["recipient"]] if ag.get("recipient") else []) + ag.get("recipients", [])
            for n, a in enumerate(recips, 1):
                activity(node, f"addressee-{n}", ARMA.AddresseeActivity, a)
            if v.get("recipient_text"):
                activity(node, "addressee-1", ARMA.AddresseeActivity, None, v["recipient_text"])
            by_author = ag.get("inscriber", {}).get("label") in contributors(rec["item"])
            genre.setdefault((it, AUTHORS_INSCRIPTIONS if by_author else INSCRIPTIONS), []).append(node)

        elif facet == "annotation":
            node = base(rec, [MARK_CLASS.get(v["kind"], ARM.Inscription)])
            g.add((it, ARM.markedBy, node))
            g.add((node, WSBV.markKind, Literal(v["kind"])))
            if v.get("text"):
                g.add((node, RDF.value, Literal(v["text"])))
            if ag.get("by"):
                cls = ARMA.ArtistActivity if v["kind"] == "drawing" else ARMA.InscriberActivity
                activity(node, "by", cls, ag["by"], v.get("as_written"))
            if v["kind"] == "bookplate":
                genre.setdefault((it, BOOKPLATES), []).append(node)

        elif facet == "limitation":
            node = base(rec, [BF.Note, ARM.LimitationNote])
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
                g.add((it, ARMC.hasCustodialHistory, histories[it]))
                g.add((histories[it], RDF.type, ARMC.CustodialHistory))
            if facet == "ownership":
                node = base(rec, [ARMC.Ownership])
                activity(node, "owner", ARMC.OwnerActivity, ag.get("owner"), v.get("as_written"))
                if v.get("basis"):
                    g.add((node, WSBV.basis, Literal(v["basis"])))
            else:
                node = base(rec, [ARMC.Transfer])
                activity(node, "from", ARMC.TransfererActivity, ag.get("source"))
                if ag.get("source_org"):
                    activity(node, "dealer", ARMC.DealerActivity, ag["source_org"])
                if v.get("when"):
                    g.add((node, BF.date, Literal(v["when"])))
            g.add((histories[it], BF.hasPart, node))

        elif facet == "laid_in":
            node = base(rec, [BF.Note, WSBV.LaidInNote])
            g.add((it, BF.note, node))
            g.add((node, RDF.value, Literal(rec["span"])))

        elif facet == "housing":
            node = base(rec, [HOUSING_CLASS.get(v["type"], ARM.Enclosure)])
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
            term = COPY_TERM[v["type"]]
            g.add((it, BF.genreForm, term))
            g.add((node, RDF.subject, it))
            g.add((node, RDF.predicate, BF.genreForm))
            g.add((node, RDF.object, term))
            g.add((node, RDFS.label, Literal(v["type"])))

    # provenance-evidence terms that follow from the assertions above
    derive = WSBD["Run/derive"]
    g.add((derive, RDF.type, PROV.Activity))
    g.add((derive, RDFS.label, Literal("Provenance-evidence terms derived from accepted assertions")))
    for n, ((it, term), nodes) in enumerate(sorted(genre.items()), 1):
        g.add((it, BF.genreForm, term))
        st = WSBD[f"Evidence/{str(it).rsplit('/', 1)[-1]}/term-{str(term).rsplit('/', 1)[-1]}"]
        g.add((st, RDF.type, RDF.Statement))
        g.add((st, RDF.subject, it))
        g.add((st, RDF.predicate, BF.genreForm))
        g.add((st, RDF.object, term))
        g.add((st, PROV.wasGeneratedBy, derive))
        for node in nodes:
            g.add((st, PROV.wasDerivedFrom, node))

    write(g, out_dir / "evidence.ttl")
    return {"triples": len(g), "assertions": len(records), "new_agents": len(minted),
            "items": len({r["item"] for r in records})}


if __name__ == "__main__":
    print(build(sys.argv[1], sys.argv[2]))
