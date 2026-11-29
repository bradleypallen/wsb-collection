"""The dataset is described with ARM 1.0, and nothing of ARM 0.1 is left.

ARM 1.0 (March 2021) replaced the three 0.1 ontologies with one, dropped the activity classes in
favour of bf:Contribution with a role, and types a note or an enclosure with arm:hasType and a
concept. ARM_MIGRATION.md has the mapping; these tests hold the shapes that came out of it.
"""
import importlib.util
import re
from pathlib import Path

from pyshacl import validate as shacl
from rdflib import Graph, Namespace, RDF, RDFS, URIRef

from enrich.common import ARM, ARMNOTE, BF, RBMS, SKOS, WSBV

REPO = Path(__file__).resolve().parents[1]
BASE = "https://wsburroughs.link/data/"
ROLE = Namespace(BASE + "Role/")
AGENT = Namespace(BASE + "Agent/")
OLD = re.compile(r"w3id\.org/arm/(core|activity|custodial_history|award)/|arm:DescriptiveNote|arma:|armc:")


def evidence(out):
    return Graph().parse(out / "evidence.ttl")


def test_no_file_of_the_dataset_names_arm_0_1(out):
    for path in (REPO / "data.ttl", REPO / "bibliography" / "abr50.ttl", REPO / "vocab.ttl", REPO / "shapes.ttl",
                 out / "evidence.ttl", out / "series.ttl", out / "impressions.ttl", out / "links.ttl",
                 out / "build" / "data.linked.ttl"):
        found = OLD.findall(path.read_text(encoding="utf-8"))
        assert not found, f"{path.name}: {len(found)} uses of ARM 0.1"


def test_a_descriptive_note_is_a_note_of_that_type():
    g = Graph().parse(REPO / "data.ttl")
    notes = set(g.subjects(ARM.hasType, ARMNOTE.descriptiveNote))
    items = set(g.subjects(RDF.type, BF.Item))
    assert len(notes) > 300 and all((n, RDF.type, BF.Note) in g for n in notes)
    assert all(any((n, ARM.hasType, ARMNOTE.descriptiveNote) in g for n in g.objects(i, BF.note)) for i in items)


def test_converting_twice_changes_nothing_more():
    spec = importlib.util.spec_from_file_location("arm10", REPO / "bibliography" / "scripts" / "arm10.py")
    arm10 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(arm10)
    old = ("@prefix arm: <https://w3id.org/arm/core/ontology/0.1/> .\n\n<x> bf:note [ a bf:Note,\n"
           "                arm:DescriptiveNote ;\n            rdf:value \"Fine.\" ] ;\n    void:vocabulary bf:,\n"
           "        <https://w3id.org/arm/activity/ontology/0.1/>,\n        arm: .\n")
    once, done = arm10.convert(old)
    assert done == {"prefix": 1, "notes": 1, "vocabularies": 1} and "void:vocabulary bf:,\n        arm: ." in once
    assert "[ a bf:Note ;\n            arm:hasType armnote:descriptiveNote ;\n            rdf:value" in once
    nothing = {"prefix": 0, "notes": 0, "vocabularies": 0}
    assert arm10.convert(once) == (once, nothing)
    for path in (REPO / "data.ttl", REPO / "bibliography" / "abr50.ttl"):       # and both files are converted
        assert arm10.convert(path.read_text(encoding="utf-8"))[1] == nothing


def test_a_signature_is_an_autograph_on_the_copy_with_its_signer(out):
    g = evidence(out)
    item = URIRef(BASE + "Item/a-descriptive-catalogue-of-the-1")
    signers = set()
    for mark in g.objects(item, ARM.markedBy):
        if (mark, RDF.type, ARM.Autograph) not in g:
            continue
        assert "Signed by Burroughs, Brion Gysin and Miles" in str(g.value(mark, WSBV.sourceQuote))
        for c in g.objects(mark, BF.contribution):
            assert (c, RDF.type, BF.Contribution) in g and g.value(c, BF.role) == ROLE.signer
            signers.add(g.value(c, BF.agent))
    assert signers >= {AGENT["william-s-burroughs"], AGENT["brion-gysin"]} and len(signers) == 3
    # Every mark is on a copy, and none is still described as an activity.
    marks = [m for cls in (ARM.Autograph, ARM.Inscription, ARM.Bookplate, ARM.Annotation, ARM.Marking)
             for m in g.subjects(RDF.type, cls)]
    assert len(marks) > 150 and all(list(g.subjects(ARM.markedBy, m)) for m in marks)
    assert not [t for t in set(g.objects(None, RDF.type)) if "w3id.org/arm" in t and str(t).endswith("Activity")]


def test_an_owner_is_an_event_in_the_copys_custodial_history(out):
    g = evidence(out)
    item = URIRef(BASE + "Item/a-descriptive-catalogue-of-the-2")
    history = g.value(item, ARM.hasItemHistory)
    assert (history, RDF.type, ARM.CustodialHistory) in g
    owners = {}
    for event in g.objects(history, BF.hasPart):
        assert (event, RDF.type, ARM.Event) in g and str(g.value(event, WSBV.basis)) == "presentation copy"
        assert "from Brion Gysin to Richard and Lilia Aaron" in str(g.value(event, WSBV.sourceQuote))
        (c,) = g.objects(event, BF.contribution)                 # one claim, one owner
        assert g.value(c, BF.role) == ROLE["former-owner"]
        owners[g.value(c, BF.agent)] = str(g.value(c, WSBV.agentAsWritten))
    assert owners == {AGENT["richard-aaron"]: "Richard and Lilia Aaron", AGENT["lilia-aaron"]: "Richard and Lilia Aaron"}
    # Every event is in exactly one history, and every history belongs to one copy.
    for event in g.subjects(RDF.type, ARM.Event):
        (history,) = g.subjects(BF.hasPart, event)
        assert len(list(g.subjects(ARM.hasItemHistory, history))) == 1


def test_a_limitation_and_a_jacket_are_typed_with_a_concept(out):
    g = evidence(out)
    notes = set(g.subjects(ARM.hasType, ARMNOTE.limitationNote))
    assert len(notes) > 40 and all((n, RDF.type, BF.Note) in g and list(g.subjects(BF.note, n)) for n in notes)
    jackets = set(g.subjects(ARM.hasType, RBMS.cv00514))
    assert len(jackets) > 20
    assert all((j, RDF.type, ARM.Enclosure) in g and str(g.value(j, RDFS.label)) == "dust jacket" for j in jackets)
    # The address of a term on a copy is the one it had before the terms moved to id.loc.gov.
    record = URIRef(BASE + "Evidence/ali-s-smile-1/term-rbprov36")
    assert g.value(record, RDF.object) == RBMS.cv00176 and str(g.value(record, RDFS.label)) == "Authors' autographs"


def test_each_role_used_in_the_evidence_has_a_record_and_a_relator(out):
    g, links = evidence(out), Graph().parse(out / "links.ttl")
    used = set(g.objects(None, BF.role))
    assert {ROLE.signer, ROLE.inscriber, ROLE.dedicatee, ROLE["former-owner"]} <= used
    for role in used:
        assert (role, RDF.type, BF.Role) in g and g.value(role, RDFS.label), role
        assert list(links.objects(role, SKOS.exactMatch)), role
    assert URIRef("http://id.loc.gov/vocabulary/relators/sgn") in set(links.objects(ROLE.signer, SKOS.exactMatch))
    assert URIRef("https://w3id.org/arm/vocabularies/1.0/relator/dealer") in set(links.objects(ROLE.dealer, SKOS.exactMatch))


def test_the_shapes_refuse_a_signature_with_no_signer_and_an_owner_with_no_basis():
    shapes = Graph().parse(REPO / "shapes.ttl")
    prefixes = """@prefix arm: <https://w3id.org/arm/ontology/1.0/> . @prefix bf: <http://id.loc.gov/ontologies/bibframe/> .
        @prefix wsbv: <https://wsburroughs.link/vocab/> . @prefix prov: <http://www.w3.org/ns/prov#> .
        @prefix wsbr: <https://wsburroughs.link/data/Role/> . @prefix e: <https://wsburroughs.link/data/Evidence/x/> .
        @prefix wsbit: <https://wsburroughs.link/data/Item/> . @prefix wsba: <https://wsburroughs.link/data/Agent/> .
        """
    source = ('prov:wasDerivedFrom wsbit:x ; prov:wasGeneratedBy <https://wsburroughs.link/data/Run/rules> ; '
              'wsbv:sourceQuote "Signed by Burroughs" ; wsbv:sourceOffset 0')
    good = prefixes + f"""
        wsbit:x arm:markedBy e:signature-1 ; arm:hasItemHistory e:custodial-history .
        e:custodial-history a arm:CustodialHistory ; bf:hasPart e:ownership-1 .
        e:signature-1 a arm:Autograph ; {source} ; bf:contribution e:signer .
        e:signer a bf:Contribution ; bf:role wsbr:signer ; bf:agent wsba:william-s-burroughs .
        e:ownership-1 a arm:Event ; {source} ; wsbv:basis "personal copy" ; bf:contribution e:owner .
        e:owner a bf:Contribution ; bf:role wsbr:former-owner ; bf:agent wsba:william-s-burroughs .
        """
    assert shacl(Graph().parse(data=good, format="turtle"), shacl_graph=shapes)[0]
    for broken in (good.replace(" ; bf:contribution e:signer", ""), good.replace(' ; wsbv:basis "personal copy"', ""),
                   good.replace("bf:role wsbr:signer ; ", ""), good.replace("arm:markedBy e:signature-1 ; ", ""),
                   good.replace(" ; bf:hasPart e:ownership-1", "")):
        assert broken != good
        assert not shacl(Graph().parse(data=broken, format="turtle"), shacl_graph=shapes)[0]
