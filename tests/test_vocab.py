"""The terms for an impression, an issue, a state and a variant are defined against an edition and a copy only.

vocab.ttl has two parts. The first holds nineteen terms for what a bibliography tells apart within an edition and
for a copy's place there; none of them is defined by BIBFRAME, ARM, LRMoo or CIDOC CRM, or names one. ONTOLOGY.md
("What these terms attach to") then says what plays each part in the two families, in three tables. This holds:

- the first part of the file to that rule (every statement it makes, not only superclasses, domains and ranges);
- each row of the table for BIBFRAME and ARM to the data: a query says what the row says, has to cover every
  statement the data makes with those terms, and the names in the row's cell have to be that query's, in order;
- each row of the table for LRMoo and CIDOC CRM to what publish/lrmoo.py writes, in the same way: what the data
  says with a term and what the converted data says in the row's terms have to be the same set of statements.

The third column of the first table, what BIBFRAME and ARM lack, is a reading of those ontologies. Nothing here
tests it.

Every local term, in either part, has one label and one definition.
"""
import re
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, RDFS, XSD

from publish import lrmoo
from publish import store as st

REPO = Path(__file__).resolve().parents[1]
WSBV = st.PREFIXES["wsbv"]
SKOS_NOTE = URIRef(st.PREFIXES["skos"] + "scopeNote")
WITHIN_AN_EDITION = ["Impression", "Issue", "State", "Variant", "LimitationSeries", "subdivisionOf", "point", "ordinal",
                     "establishedBy", "inImpression", "inIssue", "inSeries", "inState", "assignmentBasis",
                     "copyDesignation", "designationType", "seriesSize", "designationScheme", "issuedSigned"]
# Listed beside them in ONTOLOGY.md, and outside the nineteen: this dataset's own record of a tie, which leans on PROV.
RECORD_OF_A_TIE = ["SeriesAssignment", "assigns", "toSeries"]
# What carries the terms. No text in the first part of the file may name either family, by prefix, by name, by a
# class word of theirs, by address or by a numbered declaration ("F3 Manifestation").
CARRIERS = (st.PREFIXES["bf"], "https://w3id.org/arm/", lrmoo.LRMOO, lrmoo.CRM)
CARRIER_WORDS = re.compile(
    r"\b(?:bf|bflc|arm|armnote|armrel|lrmoo|crm):\w"
    r"|(?i:bibframe)|\bARM\b|Art and Rare Materials|LRMoo|\bLRM\b|FRBR|CIDOC|\bCRM\b"
    r"|\bInstance\b|\bItem\b|(?i:manifestation)|limitationNote"
    r"|id\.loc\.gov/ontologies|w3id\.org/arm|cidoc-crm\.org|iflastandards\.info"
    r"|\b[EFPR]\d{1,3}[ _][A-Z]")


def vocabulary(text=None):
    return Graph().parse(data=text or (REPO / "vocab.ttl").read_text(encoding="utf-8"), format="turtle")


def parts(text):
    """The two parts of the file, each parsed on its own, so that where a statement is written is what counts."""
    head = text[:text.index("# ==== Part 1.")]
    first, second = text[text.index("# ==== Part 1."):text.index("# ==== Part 2.")], text[text.index("# ==== Part 2."):]
    prefixes = "\n".join(line for line in head.splitlines() if line.startswith("@prefix"))
    return [Graph().parse(data=prefixes + "\n" + part, format="turtle") for part in (first, second)]


def named(g):
    return {str(s)[len(WSBV):] for s in g.subjects() if str(s).startswith(WSBV) and str(s) != WSBV}


def faults(text=None, names=WITHIN_AN_EDITION):
    """Every way the first part says something it may not, or a term of the nineteen leans on something outside them."""
    text = text or (REPO / "vocab.ttl").read_text(encoding="utf-8")
    g, (first, second) = vocabulary(text), parts(text)
    found, ours = [], {URIRef(WSBV + n) for n in names}
    if named(first) != set(names):
        found.append(f"the first part is about {sorted(named(first) ^ set(names))} as well, or not at all")
    if named(second) & set(names):
        found.append(f"the second part says something of {sorted(named(second) & set(names))}")
    for s in set(g.subjects()):
        if isinstance(s, URIRef) and not str(s).startswith(WSBV):
            found.append(f"the file says something of {s}, which is not a term of its own")
        elif isinstance(s, URIRef) and str(s) != WSBV and (s, RDF.type, None) not in g:
            found.append(f"{str(s)[len(WSBV):]}: not declared a class or a property")
    for name in names:
        for p, o in g.predicate_objects(URIRef(WSBV + name)):
            said = p.rsplit("#", 1)[-1].rsplit("/", 1)[-1]
            if isinstance(o, Literal):
                if CARRIER_WORDS.search(str(o)):
                    found.append(f"{name}: its text names what carries it")
            elif str(o).startswith(CARRIERS):
                found.append(f"{name}: {said} {o}")
            elif o not in ours and not str(o).startswith((str(OWL), str(XSD))):
                found.append(f"{name}: {said} is outside the nineteen")
    return found


def section(heading, text=None):
    """One section of ONTOLOGY.md, up to the next heading of its level or above."""
    text = text or (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    start = text.index(f"### {heading}\n")
    return text[start:re.compile(r"^#{2,3} ", re.M).search(text, start + 5).start()]


def table(text, lead):
    """The rows of the table that follows the paragraph opening with `lead`, as lists of cells."""
    body = text[text.index(lead):]
    rows = re.match(r"[^\n]*\n(?:[^|\n][^\n]*\n)*\n((?:\|[^\n]*\n)+)", body).group(1).splitlines()
    assert rows[1].replace(" ", "").strip("|-") == "", lead    # a header and its rule, then the rows
    return [[c.strip() for c in row.strip().strip("|").split("|")] for row in rows[2:]]


def terms(cell):
    return re.findall(r"`wsbv:(\w+)`", cell)


def marked(cell):
    """Everything a cell gives as code: these are the names a row commits itself to."""
    return re.findall(r"`([^`]+)`", cell)


# ---- the table for BIBFRAME and ARM: (terms, the names in the cell, what must be there, what must not) -------------
LEVEL = "?s wsbv:subdivisionOf ?ed"
FOUR = "wsbv:Impression, wsbv:Issue, wsbv:State, wsbv:Variant"
TIES = "wsbv:inImpression|wsbv:inIssue|wsbv:inSeries|wsbv:inState"
NOTE = "?item a bf:Item ; bf:note ?n . ?n a bf:Note ; arm:hasType armnote:limitationNote"
BIBFRAME = [
    (["Impression", "Issue", "State", "Variant", "LimitationSeries"], [],
     [f"?s a wsbv:{c}" for c in ("Impression", "Issue", "State", "Variant", "LimitationSeries")],
     [f"?s a ?c FILTER(?c IN ({FOUR}, wsbv:LimitationSeries)) FILTER NOT EXISTS {{ {LEVEL} }}",
      f"{LEVEL} FILTER NOT EXISTS {{ ?s a ?c FILTER(?c IN ({FOUR})) }}",
      f"{LEVEL} ; a ?c FILTER(STRSTARTS(STR(?c), STR(bf:)) || STRSTARTS(STR(?c), STR(arm:)))",
      "?s a wsbv:LimitationSeries FILTER NOT EXISTS { ?s a wsbv:Issue }"]),
    (["subdivisionOf"], ["bf:Instance"], [LEVEL], [f"{LEVEL} FILTER NOT EXISTS {{ ?ed a bf:Instance }}"]),
    (["point", "ordinal", "establishedBy"], ["bf:originDate"],
     ["?s wsbv:point ?v", "?s wsbv:ordinal ?v", "?s wsbv:establishedBy ?v", f"{LEVEL} ; bf:originDate ?d"],
     [f"?s wsbv:point|wsbv:ordinal|wsbv:establishedBy ?v FILTER NOT EXISTS {{ {LEVEL} }}",
      f"{LEVEL} ; bf:originDate ?d FILTER NOT EXISTS {{ ?s a ?c FILTER(?c IN (wsbv:Impression, wsbv:Issue)) }}",
      f"{LEVEL} FILTER NOT EXISTS {{ ?s rdfs:label ?l ; wsbv:sourceQuote ?q ; prov:wasGeneratedBy ?run }}"]),
    (["inImpression", "inIssue", "inSeries", "inState"], ["bf:Item", "bf:itemOf"],
     ["?item wsbv:inImpression ?s", "?item wsbv:inSeries ?s", "?item wsbv:inState ?s"],
     [f"?item {TIES} ?s FILTER NOT EXISTS {{ {LEVEL} . ?item a bf:Item ; bf:itemOf ?ed }}"]),
    (["assignmentBasis"], ["rdf:Statement", "wsbv:SeriesAssignment"],
     ["?a wsbv:assignmentBasis ?b ; a rdf:Statement ; rdf:predicate wsbv:inImpression",
      "?a wsbv:assignmentBasis ?b ; a rdf:Statement ; rdf:predicate wsbv:inState",
      "?a wsbv:assignmentBasis ?b ; a wsbv:SeriesAssignment ; wsbv:toSeries ?s"],
     ["?a wsbv:assignmentBasis ?b "
      "FILTER NOT EXISTS { ?a a rdf:Statement ; rdf:predicate ?p FILTER(?p IN (wsbv:inImpression, wsbv:inState)) } "
      "FILTER NOT EXISTS { ?a a wsbv:SeriesAssignment ; wsbv:toSeries ?s }",
      "?item wsbv:inImpression|wsbv:inState ?s "
      "FILTER NOT EXISTS { ?a a rdf:Statement ; rdf:subject ?item ; rdf:object ?s ; wsbv:assignmentBasis ?b }",
      "?item wsbv:inSeries ?s "
      "FILTER NOT EXISTS { ?a a wsbv:SeriesAssignment ; wsbv:assigns ?item ; wsbv:toSeries ?s ; wsbv:assignmentBasis ?b }"]),
    (["copyDesignation", "designationType"], ["bf:Note", "armnote:limitationNote"],
     ["?n wsbv:copyDesignation ?v", "?n wsbv:designationType ?v"],
     [f"?n wsbv:copyDesignation|wsbv:designationType ?v FILTER NOT EXISTS {{ {NOTE} }}"]),
    (["seriesSize"], ["bf:Note", "wsbv:LimitationSeries"],
     [f"?n wsbv:seriesSize ?v . {NOTE}", "?n wsbv:seriesSize ?v ; a wsbv:LimitationSeries"],
     [f"?n wsbv:seriesSize ?v FILTER NOT EXISTS {{ {NOTE} }} FILTER NOT EXISTS {{ ?n a wsbv:LimitationSeries }}"]),
    (["designationScheme", "issuedSigned"], ["wsbv:LimitationSeries"],
     ["?s wsbv:designationScheme ?v", "?s wsbv:issuedSigned ?v"],
     ["?s wsbv:designationScheme|wsbv:issuedSigned ?v FILTER NOT EXISTS { ?s a wsbv:LimitationSeries }"]),
]

# ---- the table for LRMoo and CIDOC CRM: (terms, the names in the cell, what the data says, the same converted) ----
UNDER = "lrmoo:R27_materialized|crm:P127_has_broader_term"
TYPED = "crm:P2_has_type ?t . ?t rdfs:label ?v ; crm:P2_has_type"
LRMOO = [
    (["Impression"], ["F32_Item_Production_Event", "P4_has_time-span"],
     "SELECT ?s ?d WHERE { ?s a wsbv:Impression OPTIONAL { ?s bf:originDate ?d } }",
     "SELECT ?s ?d WHERE { ?s a lrmoo:F32_Item_Production_Event "
     "OPTIONAL { ?s crm:P4_has_time-span/crm:P82_at_some_time_within ?d } }"),
    (["Issue", "LimitationSeries"], ["F3_Manifestation", "E99_Product_Type", "F30_Manifestation_Creation"],
     "SELECT ?s ?d WHERE { ?s a wsbv:Issue OPTIONAL { ?s bf:originDate ?d } }",
     "SELECT ?s ?d WHERE { ?s a lrmoo:F3_Manifestation , crm:E99_Product_Type ; crm:P127_has_broader_term ?ed "
     "OPTIONAL { ?c a lrmoo:F30_Manifestation_Creation ; lrmoo:R24_created ?s ; "
     "crm:P4_has_time-span/crm:P82_at_some_time_within ?d } }"),
    (["State", "Variant"], ["E55_Type", "P2_has_type"],
     "SELECT ?s ?c WHERE { ?s a ?c FILTER(?c IN (wsbv:State, wsbv:Variant)) }",
     "SELECT ?s ?c WHERE { ?s a crm:E55_Type ; crm:P2_has_type ?c ; crm:P127_has_broader_term ?ed }"),
    (["subdivisionOf"], ["R27_materialized", "P127_has_broader_term"],
     "SELECT ?s ?ed WHERE { ?s wsbv:subdivisionOf ?ed }",
     "SELECT ?s ?ed WHERE { { ?s a lrmoo:F32_Item_Production_Event ; lrmoo:R27_materialized ?ed } UNION "
     "{ ?s crm:P127_has_broader_term ?ed FILTER NOT EXISTS { ?s a lrmoo:F32_Item_Production_Event } } }"),
    (["point"], ["P3_has_note"], "SELECT ?s ?v WHERE { ?s wsbv:point ?v }",
     f"SELECT ?s ?v WHERE {{ ?s crm:P3_has_note ?v ; {UNDER} ?ed }}"),
    (["ordinal"], ["E41_Appellation", "P1_is_identified_by"], "SELECT ?s ?v WHERE { ?s wsbv:ordinal ?v }",
     "SELECT ?s ?v WHERE { ?s crm:P1_is_identified_by ?i . "
     "?i a crm:E41_Appellation ; crm:P2_has_type wsbv:ordinal ; crm:P190_has_symbolic_content ?v }"),
    (["establishedBy"], None, None, None),
    (["inImpression"], ["R28_produced"], "SELECT ?item ?s WHERE { ?item wsbv:inImpression ?s }",
     "SELECT ?item ?s WHERE { ?s lrmoo:R28_produced ?item }"),
    (["inIssue"], [], "SELECT ?item ?s WHERE { ?item wsbv:inIssue ?s }", None),
    (["inSeries"], ["R7_exemplifies"], "SELECT ?item ?s WHERE { ?item wsbv:inSeries ?s }",
     "SELECT ?item ?s WHERE { ?item lrmoo:R7_exemplifies ?s . ?s crm:P127_has_broader_term ?ed }"),
    (["inState"], ["P2_has_type", "E17_Type_Assignment"], "SELECT ?item ?s WHERE { ?item wsbv:inState ?s }",
     "SELECT ?item ?s WHERE { ?item crm:P2_has_type ?s . ?s crm:P127_has_broader_term ?ed . "
     "?a a crm:E17_Type_Assignment ; crm:P41_classified ?item ; crm:P42_assigned ?s }"),
    (["assignmentBasis"], ["P2_has_type", "E13_Attribute_Assignment", "E17_Type_Assignment"],
     "SELECT ?a ?v WHERE { ?a wsbv:assignmentBasis ?v }",
     f"SELECT ?a ?v WHERE {{ ?a {TYPED} wsbv:assignmentBasis . ?a a ?c "
     "FILTER(?c IN (crm:E13_Attribute_Assignment, crm:E17_Type_Assignment)) }"),
    (["copyDesignation"], ["E42_Identifier"],
     "SELECT ?item ?v WHERE { ?n wsbv:copyDesignation ?v ; prov:wasDerivedFrom ?item }",
     "SELECT ?item ?v WHERE { ?item crm:P1_is_identified_by ?i . "
     "?i a crm:E42_Identifier ; crm:P2_has_type wsbv:copyDesignation ; crm:P190_has_symbolic_content ?v }"),
    (["designationType"], None, None, None),
    (["seriesSize"], ["E54_Dimension", "P43_has_dimension"],
     "SELECT ?of ?v WHERE { { ?n a bf:Note ; wsbv:seriesSize ?v ; prov:wasDerivedFrom ?of } UNION "
     "{ ?of a wsbv:LimitationSeries ; wsbv:seriesSize ?v } }",
     "SELECT ?of ?v WHERE { ?of crm:P43_has_dimension ?d . "
     "?d a crm:E54_Dimension ; crm:P2_has_type wsbv:seriesSize ; crm:P90_has_value ?v }"),
    (["designationScheme"], ["P2_has_type"], "SELECT ?s ?v WHERE { ?s wsbv:designationScheme ?v }",
     f"SELECT ?s ?v WHERE {{ ?s {TYPED} wsbv:designationScheme }}"),
    (["issuedSigned"], None, None, None),
]
PARTS = [["An edition", "`bf:Instance`", "`F3_Manifestation`"], ["A copy", "`bf:Item`", "`F5_Item`"],
         ["A copy is of an edition", "`bf:itemOf`", "`R7_exemplifies`"],
         ["A statement of limitation about a copy", "`bf:Note` typed `armnote:limitationNote`", "`E13_Attribute_Assignment`"],
         ["The record of why a copy is tied", "`rdf:Statement`, `wsbv:SeriesAssignment`",
          "`E13_Attribute_Assignment`, `E17_Type_Assignment`"],
         ["The year of a printing or an issue", "`bf:originDate`", "`P4_has_time-span`"]]


def row_faults(text, lead, spec):
    """Where a mapping table and the queries that hold it to the data have come apart."""
    found, rows = [], table(text, lead)
    if [terms(row[0]) for row in rows] != [row[0] for row in spec]:
        return [f"the rows under {lead} are not the rows the test knows"]
    for row, (names, expected, *_) in zip(rows, spec):
        if expected is None:
            if row[1] != "Not converted":
                found.append(f"{names}: the cell says more than that it is not converted")
        elif marked(row[1]) != expected:
            found.append(f"{names}: the cell names {marked(row[1])}, and the query that holds it {expected}")
    return found


@pytest.fixture(scope="module")
def stores(out):
    src = st.load(out)
    dest, log = lrmoo.convert(src)
    return src, dest, log


def test_the_first_part_of_the_vocabulary_is_the_nineteen_terms():
    text = (REPO / "vocab.ttl").read_text(encoding="utf-8")
    g, (first, second) = vocabulary(text), parts(text)
    assert named(first) == set(WITHIN_AN_EDITION) and len(set(WITHIN_AN_EDITION)) == 19
    assert named(first) | named(second) == named(g) and not named(first) & named(second)
    # The four classes the field names cite where the word comes from.
    for name in ("Impression", "Issue", "State", "Variant"):
        assert "Barker" in str(g.value(URIRef(WSBV + name), SKOS_NOTE)), name
    # ONTOLOGY.md gives the counts the file has.
    said = " ".join((REPO / "ONTOLOGY.md").read_text(encoding="utf-8").split())
    assert f"All {len(named(g))} local terms" in said and "The first holds nineteen terms" in said
    assert f"The second holds the other {len(named(second))}." in said


def lacking(g):
    """Each local term the file speaks of, as a subject or as a value, without exactly one label or one definition."""
    spoken = named(g) | {str(o)[len(WSBV):] for o in g.objects() if isinstance(o, URIRef) and str(o).startswith(WSBV)}
    return [(name, str(said).rsplit("#", 1)[-1]) for name in sorted(spoken - {""}) for said in (RDFS.label, RDFS.comment)
            if [isinstance(v, Literal) and bool(str(v).strip()) for v in g.objects(URIRef(WSBV + name), said)] != [True]]


def test_every_local_term_has_one_label_and_one_definition():
    """Until 1 December 2026 six properties of the second part had neither, and wsbv:signals had no label."""
    text = (REPO / "vocab.ttl").read_text(encoding="utf-8")
    assert lacking(vocabulary(text)) == [] and set(WITHIN_AN_EDITION) < named(vocabulary(text))

    def changed(old, new):
        assert text.count(old) == 1, old
        return lacking(vocabulary(text.replace(old, new)))

    # The check is not vacuous: none, two, a blank, and a value that is not text are each found, for either.
    label = 'rdfs:label "method" ;'
    assert changed(label, "") == [("method", "label")]
    assert changed(label, 'rdfs:label "method", "way" ;') == [("method", "label")]
    assert changed(label, 'rdfs:label " " ;') == [("method", "label")]
    assert changed(label, "rdfs:label wsbv:method ;") == [("method", "label")]
    assert changed(label, label + ' rdfs:comment "Again." ;') == [("method", "comment")]
    assert lacking(vocabulary(text + '\nwsbv:bare a owl:DatatypeProperty ; rdfs:label "bare" .\n')) == [("bare", "comment")]
    # A term that is only pointed at, and never described, is found too.
    pointed_at = vocabulary(text + "\nwsbv:signals rdfs:seeAlso wsbv:ghost .\n")
    assert lacking(pointed_at) == [("ghost", "label"), ("ghost", "comment")]


def test_no_term_of_the_first_part_is_defined_by_what_carries_it():
    text = (REPO / "vocab.ttl").read_text(encoding="utf-8")
    g = vocabulary(text)
    assert faults(text) == []
    # An issue is a kind of nothing else, and a series is a kind of issue, in class and in tie.
    assert list(g.objects(URIRef(WSBV + "Issue"), RDFS.subClassOf)) == []
    assert (URIRef(WSBV + "LimitationSeries"), RDFS.subClassOf, URIRef(WSBV + "Issue")) in g
    assert (URIRef(WSBV + "inSeries"), RDFS.subPropertyOf, URIRef(WSBV + "inIssue")) in g
    assert g.value(URIRef(WSBV + "inIssue"), RDFS.range) == URIRef(WSBV + "Issue")

    # The check is not vacuous. Each of these is a way the first part could go wrong, and each is caught.
    def changed(old, new, count=1):
        assert text.count(old) >= 1
        return faults(text.replace(old, new, count))

    issue, state, point = "wsbv:Issue a owl:Class ;", "wsbv:inState a owl:ObjectProperty ;", 'rdfs:label "point" ;'
    assert any(f.startswith("Issue: subClassOf http://id.loc.gov/ontologies/bibframe/Instance")       # as it was
               for f in changed(issue, issue + " rdfs:subClassOf bf:Instance ;"))
    assert changed(state, state + " rdfs:domain wsbv:Match ;") == ["inState: domain is outside the nineteen"]
    assert changed(state, state + " skos:closeMatch <http://rdaregistry.info/Elements/c/C10007> ;") \
        == ["inState: closeMatch is outside the nineteen"]
    for words in ("Gap: bf:Item has none.", "not promoted to the Instance", "strictly a new manifestation",
                  "Bibframe has no such class", "the Art and Rare Materials ontology", "an F3 Manifestation",
                  "see http://id.loc.gov/ontologies/bibframe/Item", "in FRBR and the LRM"):
        assert changed(point, f'{point} skos:note "{words}" ;') == ["point: its text names what carries it"], words
    # A term slipped into the first part, typed or not, and a statement about one of the nineteen made from outside.
    part2 = "# ==== Part 2."
    assert changed(part2, "wsbv:inVariant a owl:ObjectProperty .\n" + part2)
    assert changed(part2, "wsbv:inVariant rdfs:range wsbv:Variant .\n" + part2)
    assert changed(part2, "bf:Instance rdfs:subClassOf wsbv:Issue .\n" + part2)
    assert any("the second part says something of" in f
               for f in faults(text + "\nwsbv:Issue rdfs:subClassOf bf:Instance .\n"))


def test_the_document_maps_each_term_once_for_each_family():
    text = section("What these terms attach to")
    assert table(text, "Nineteen of the terms in the two sections above") == PARTS
    for lead in ("**In BIBFRAME and ARM,**", "**In LRMoo and CIDOC CRM,**"):
        mapped = [t for row in table(text, lead) for t in terms(row[0])]
        assert sorted(mapped) == sorted(WITHIN_AN_EDITION), lead
    # The two sections of terms before it list the nineteen and the record of a tie, and no other section lists one.
    listed = [t for part in ("Within an edition", "Tying a copy to what it is one of")
              for row in re.findall(r"^\| (`wsbv:[^|]+) \|", section(part), re.M) for t in terms(row)]
    assert sorted(listed) == sorted(WITHIN_AN_EDITION + RECORD_OF_A_TIE)
    for other in ("Provenance of what programs assert", "Describing a copy", "Reconciliation"):
        assert not set(terms(section(other))) & set(WITHIN_AN_EDITION), other


def test_the_bibframe_mapping_is_what_the_data_does(stores):
    """Each row, asked of the data: what it says is there, and nothing the data says with those terms is otherwise."""
    src = stores[0]
    count = lambda where: int(st.select(src, f"SELECT (COUNT(*) AS ?n) WHERE {{ {where} }}")[0]["n"])  # noqa: E731
    for names, expected, there, never in BIBFRAME:
        for where in there:
            assert count(where) > 0, (names, where)
        for where in never:
            assert count(where) == 0, (names, where)
        for name in names:                                     # the queries are about the row's terms and its names
            assert any(f"wsbv:{name}" in where for where in there + never), name
        for name in expected:
            assert any(name in where for where in there + never), (names, name)
    # wsbv:inIssue is declared and has no statement, which is what ONTOLOGY.md says of it.
    assert count("?item wsbv:inIssue ?s") == 0
    assert "`wsbv:inIssue` is declared and never stated" in (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    text = section("What these terms attach to")
    assert row_faults(text, "**In BIBFRAME and ARM,**", BIBFRAME) == []
    # The names the table of parts gives for BIBFRAME and ARM are the ones those rows are held to.
    held = {name for _, expected, _, _ in BIBFRAME for name in expected}
    assert {name for row in PARTS for name in marked(row[1])} <= held
    # Not vacuous: a row that puts a term somewhere else, or swaps two places, is caught.
    for old, new in (("From that resource to a `bf:Instance`", "From that resource to a `bf:Item`"),
                     ("A resource of its own, with no BIBFRAME or ARM class", "A resource typed `bf:Instance` as well"),
                     ("an `rdf:Statement` for an impression or a state, a `wsbv:SeriesAssignment` for a series",
                      "a `wsbv:SeriesAssignment` for an impression or a state, an `rdf:Statement` for a series"),
                     ("| On a `wsbv:LimitationSeries` |", "| On a `wsbv:Impression` |"),
                     ("On that `bf:Note`, and on a `wsbv:LimitationSeries`", "On the `bf:Item` itself")):
        assert old in text and row_faults(text.replace(old, new), "**In BIBFRAME and ARM,**", BIBFRAME), old


def test_the_lrmoo_mapping_is_what_the_converter_writes(stores):
    src, dest, log = stores
    left = {key.rsplit("wsbv:", 1)[-1] for key in log["not_converted"] if "wsbv:" in key}
    pairs = lambda rows: {tuple(sorted((k, v) for k, v in r.items() if v is not None)) for r in rows}  # noqa: E731
    for names, expected, said, converted in LRMOO:
        if expected is None:                                   # read by nothing: the converter counts it as left
            assert set(names) <= left, names
            continue
        assert not set(names) & left, names
        was = pairs(st.select(src, said))
        if converted is None:                                  # wsbv:inIssue: nothing to convert
            assert not was and expected == [], names
            continue
        now = pairs(lrmoo.select(dest, converted))
        assert was and was == now, (names, sorted(was ^ now)[:3])
        for name in expected:                                  # declared in the converter's tables, and in the query
            assert lrmoo.term(name) and name in converted, (names, name)
    text = section("What these terms attach to")
    assert row_faults(text, "**In LRMoo and CIDOC CRM,**", LRMOO) == []
    # The names the table of parts gives are written: a statement of limitation is the reading that assigns the number.
    written = {q.predicate.value for q in dest}
    written |= {q.object.value for q in dest.quads_for_pattern(None, st.RDF_TYPE, None, None)}
    for row in PARTS:
        for name in marked(row[2]):
            assert lrmoo.term(name).value in written, name
    notes = {r["n"] for r in st.select(src, "SELECT ?n WHERE { ?n wsbv:copyDesignation ?v }")}
    readings = {r["n"] for r in lrmoo.select(dest, "SELECT ?n WHERE { ?n a crm:E13_Attribute_Assignment ; "
                                                   "crm:P177_assigned_property_of_type crm:P1_is_identified_by }")}
    assert notes and notes <= readings
    # Not vacuous: two rows swapped, a wrong property, a class that is not declared, and a false "Not converted".
    for old, new in (("The `F32_Item_Production_Event` that made the copies; its year a `P4_has_time-span`",
                      "An `E55_Type`, with the local class as its own type (`P2_has_type`)"),
                     ("`R28_produced`, from the printing to the copy", "`R7_exemplifies`, from the copy to the printing"),
                     ("An `E42_Identifier` of the copy", "An `E3_Condition_State` of the copy"),
                     ("An `E42_Identifier` of the copy", "An `E42_Identifier` of the copy, and an `F99 Invented Class`"),
                     ("| `wsbv:point` | `P3_has_note` |", "| `wsbv:point` | Not converted |"),
                     ("| `wsbv:establishedBy` | Not converted |", "| `wsbv:establishedBy` | `P3_has_note` |")):
        assert old in text and row_faults(text.replace(old, new), "**In LRMoo and CIDOC CRM,**", LRMOO), old
