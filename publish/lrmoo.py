"""What the eighteen questions read, said in LRMoo 1.1.1 and CIDOC CRM 7.1.3, and the questions asked of that.

  python -m publish.lrmoo            convert, check, compare; write build/publish/lrmoo.nq and lrmoo_report.json

LRMOO.md reads the two models' declarations against the questions that need a local term here. This
makes that reading a test. It converts every record of the dataset, but only the statements those
eighteen questions read (it is not a conversion of the catalogue: titles, imprints and contributors
are left where they are), and then does three things:

  violations()   every converted statement is held to the domain and range its property declares, and
                 every assignment to the property its class makes necessary
  compare()      each question, written again in LRMoo and CIDOC CRM (lrmoo_questions.json), must return
                 what the published question returns, for its own example and for every other
  devices()      a rewritten query that needs a type on something else (P2 has type) or a note (P3 has
                 note) cannot be called "Declared". The converse does not hold: a verdict is a judgement,
                 recorded with its reason beside the query, and this only rules some verdicts out

The declarations below (superclasses, domains, ranges) were taken on 30 November 2026 from the published
Classes and Properties Declarations of the two models, and the four names of the property-class module
(PC14, P01, P02, P14.1) from CIDOC CRM's own RDFS for it; LRMOO.md gives the addresses.

A node keeps the address it has in the dataset. A copy's facts are split as CIDOC CRM splits them: the
address of an evidence node becomes the reading (an attribute assignment), and what was read (the mark,
the housing, the document) is a new unnamed node. The converter follows the class the dataset gives a
thing and does not judge it again: an impression becomes a production event, an issue or a limitation
series (which the dataset typed as an instance until 1 December 2026) becomes a publication under its edition, and a
state or a variant, for which neither model has a class, becomes a type. Two of those are choices LRMoo
forces and the dataset does not make: a "reprint" could as well be a new publication, and a copy of a
series exemplifies the series and no longer its edition.
"""
import collections
import datetime
import json
import re
import sys
from pathlib import Path

import pyoxigraph as ox

from . import store as st

CRM = "http://www.cidoc-crm.org/cidoc-crm/"
LRMOO = "http://iflastandards.info/ns/lrm/lrmoo/"
HEADER = f"PREFIX crm: <{CRM}>\nPREFIX lrmoo: <{LRMOO}>\n" + st.SPARQL_PREFIXES
VOCAB = st.PREFIXES["wsbv"]
RDFS_LABEL = ox.NamedNode(st.PREFIXES["rdfs"] + "label")
XSD_STRING = ox.NamedNode(st.PREFIXES["xsd"] + "string")

# Each class used, or needed to reach a declared domain or range, with the superclasses its declaration gives.
CLASSES = {
    "E1_CRM_Entity": (), "E2_Temporal_Entity": ("E1_CRM_Entity",), "E3_Condition_State": ("E2_Temporal_Entity",),
    "E4_Period": ("E2_Temporal_Entity",), "E5_Event": ("E4_Period",), "E7_Activity": ("E5_Event",),
    "E8_Acquisition": ("E7_Activity",), "E14_Condition_Assessment": ("E13_Attribute_Assignment",),
    "E11_Modification": ("E7_Activity",), "E12_Production": ("E11_Modification", "E63_Beginning_of_Existence"),
    "E13_Attribute_Assignment": ("E7_Activity",),
    "E17_Type_Assignment": ("E13_Attribute_Assignment",), "E18_Physical_Thing": ("E72_Legal_Object",),
    "E19_Physical_Object": ("E18_Physical_Thing",), "E20_Biological_Object": ("E19_Physical_Object",),
    "E21_Person": ("E20_Biological_Object", "E39_Actor"),
    "E22_Human-Made_Object": ("E19_Physical_Object", "E24_Physical_Human-Made_Thing"),
    "E24_Physical_Human-Made_Thing": ("E18_Physical_Thing", "E71_Human-Made_Thing"),
    "E25_Human-Made_Feature": ("E24_Physical_Human-Made_Thing", "E26_Physical_Feature"),
    "E26_Physical_Feature": ("E18_Physical_Thing",), "E28_Conceptual_Object": ("E71_Human-Made_Thing",),
    "E31_Document": ("E73_Information_Object",), "E33_Linguistic_Object": ("E73_Information_Object",),
    "E34_Inscription": ("E33_Linguistic_Object", "E37_Mark"), "E36_Visual_Item": ("E73_Information_Object",),
    "E37_Mark": ("E36_Visual_Item",), "E39_Actor": ("E77_Persistent_Item",), "E41_Appellation": ("E90_Symbolic_Object",),
    "E42_Identifier": ("E41_Appellation",), "E52_Time-Span": ("E1_CRM_Entity",), "E54_Dimension": ("E1_CRM_Entity",),
    "E55_Type": ("E28_Conceptual_Object",), "E63_Beginning_of_Existence": ("E5_Event",),
    "E65_Creation": ("E7_Activity", "E63_Beginning_of_Existence"), "E70_Thing": ("E77_Persistent_Item",),
    "E71_Human-Made_Thing": ("E70_Thing",), "E72_Legal_Object": ("E70_Thing",),
    "E73_Information_Object": ("E89_Propositional_Object", "E90_Symbolic_Object"), "E74_Group": ("E39_Actor",),
    "E77_Persistent_Item": ("E1_CRM_Entity",), "E89_Propositional_Object": ("E28_Conceptual_Object",),
    "E90_Symbolic_Object": ("E28_Conceptual_Object", "E72_Legal_Object"), "E99_Product_Type": ("E55_Type",),
    "F3_Manifestation": ("E73_Information_Object",), "F5_Item": ("E24_Physical_Human-Made_Thing",),
    "F30_Manifestation_Creation": ("E12_Production", "E65_Creation"), "F32_Item_Production_Event": ("E12_Production",),
    "PC14_carried_out_by": (),                                 # the property class that lets P14 carry a role
}
# Each property used, with its declared domain and range. E60, E61 and E62 are primitive values: literals.
PROPERTIES = {
    "P1_is_identified_by": ("E1_CRM_Entity", "E41_Appellation"), "P2_has_type": ("E1_CRM_Entity", "E55_Type"),
    "P3_has_note": ("E1_CRM_Entity", "E62"), "P4_has_time-span": ("E2_Temporal_Entity", "E52_Time-Span"),
    "P9_consists_of": ("E4_Period", "E4_Period"), "P14_carried_out_by": ("E7_Activity", "E39_Actor"),
    "P15_was_influenced_by": ("E7_Activity", "E1_CRM_Entity"), "P16_used_specific_object": ("E7_Activity", "E70_Thing"),
    "P32_used_general_technique": ("E7_Activity", "E55_Type"),
    "P41_classified": ("E17_Type_Assignment", "E1_CRM_Entity"), "P42_assigned": ("E17_Type_Assignment", "E55_Type"),
    "P43_has_dimension": ("E70_Thing", "E54_Dimension"), "P44_has_condition": ("E18_Physical_Thing", "E3_Condition_State"),
    "P46_is_composed_of": ("E18_Physical_Thing", "E18_Physical_Thing"),
    "P51_has_former_or_current_owner": ("E18_Physical_Thing", "E39_Actor"),
    "P65_shows_visual_item": ("E24_Physical_Human-Made_Thing", "E36_Visual_Item"),
    "P67_refers_to": ("E89_Propositional_Object", "E1_CRM_Entity"), "P70_documents": ("E31_Document", "E1_CRM_Entity"),
    "P82_at_some_time_within": ("E52_Time-Span", "E61"), "P90_has_value": ("E54_Dimension", "E60"),
    "P94_has_created": ("E65_Creation", "E28_Conceptual_Object"),
    "P106_is_composed_of": ("E90_Symbolic_Object", "E90_Symbolic_Object"),
    "P108_has_produced": ("E12_Production", "E24_Physical_Human-Made_Thing"),
    "P127_has_broader_term": ("E55_Type", "E55_Type"),
    "P129_is_about": ("E89_Propositional_Object", "E1_CRM_Entity"),
    "P140_assigned_attribute_to": ("E13_Attribute_Assignment", "E1_CRM_Entity"),
    "P141_assigned": ("E13_Attribute_Assignment", "E1_CRM_Entity"),
    "P177_assigned_property_of_type": ("E13_Attribute_Assignment", "E55_Type"),
    "P190_has_symbolic_content": ("E90_Symbolic_Object", "E62"),
    "P23_transferred_title_from": ("E8_Acquisition", "E39_Actor"),
    "P24_transferred_title_of": ("E8_Acquisition", "E18_Physical_Thing"),
    "P34_concerned": ("E14_Condition_Assessment", "E18_Physical_Thing"),
    "P35_has_identified": ("E14_Condition_Assessment", "E3_Condition_State"),
    "P56_bears_feature": ("E19_Physical_Object", "E26_Physical_Feature"),
    "P165_incorporates": ("E73_Information_Object", "E90_Symbolic_Object"),
    "P01_has_domain": ("PC14_carried_out_by", "E7_Activity"), "P02_has_range": ("PC14_carried_out_by", "E39_Actor"),
    "P14.1_in_the_role_of": ("PC14_carried_out_by", "E55_Type"),
    "R7_exemplifies": ("F5_Item", "F3_Manifestation"), "R24_created": ("F30_Manifestation_Creation", "F3_Manifestation"),
    "R27_materialized": ("F32_Item_Production_Event", "F3_Manifestation"),
    "R28_produced": ("F32_Item_Production_Event", "F5_Item"),
}
# What a class makes necessary (1,n on its side), for the classes whose necessary properties are written here.
# P14 carried out by is necessary to every activity; the dataset does not say who ran a reading, and it is not checked.
NECESSARY = {"E13_Attribute_Assignment": ("P177_assigned_property_of_type",),
             "E14_Condition_Assessment": ("P34_concerned", "P35_has_identified"),
             "E17_Type_Assignment": ("P41_classified", "P42_assigned"),
             "E8_Acquisition": ("P24_transferred_title_of",)}
# These say what they assert with properties of their own.
REFINED = {"E14_Condition_Assessment", "E17_Type_Assignment"}
PRIMITIVE = {"E60", "E61", "E62"}
# The general devices: what makes an answer "in part".
DEVICES = ("P2_has_type", "P3_has_note")
# What the converter reads in the machine-made layers. Anything else there is counted in the report as not converted.
READ = {"rdf:type", "rdfs:label", "rdf:value", "rdf:subject", "rdf:predicate", "rdf:object", "prov:wasDerivedFrom",
        "prov:wasGeneratedBy", "prov:wasAttributedTo", "bf:contribution", "bf:role", "bf:agent", "bf:originDate", "bf:hasPart",
        "bf:note", "bf:genreForm", "arm:hasType", "arm:markedBy", "arm:hasItemHistory", "arm:hasPhysicalCondition",
        "wsbv:sourceQuote", "wsbv:sourceOffset", "wsbv:statedBy", "wsbv:basis", "wsbv:asIssued", "wsbv:copyDesignation",
        "wsbv:statedEditionSize",
        "wsbv:seriesSize", "wsbv:subdivisionOf", "wsbv:ordinal", "wsbv:point", "wsbv:designationScheme", "wsbv:inSeries",
        "wsbv:inImpression", "wsbv:inState", "wsbv:assigns", "wsbv:toSeries", "wsbv:assignmentBasis", "wsbv:matchSubject",
        "wsbv:matchRelation", "wsbv:matchObject", "wsbv:method", "wsbv:signals",
        "skos:exactMatch", "skos:closeMatch"}               # each link is read from its wsbv:Match, which repeats it
CONVERTED_LAYERS = ("evidence", "series", "impressions", "links")
MARKS = {"Inscription": "E34_Inscription", "Annotation": "E34_Inscription", "Marking": "E36_Visual_Item",
         "Autograph": "E37_Mark"}
MAKERS = {"signer", "inscriber", "annotator", "artist"}     # the roles of whoever made a mark
HOUSING = ("Enclosure", "Frame", "Mount")
SIZES = (("size", "seriesSize"), ("edition_size", "statedEditionSize"))
THROUGH = re.compile(r"^(via Wikidata) (Q\d+)$")              # how enrich/links.py writes a link made through an item


def term(name):
    """The address of a class or property of the two models. A name that is not declared above is a mistake."""
    if name not in CLASSES and name not in PROPERTIES:
        raise KeyError(f"{name} is not among the declarations this module was checked against")
    return ox.NamedNode((LRMOO if name[0] in "FR" else CRM) + name)


def rows(store, query):
    result = store.query(HEADER + query, use_default_graph_as_union=True)
    names = [v.value for v in result.variables]
    return [{n: solution[n] for n in names} for solution in result]


def select(store, query):
    """As store.select, with the two models' prefixes."""
    return [{k: (v.value if v is not None else None) for k, v in row.items()} for row in rows(store, query)]


def local(node, prefix):
    """The local name of a node under one of the dataset's prefixes, or None."""
    base = st.PREFIXES[prefix]
    return node.value[len(base):] if isinstance(node, ox.NamedNode) and node.value.startswith(base) else None


def layer_of(graph):
    return graph.value[len(st.GRAPHS):]


class Out:
    """The converted statements, each in the graph of the layer it was read from."""

    def __init__(self):
        self.quads, self.made, self.shared = set(), collections.Counter(), {}

    def add(self, layer, s, p, o):
        self.quads.add(ox.Quad(s, term(p) if isinstance(p, str) else p, o, st.graph(layer)))

    def a(self, layer, node, *classes):
        for cls in classes:
            self.add(layer, node, st.RDF_TYPE, term(cls))
        return node

    def new(self, layer, *classes):
        self.made[classes[0]] += 1
        return self.a(layer, ox.BlankNode(), *classes)

    def text(self, layer, node, p, value):
        self.add(layer, node, p, ox.Literal(value.value if hasattr(value, "value") else str(value)))

    def type(self, layer, iri):
        """A term from outside the two models used as a type: a local term, an RBMS term, a role."""
        return self.a(layer, iri if isinstance(iri, ox.NamedNode) else ox.NamedNode(VOCAB + iri), "E55_Type")

    def named(self, layer, label, kind=None):
        """One type for each word the dataset uses as a value: 'bookplate', 'stated', 'letters'."""
        key = (layer, kind, label)
        if key not in self.shared:
            node = self.shared[key] = self.new(layer, "E55_Type")
            self.add(layer, node, RDFS_LABEL, ox.Literal(label))
            if kind:
                self.add(layer, node, "P2_has_type", self.type(layer, kind))
        return self.shared[key]

    def dimension(self, layer, of, kind, value):
        d = self.new(layer, "E54_Dimension")
        self.add(layer, of, "P43_has_dimension", d)
        self.add(layer, d, "P2_has_type", self.type(layer, kind))
        self.add(layer, d, "P90_has_value", value)
        return d

    def name(self, layer, of, kind, value, cls="E41_Appellation"):
        """A name told apart by its type: the number of a copy (an identifier), the number a source gives a state."""
        i = self.new(layer, cls)
        self.add(layer, of, "P1_is_identified_by", i)
        self.add(layer, i, "P2_has_type", self.type(layer, kind))
        self.text(layer, i, "P190_has_symbolic_content", value)
        return i

    def role(self, layer, activity, actor, role):
        """Who carried it out, and in what role: the role is a property of the property (P14.1)."""
        self.add(layer, activity, "P14_carried_out_by", actor)
        pc = self.new(layer, "PC14_carried_out_by")
        self.add(layer, pc, "P01_has_domain", activity)
        self.add(layer, pc, "P02_has_range", actor)
        self.add(layer, pc, "P14.1_in_the_role_of", self.type(layer, role))


class Conversion:
    """Reads the dataset's store and says, in the two models, what the eighteen questions read."""

    def __init__(self, src):
        self.src, self.out = src, Out()
        self.left, self.notes = collections.Counter(), {}
        self.note_of, self.asserted, self.unit = {}, {}, {}
        self.kinds = collections.defaultdict(set)
        for r in self.rows("SELECT ?a ?t WHERE { ?a a ?t FILTER(?t IN (bf:Person, bf:Organization)) }"):
            self.kinds[r["a"]].add(local(r["t"], "bf"))
        self.names = self.many("SELECT ?a ?label WHERE { ?a a bf:Agent ; rdfs:label ?label }", "a")
        # A copy tied to a limitation series exemplifies the series, which is a publication.
        # Which class of the dataset is read by which method. A mark is tested first: a bookplate is not one here.
        self.handlers = ((set(MARKS), self.mark), ({"Bookplate"}, self.bookplate), (set(HOUSING), self.housing),
                         ({"Event"}, self.custody), ({"DealerDescription"}, self.description),
                         ({"PhysicalCondition"}, self.condition), ({"Statement"}, self.given_term))
        self.handled = set().union(*(names for names, handler in self.handlers))
        self.series_of = {r["item"]: r["s"] for r in self.rows("SELECT ?item ?s WHERE { ?item wsbv:inSeries ?s }")}

    def rows(self, query):
        return rows(self.src, query)

    def many(self, query, key):
        found = collections.defaultdict(list)
        for r in self.rows(query):
            found[r[key]].append(r)
        return found

    def actor(self, layer, node):
        kinds = self.kinds[node]
        self.out.a(layer, node, "E21_Person" if "Person" in kinds else "E74_Group" if "Organization" in kinds else "E39_Actor")
        for r in self.names[node]:
            self.out.add(layer, node, RDFS_LABEL, r["label"])
        return node

    def assign(self, layer, fact, subject, prop, value):
        """What an attribute assignment asserts: the property (P177), what it is a property of, and its value."""
        self.out.add(layer, fact, "P140_assigned_attribute_to", subject)
        self.out.add(layer, fact, "P141_assigned", value)
        self.out.add(layer, fact, "P177_assigned_property_of_type", term(prop))
        self.asserted.setdefault(fact, (subject, prop, value))

    def reading(self, layer, fact, r, cls="E13_Attribute_Assignment"):
        """A fact read from a passage of a copy's note: the assignment, the passage it used, the run it is part of."""
        out = self.out
        out.a(layer, fact, cls)
        passage = out.new(layer, "E33_Linguistic_Object")
        out.text(layer, passage, "P190_has_symbolic_content", r["quote"])
        out.dimension(layer, passage, "sourceOffset", r["offset"])
        out.add(layer, self.note_of[r["item"]], "P106_is_composed_of", passage)
        out.add(layer, fact, "P16_used_specific_object", passage)
        out.add(layer, r["run"], "P9_consists_of", fact)

    # ---- copies, editions, notes, runs --------------------------------------------------------------------------
    def copies(self):
        out = self.out
        for r in self.rows("SELECT ?item ?title ?ed WHERE { GRAPH wsbg:data { ?item a bf:Item "
                           "OPTIONAL { ?item dc:title ?title } OPTIONAL { ?item bf:itemOf ?ed } } }"):
            item = out.a("data", r["item"], "F5_Item", "E22_Human-Made_Object")   # a book is also a physical object
            if r["title"] is not None:
                out.add("data", item, RDFS_LABEL, r["title"])
            of = self.series_of.get(item, r["ed"])             # exactly one publication: the series, where there is one
            if of is None:
                self.left["a copy that names no edition (R7 exemplifies is necessary)"] += 1
            else:
                out.add("data", item, "R7_exemplifies", out.a("data", of, "F3_Manifestation"))
        for r in self.rows("SELECT ?ed ?label WHERE { GRAPH wsbg:abr50 { ?ed a bf:Instance ; rdfs:label ?label } }"):
            out.add("abr50", out.a("abr50", r["ed"], "F3_Manifestation"), RDFS_LABEL, r["label"])
        for r in self.rows("SELECT ?item ?n ?text WHERE { GRAPH wsbg:data { ?item a bf:Item ; bf:note ?n . "
                           "?n arm:hasType armnote:descriptiveNote ; rdf:value ?text } }"):
            self.note_of[r["item"]] = out.a("data", r["n"], "E31_Document", "E33_Linguistic_Object")
            out.add("data", r["n"], "P70_documents", r["item"])
            out.text("data", r["n"], "P190_has_symbolic_content", r["text"])
        for r in self.rows("SELECT ?g ?run ?label WHERE { GRAPH ?g { ?run a prov:Activity ; rdfs:label ?label } }"):
            out.add(layer_of(r["g"]), out.a(layer_of(r["g"]), r["run"], "E7_Activity"), RDFS_LABEL, r["label"])
        self.notes["copies that exemplify a limitation series, and reach their edition only through it"] = len(self.series_of)

    # ---- facts about copies -------------------------------------------------------------------------------------
    def facts(self):
        ev, out = "GRAPH wsbg:evidence", self.out
        classes = collections.defaultdict(set)
        for r in self.rows(f"SELECT ?e ?c WHERE {{ {ev} {{ ?e a ?c ; wsbv:sourceQuote ?q }} }}"):
            classes[r["e"]].add(local(r["c"], "arm") or local(r["c"], "wsbv") or re.split(r"[#/]", r["c"].value)[-1])
        self.one = {name: {r["e"]: r["v"] for r in self.rows(f"SELECT ?e ?v WHERE {{ {ev} {{ ?e {p} ?v }} }}")}
                    for name, p in (("value", "rdf:value"), ("label", "rdfs:label"), ("type", "arm:hasType"),
                                    ("basis", "wsbv:basis"), ("issued", "wsbv:asIssued"),
                                    ("designation", "wsbv:copyDesignation"),
                                    ("size", "wsbv:seriesSize"), ("edition_size", "wsbv:statedEditionSize"),
                                    ("by", "prov:wasAttributedTo"), ("object", "rdf:object"))}
        said = self.many(f"SELECT ?e ?d WHERE {{ {ev} {{ ?e wsbv:statedBy ?d }} }}", "e")
        self.contributions = self.many(f"SELECT ?e ?role ?agent WHERE {{ {ev} {{ ?e bf:contribution ?c . ?c bf:role ?role "
                                       f"OPTIONAL {{ ?c bf:agent ?agent }} }} }}", "e")
        facts = self.rows(f"SELECT ?e ?item ?quote ?offset ?run WHERE {{ {ev} {{ ?e prov:wasDerivedFrom ?item ; "
                          f"wsbv:sourceQuote ?quote ; wsbv:sourceOffset ?offset ; prov:wasGeneratedBy ?run }} }}")
        for r in facts:
            e, item, cs = r["e"], r["item"], classes[r["e"]]
            how = next(handler for names, handler in self.handlers if cs & names) if cs & self.handled \
                else self.limitation if e in self.one["type"] else self.about
            cls = how(e, item, cs)
            if e not in self.asserted:                         # nothing the questions read: kept as a text about the copy
                what = " or ".join(sorted(cs - {"Note"})) or "a limitation statement"
                self.left[f"{what} with nothing to assign, kept as a text about the copy"] += 1
                cls = self.about(e, item, cs)
            self.reading("evidence", e, r, cls or "E13_Attribute_Assignment")
            for s in said[e]:                                  # given on someone's word: an earlier assertion, theirs
                theirs = out.new("evidence", "E13_Attribute_Assignment")
                out.add("evidence", theirs, "P14_carried_out_by", self.actor("evidence", s["d"]))
                self.assign("evidence", theirs, *self.asserted[e])
                out.add("evidence", e, "P15_was_influenced_by", theirs)
        self.notes["facts about copies"] = len(facts)
        self.notes["terms derived from another fact, with no passage of their own (not converted)"] = len(self.rows(
            f"SELECT ?s WHERE {{ {ev} {{ ?s a rdf:Statement FILTER NOT EXISTS {{ ?s wsbv:sourceQuote ?q }} }} }}"))

    def makers(self, e, feature):
        """Who made a mark, each in a role. Returns the one maker, where there is exactly one."""
        made = []
        for c in self.contributions[e]:
            role = local(c["role"], "wsbr")
            if role not in MAKERS:
                self.left[f"a contributor in the role of {role}"] += 1
            elif c["agent"] is None:
                self.left["a contributor known only by the name the note writes"] += 1
            else:
                making = self.out.new("evidence", "E12_Production")
                self.out.add("evidence", making, "P108_has_produced", feature)
                self.out.role("evidence", making, self.actor("evidence", c["agent"]), c["role"])
                made.append(c["agent"])
        return made[0] if len(made) == 1 else None

    def mark(self, e, item, cs):
        """A mark is an ideal form; what this copy bears is a feature that shows it."""
        out, kind = self.out, next(c for c in MARKS if c in cs)
        feature = out.new("evidence", "E25_Human-Made_Feature")
        out.add("evidence", item, "P56_bears_feature", feature)
        maker = self.makers(e, feature)
        if kind == "Autograph" and maker is not None:          # one signature for each signer, shown wherever they signed
            if ("signature", maker) not in out.shared:
                out.shared["signature", maker] = out.new("evidence", MARKS[kind])
            shown = out.shared["signature", maker]
        else:
            shown = out.new("evidence", MARKS[kind])
            if e in self.one["value"]:
                out.text("evidence", shown, "P190_has_symbolic_content", self.one["value"][e])
        out.add("evidence", feature, "P65_shows_visual_item", shown)
        self.assign("evidence", e, item, "P56_bears_feature", feature)

    def bookplate(self, e, item, cs):
        plate = self.out.new("evidence", "E22_Human-Made_Object")
        kind = ox.NamedNode(st.PREFIXES["arm"] + "Bookplate")
        self.out.add("evidence", plate, "P2_has_type", self.out.type("evidence", kind))
        self.out.add("evidence", item, "P46_is_composed_of", plate)
        self.assign("evidence", e, item, "P46_is_composed_of", plate)

    def housing(self, e, item, cs):
        """A jacket or a case is not inside the copy. LRMoo's unit of holdings is a physical object made of the copy and it.

        That the publisher issued it has no property: it is a type on the housing.
        """
        out = self.out
        thing = out.new("evidence", "E22_Human-Made_Object")
        out.add("evidence", thing, RDFS_LABEL, self.one["label"][e])
        if e in self.one["type"]:
            out.add("evidence", thing, "P2_has_type", out.type("evidence", self.one["type"][e]))
        if e in self.one["issued"] and self.one["issued"][e].value == "true":
            out.add("evidence", thing, "P2_has_type", out.type("evidence", "asIssued"))
        if item not in self.unit:
            self.unit[item] = out.new("evidence", "E19_Physical_Object")
            out.add("evidence", self.unit[item], "P46_is_composed_of", item)
        out.add("evidence", self.unit[item], "P46_is_composed_of", thing)
        self.assign("evidence", e, self.unit[item], "P46_is_composed_of", thing)

    def custody(self, e, item, cs):
        """A former owner, and what the claim rests on; or a change of hands."""
        out, passing = self.out, None
        for c in self.contributions[e]:
            role = local(c["role"], "wsbr")
            if c["agent"] is None:
                self.left["a contributor known only by the name the note writes"] += 1
            elif role == "former-owner":
                owner = self.actor("evidence", c["agent"])
                out.add("evidence", item, "P51_has_former_or_current_owner", owner)
                self.assign("evidence", e, item, "P51_has_former_or_current_owner", owner)
            else:                                              # who it passed from, and through whom
                if passing is None:
                    passing = out.new("evidence", "E8_Acquisition")
                    out.add("evidence", passing, "P24_transferred_title_of", item)
                    self.assign("evidence", e, passing, "P24_transferred_title_of", item)
                if role == "transferer":
                    out.add("evidence", passing, "P23_transferred_title_from", self.actor("evidence", c["agent"]))
                else:
                    out.role("evidence", passing, self.actor("evidence", c["agent"]), c["role"])
        if e in self.one["basis"]:                             # the ground has no property: a type on the assignment
            out.add("evidence", e, "P2_has_type", out.named("evidence", self.one["basis"][e].value, "basis"))

    def description(self, e, item, cs):
        out = self.out
        doc = out.new("evidence", "E31_Document")
        out.add("evidence", doc, "P70_documents", item)
        out.add("evidence", self.note_of[item], "P165_incorporates", doc)
        out.text("evidence", doc, "P190_has_symbolic_content", self.one["value"][e])
        writing = out.new("evidence", "E65_Creation")
        out.add("evidence", writing, "P94_has_created", doc)
        out.add("evidence", writing, "P14_carried_out_by", self.actor("evidence", self.one["by"][e]))
        self.assign("evidence", e, doc, "P70_documents", item)

    def condition(self, e, item, cs):
        out = self.out
        state = out.new("evidence", "E3_Condition_State")
        out.add("evidence", item, "P44_has_condition", state)
        out.text("evidence", state, "P3_has_note", self.one["value"][e])
        out.add("evidence", e, "P34_concerned", item)
        out.add("evidence", e, "P35_has_identified", state)
        self.asserted[e] = (item, "P44_has_condition", state)
        return "E14_Condition_Assessment"

    def given_term(self, e, item, cs):
        out = self.out
        given = out.type("evidence", self.one["object"][e])
        out.add("evidence", given, RDFS_LABEL, self.one["label"][e])
        out.add("evidence", item, "P2_has_type", given)
        out.add("evidence", e, "P41_classified", item)
        out.add("evidence", e, "P42_assigned", given)
        self.asserted[e] = (item, "P2_has_type", given)
        return "E17_Type_Assignment"

    def limitation(self, e, item, cs):
        """The number or letter of a copy is an identifier told apart by its type; "of 100" is a dimension so told apart."""
        out, fact = self.out, e
        if e in self.one["designation"]:
            number = out.name("evidence", item, "copyDesignation", self.one["designation"][e], "E42_Identifier")
            self.assign("evidence", e, item, "P1_is_identified_by", number)
            fact = None
        for name, kind in SIZES:
            if e in self.one[name]:
                if fact is None:                               # one assignment, one property: a further one
                    fact = out.new("evidence", "E13_Attribute_Assignment")
                    out.add("evidence", e, "P9_consists_of", fact)
                size = out.dimension("evidence", item, kind, self.one[name][e])
                self.assign("evidence", fact, item, "P43_has_dimension", size)
                fact = None

    def about(self, e, item, cs):
        """A laid-in note, or any other statement: a text about the copy."""
        text = self.out.new("evidence", "E33_Linguistic_Object")
        self.out.add("evidence", text, "P129_is_about", item)
        if e in self.one["value"]:
            self.out.text("evidence", text, "P190_has_symbolic_content", self.one["value"][e])
        self.assign("evidence", e, text, "P129_is_about", item)

    # ---- what the bibliography tells apart within an edition ----------------------------------------------------
    def levels(self):
        out, levels = self.out, collections.defaultdict(set)
        for r in self.rows("SELECT ?s ?c WHERE { ?s wsbv:subdivisionOf ?ed ; a ?c FILTER(STRSTARTS(STR(?c), STR(wsbv:))) }"):
            levels[r["s"]].add(local(r["c"], "wsbv"))
        for r in self.rows("SELECT ?g ?s ?ed ?label ?n ?date ?point ?quote ?size ?scheme WHERE { GRAPH ?g { "
                           "?s wsbv:subdivisionOf ?ed ; rdfs:label ?label ; wsbv:sourceQuote ?quote "
                           "OPTIONAL { ?s wsbv:ordinal ?n } OPTIONAL { ?s bf:originDate ?date } "
                           "OPTIONAL { ?s wsbv:point ?point } "
                           "OPTIONAL { ?s wsbv:seriesSize ?size } OPTIONAL { ?s wsbv:designationScheme ?scheme } } }"):
            layer, s, span = layer_of(r["g"]), r["s"], None
            if "Impression" in levels[s]:                      # a printing is the event that made the copies
                out.add(layer, out.a(layer, s, "F32_Item_Production_Event"), "R27_materialized", r["ed"])
                span = s
            elif "Issue" in levels[s]:                         # an issue or a series is a publication under its edition
                out.a(layer, s, "F3_Manifestation", "E99_Product_Type")
                out.add(layer, s, "P127_has_broader_term", out.a(layer, r["ed"], "E99_Product_Type"))
                if r["date"] is not None:
                    span = out.new(layer, "F30_Manifestation_Creation")
                    out.add(layer, span, "R24_created", s)
                if r["size"] is not None:
                    out.dimension(layer, s, "seriesSize", r["size"])
                if r["scheme"] is not None:
                    out.add(layer, s, "P2_has_type", out.named(layer, r["scheme"].value, "designationScheme"))
            else:                                              # a state or a variant has no class: a type under its edition
                out.a(layer, s, "E55_Type")
                for level in levels[s]:
                    out.add(layer, s, "P2_has_type", out.type(layer, level))
                out.add(layer, s, "P127_has_broader_term", out.a(layer, r["ed"], "E99_Product_Type"))
            if r["date"] is not None and span is not None:
                when = out.new(layer, "E52_Time-Span")
                out.add(layer, span, "P4_has_time-span", when)
                out.add(layer, when, "P82_at_some_time_within", r["date"])
            out.add(layer, s, RDFS_LABEL, r["label"])
            if r["n"] is not None:                             # the number a source gives survives only as a name
                out.name(layer, s, "ordinal", r["n"])
            if r["point"] is not None:
                out.text(layer, s, "P3_has_note", r["point"])
            passage = out.new(layer, "E33_Linguistic_Object")  # the passage of the bibliography that says so
            out.text(layer, passage, "P190_has_symbolic_content", r["quote"])
            out.add(layer, passage, "P67_refers_to", s)
        self.notes["impressions, issues, states, variants and series"] = len(levels)

    # ---- which copy is of which, and why ------------------------------------------------------------------------
    def ties(self):
        out = self.out
        ties = self.rows("SELECT ?g ?a ?item ?p ?of ?basis ?quote ?offset ?run WHERE { GRAPH ?g { "
                         "{ ?a a wsbv:SeriesAssignment ; wsbv:assigns ?item ; wsbv:toSeries ?of } UNION "
                         "{ ?a a rdf:Statement ; rdf:subject ?item ; rdf:predicate ?p ; rdf:object ?of } "
                         "?a wsbv:assignmentBasis ?basis ; wsbv:sourceQuote ?quote ; wsbv:sourceOffset ?offset ; "
                         "prov:wasGeneratedBy ?run } }")
        for r in ties:
            layer, a, item, of = layer_of(r["g"]), r["a"], r["item"], r["of"]
            how = local(r["p"], "wsbv") if r["p"] is not None else "inSeries"
            if how == "inState":                               # a state is a type the copy has
                self.reading(layer, a, r, "E17_Type_Assignment")
                out.add(layer, item, "P2_has_type", of)
                out.add(layer, a, "P41_classified", item)
                out.add(layer, a, "P42_assigned", of)
            else:
                self.reading(layer, a, r)
                if how == "inImpression":                      # the printing produced the copy
                    out.add(layer, of, "R28_produced", item)
                    self.assign(layer, a, of, "R28_produced", item)
                else:                                          # the copy exemplifies the series (written with the copies)
                    self.assign(layer, a, item, "R7_exemplifies", of)
            out.add(layer, a, "P2_has_type", out.named(layer, r["basis"].value, "assignmentBasis"))
        self.notes["copies tied to a series, an impression or a state"] = len(ties)

    # ---- links to other datasets --------------------------------------------------------------------------------
    def links(self):
        out = self.out
        links = self.rows("SELECT ?m ?s ?rel ?o ?method ?signals WHERE { GRAPH wsbg:links { ?m a wsbv:Match ; "
                          "wsbv:matchSubject ?s ; wsbv:matchRelation ?rel ; wsbv:matchObject ?o ; wsbv:method ?method "
                          "OPTIONAL { ?m wsbv:signals ?signals } } }")
        for r in links:                                        # the same, or close: the relation is the property asserted
            m = out.a("links", r["m"], "E13_Attribute_Assignment")
            out.add("links", m, "P140_assigned_attribute_to", r["s"])
            out.add("links", m, "P141_assigned", r["o"])
            out.add("links", m, "P177_assigned_property_of_type", r["rel"])
            through = THROUGH.match(r["method"].value)
            method = through.group(1) if through else r["method"].value
            out.add("links", m, "P32_used_general_technique", out.named("links", method))
            if through:
                item = ox.NamedNode("http://www.wikidata.org/entity/" + through.group(2))
                out.add("links", m, "P15_was_influenced_by", item)
            if r["signals"] is not None:
                out.text("links", m, "P3_has_note", r["signals"])
        self.notes["links to other datasets"] = len(links)

    def unread(self):
        """What is in the machine-made layers and was not read at all."""
        known = {st.PREFIXES[p.split(":")[0]] + p.split(":")[1] for p in READ}
        for layer in CONVERTED_LAYERS:
            for r in self.rows(f"SELECT ?p (COUNT(*) AS ?n) WHERE {{ GRAPH wsbg:{layer} {{ ?s ?p ?o }} }} GROUP BY ?p"):
                if r["p"].value not in known:
                    self.left[f"{layer}: {short(r['p'].value)}"] += int(r["n"].value)


def convert(src):
    """The converted store, and a log of what was made and what was left."""
    c = Conversion(src)
    for step in (c.copies, c.facts, c.levels, c.ties, c.links, c.unread):
        step()
    dest = ox.Store()
    dest.extend(c.out.quads)
    return dest, {"statements": len(c.out.quads), "notes": c.notes, "new_nodes": dict(sorted(c.out.made.items())),
                  "not_converted": dict(sorted(c.left.items()))}


def short(iri):
    for prefix, base in sorted(st.PREFIXES.items(), key=lambda kv: -len(kv[1])):
        if iri.startswith(base) and prefix not in st.UNTIDY_PREFIXES:
            return f"{prefix}:{iri[len(base):]}"
    return iri


def ancestors(cls):
    seen, todo = set(), [cls]
    while todo:
        c = todo.pop()
        if c not in seen:
            seen.add(c)
            todo.extend(CLASSES[c])
    return seen


def violations(dest):
    """Statements that break a declared domain or range, and assignments that lack what their class makes necessary.

    A property's own address given as a value (the object of P177) is not checked.
    """
    types, own = collections.defaultdict(set), collections.defaultdict(set)
    for q in dest.quads_for_pattern(None, st.RDF_TYPE, None, None):
        if q.object.value.startswith((CRM, LRMOO)):
            name = q.object.value.rsplit("/", 1)[-1]
            if name not in CLASSES:
                return [f"{name} is not a declared class"]
            own[q.subject].add(name)
            types[q.subject] |= ancestors(name)
    found, has = collections.Counter(), collections.defaultdict(set)
    for q in dest:
        if q.predicate.value.startswith((CRM, LRMOO)):
            name = q.predicate.value.rsplit("/", 1)[-1]
            has[q.subject].add(name)
            for problem in misfit(name, q, types):
                found[problem] += 1
    for node, classes in own.items():
        for cls in classes & set(NECESSARY):
            if cls == "E13_Attribute_Assignment" and classes & REFINED:
                continue
            for name in NECESSARY[cls]:
                found[f"{cls} without {name}"] += name not in has[node]
    for name, end, limit in (("R7_exemplifies", "subject", "a copy exemplifies more than one publication"),
                             ("R28_produced", "object", "a copy was produced by more than one event"),
                             ("P108_has_produced", "object", "a thing was produced by more than one event")):
        counts = collections.Counter(getattr(q, end) for q in dest.quads_for_pattern(None, term(name), None, None))
        found[limit] += sum(1 for n in counts.values() if n > 1)
    return [f"{k} ({n})" for k, n in sorted(found.items()) if n]


def misfit(name, q, types):
    if name not in PROPERTIES:
        return [f"{name} is not a declared property"]
    domain, range_ = PROPERTIES[name]
    problems = []
    if domain != "E1_CRM_Entity" and domain not in types[q.subject]:
        problems.append(f"{name}: the subject is not declared {domain} ({', '.join(sorted(types[q.subject])) or 'no class'})")
    if range_ in PRIMITIVE:
        if not isinstance(q.object, ox.Literal):
            problems.append(f"{name}: the value is not a literal")
    elif isinstance(q.object, ox.Literal):
        problems.append(f"{name}: a literal where {range_} is declared")
    elif name != "P177_assigned_property_of_type" and range_ != "E1_CRM_Entity" and range_ not in types[q.object]:
        problems.append(f"{name}: the object is not declared {range_}")
    return problems


def terms_used(query):
    return sorted({t.rstrip(".") for t in re.findall(r"\b(?:crm|lrmoo):([A-Za-z0-9_.-]+)", query)})


def devices(query):
    """The general devices a query uses: a type on something else, or a note. With either, an answer is "in part"."""
    return [d for d in DEVICES if d in terms_used(query)]


def same(src, dest, original, rewritten, cols):
    was = {tuple(r.get(c) for c in cols) for r in st.select(src, original)}
    now = {tuple(r.get(c) for c in cols) for r in select(dest, rewritten)}
    return was, now


def compare(src, dest, questions, rewritten):
    """Each question as published, and as written in LRMoo and CIDOC CRM: do the two return the same?

    A question about one edition or one copy is also asked of every other (`each`), so that an answer is not
    the same only for the example the question happens to name.
    """
    original = {q["id"]: q for q in questions}
    report = []
    for q in rewritten:
        was, now = same(src, dest, original[q["id"]]["query"], q["query"], q["compare"])
        row = {"id": q["id"], "verdict": q["verdict"], "needs": q.get("needs", []), "compared": q["compare"],
               "rows": len(was), "rows_lrmoo": len(now), "same": was == now,
               "only_in_the_dataset": sorted(map(list, was - now), key=str)[:5],
               "only_in_lrmoo": sorted(map(list, now - was), key=str)[:5],
               "devices": devices(q["query"]), "local_terms": sorted(set(re.findall(r"\bwsbv:(\w+)", q["query"]))),
               "undeclared": [t for t in terms_used(q["query"]) if t not in CLASSES and t not in PROPERTIES]}
        if "each" in q:
            constant, values = q["each"]["constant"], [r["v"] for r in st.select(src, q["each"]["values"])]
            differ = []
            for v in values:
                a, b = same(src, dest, original[q["id"]]["query"].replace(constant, f"<{v}>"),
                            q["query"].replace(constant, f"<{v}>"), q["compare"])
                if a != b:
                    differ.append(v)
            row.update(asked_of=len(values), differ_for=differ[:5], same=row["same"] and not differ)
        report.append(row)
    return report


def rewritten_questions(root="."):
    return json.loads((Path(root) / "publish" / "lrmoo_questions.json").read_text(encoding="utf-8"))["questions"]


def main(root="."):
    root = Path(root)
    questions = json.loads((root / "web" / "src" / "questions.json").read_text(encoding="utf-8"))["questions"]
    src = st.load(root)
    dest, log = convert(src)
    report = {"date": datetime.date.today().isoformat(), "pyoxigraph": ox.__version__,
              "read": "LRMoo 1.1.1 and CIDOC CRM 7.1.3, Classes and Properties Declarations",
              "conversion": log, "violations": violations(dest),
              "questions": compare(src, dest, questions, rewritten_questions(root))}
    report["count"] = {v: [q["id"] for q in report["questions"] if q["verdict"] == v] for v in ("Declared", "In part")}
    report["ruled_out"] = [q["id"] for q in report["questions"] if q["verdict"] == "Declared" and q["devices"]]
    report["same"] = all(q["same"] for q in report["questions"])
    out = root / "build" / "publish"
    out.mkdir(parents=True, exist_ok=True)
    dest.dump(str(out / "lrmoo.nq"), format=ox.RdfFormat.N_QUADS)
    (out / "lrmoo_report.json").write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1] if len(sys.argv) > 1 else "."), indent=1, ensure_ascii=False))
