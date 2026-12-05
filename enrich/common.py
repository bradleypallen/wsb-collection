"""Shared namespaces and helpers for the wsb-collection enrichment pipeline."""
import re
import unicodedata
from pathlib import Path

from rdflib import Graph, Namespace

BF = Namespace("http://id.loc.gov/ontologies/bibframe/")
BFLC = Namespace("http://id.loc.gov/ontologies/bflc/")
# ARM 1.0 (March 2021) is one ontology. Version 0.1 had three, for core, activities and custodial
# history; 1.0 dropped the last two in favour of bf:Contribution and generic events.
ARM = Namespace("https://w3id.org/arm/ontology/1.0/")
ARMNOTE = Namespace("https://w3id.org/arm/vocabularies/1.0/note_types/")
ARMREL = Namespace("https://w3id.org/arm/vocabularies/1.0/relator/")
# The RBMS Controlled Vocabulary, as the Library of Congress publishes it.
RBMS = Namespace("http://id.loc.gov/vocabulary/rbmscv/")
DC = Namespace("http://purl.org/dc/elements/1.1/")
DCT = Namespace("http://purl.org/dc/terms/")
PROV = Namespace("http://www.w3.org/ns/prov#")
SKOS = Namespace("http://www.w3.org/2004/02/skos/core#")
WD = Namespace("http://www.wikidata.org/entity/")
REL = Namespace("http://id.loc.gov/vocabulary/relators/")
WSB = Namespace("https://wsburroughs.link/")
WSBD = Namespace("https://wsburroughs.link/data/")
WSBV = Namespace("https://wsburroughs.link/vocab/")
# Anything But Routine 5.0, the bibliography itself: the record bibliography/abr50.ttl keeps of it
# (review_apply.EDITION_50), which says where it is published. https://wsburroughs.link/abr50 is
# this site's rendering of it, a dataset, and is not what tells one printing from another.
BIBLIOGRAPHY_50 = WSBD["Instance/anything-but-routine-5.0"]

PREFIXES = {
    "bf": BF, "bflc": BFLC, "arm": ARM, "armnote": ARMNOTE, "armrel": ARMREL,
    "rbms": RBMS, "dc": DC, "dcterms": DCT, "prov": PROV, "skos": SKOS,
    "wd": WD, "rel": REL, "wsb": WSB, "wsbv": WSBV,
    "wsbit": Namespace(WSBD + "Item/"), "wsbi": Namespace(WSBD + "Instance/"),
    "wsbw": Namespace(WSBD + "Work/"), "wsbc": Namespace(WSBD + "Classification/"),
    "wsba": Namespace(WSBD + "Agent/"), "wsbp": Namespace(WSBD + "Place/"),
    "wsbr": Namespace(WSBD + "Role/"), "wsbe": Namespace(WSBD + "Evidence/"),
}


def new_graph():
    g = Graph()
    for prefix, ns in PREFIXES.items():
        g.bind(prefix, ns, override=True)
    return g


def load(path):
    g = new_graph()
    g.parse(str(path), format="turtle")
    return g


def write(g, path):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    g.serialize(destination=str(path), format="turtle")


def norm_key(label):
    """Conservative matching key: only differences that cannot change identity."""
    s = unicodedata.normalize("NFKC", label).strip()
    s = s.replace("[", "").replace("]", "").replace("?", "")
    s = s.replace("&", " and ").replace("/", " ")
    s = re.sub(r"^the\s+", "", s, flags=re.I)
    s = re.sub(r"[^\w\s]", "", s)
    return re.sub(r"\s+", " ", s).strip().lower()


def clean_label(label):
    """Display form: brackets and query marks are transcription, not name."""
    s = unicodedata.normalize("NFKC", label).strip()
    s = s.replace("[", "").replace("]", "").replace("?", "")
    return re.sub(r"\s+", " ", s).strip()


# Letters that Unicode decomposition leaves whole, and marks used in romanised Cyrillic.
# Without these "Wołowiec" would be addressed as "wo-owiec".
SLUG_FOLD = str.maketrans({"ı": "i", "ł": "l", "Ł": "L", "ø": "o", "Ø": "O", "đ": "d", "Đ": "D", "ð": "d",
                           "þ": "th", "ß": "ss", "æ": "ae", "Æ": "AE", "œ": "oe", "Œ": "OE", "ʹ": "", "ʺ": ""})


def slugify(label):
    s = unicodedata.normalize("NFKD", clean_label(label).translate(SLUG_FOLD))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    s = s.replace("&", " and ")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "x"


def edition_records(g, item):
    """The records in data.ttl that describe an item's edition.

    An item names an edition of the current bibliography (5.0), which data.ttl does not
    describe. The description the collection has of that edition is the version 4.0 record
    it replaced, which says so itself (dcterms:isReplacedBy); that is where the editor,
    illustrator and translator of a copy are recorded. An item recorded against an edition
    data.ttl does describe gets that record, as before.
    """
    out = []
    for p in (BF.itemOf, BF.instanceOf):
        for edition in g.objects(item, p):
            out.append(edition)
            out += sorted(g.subjects(DCT.isReplacedBy, edition))
    return out


def local(uri):
    return str(uri).rstrip("/").rsplit("/", 1)[-1]
