# wsb-collection
[![Release](https://img.shields.io/github/release-date-pre/bradleypallen/wsb-collection)](https://github.com/bradleypallen/wsb-collection/releases)
[![Test](https://github.com/bradleypallen/wsb-collection/actions/workflows/test.yml/badge.svg)](https://github.com/bradleypallen/wsb-collection/actions/workflows/test.yml)
[![Publish](https://github.com/bradleypallen/wsb-collection/actions/workflows/publish.yml/badge.svg)](https://github.com/bradleypallen/wsb-collection/actions/workflows/publish.yml)
[![License](https://img.shields.io/github/license/bradleypallen/wsb-collection)](https://github.com/bradleypallen/wsb-collection/blob/main/LICENSE)

## The William S. Burroughs Collection of Bradley P. Allen
An evolving experiment in the application of linked data principles to descriptive bibliography.

### The site
The collection is published at [https://wsburroughs.link](https://wsburroughs.link):

- **Browse and search** the items, with filters for decade, publisher, place, signer, former owner and what is recorded about each copy.
- **Item pages** show the collector's note with the passages highlighted from which each structured fact (signature, inscription, limitation, former owner, condition) was read.
- **People, publishers, places and works** have their own pages, linked to Wikidata, VIAF, the Library of Congress and ISNI where a match was found.

### The data
Every identifier beginning `https://wsburroughs.link/data/` resolves. A browser gets a page; a program asking for RDF gets Turtle, JSON-LD, N-Triples, RDF/XML or TriG. Adding `.ttl` or `.jsonld` to an address picks a format by hand.

```
curl -H "Accept: text/turtle" https://wsburroughs.link/data/Item/naked-lunch-1
```

- **SPARQL**: a read-only endpoint at [https://wsburroughs.link/sparql](https://wsburroughs.link/sparql), with a query page in the browser.
- **Downloads**: everything as [N-Quads](https://wsburroughs.link/dumps/all.nq) or [TriG](https://wsburroughs.link/dumps/all.trig), and one Turtle file per layer.
- **Description**: the dataset, its endpoint and its layers are described in [VoID](https://wsburroughs.link/.well-known/void).

The description written by hand (`data.ttl`) is kept apart from what programs derive from it. Each layer is a named graph: the bibliographic description, the links to other datasets, the copy-level evidence read from item notes, and the local vocabulary. Every derived fact quotes the passage it was read from, and every outbound link records how it was made. Links marked *close* are plausible but unconfirmed, and may be wrong.

### How it is built
- `data.ttl` is the hand-maintained source, described with [BIBFRAME](https://www.loc.gov/bibframe/) and the [Art and Rare Materials](https://github.com/Art-and-Rare-Materials-BF-Ext/arm) ontologies.
- `enrich/` derives the other layers from it. See [ENRICH.md](ENRICH.md) for how it decides, and [REPORT.md](REPORT.md) for what the first run produced and what has not been verified.
- `publish/` serves the layers from an embedded [Oxigraph](https://github.com/oxigraph/oxigraph) store, and `web/` is the React interface.

To run it locally:

```
pip install -r requirements.txt -r requirements-enrich.txt -r requirements-publish.txt
python -m enrich all
(cd web && npm ci && npm run build)
python -m publish serve
```

### License
The software in this repository is made available under an [MIT License](https://github.com/bradleypallen/wsb-collection/blob/252e149277d7657007dc6ba8335c681938070012/LICENSE). The data contained in `data.ttl` is separately made available under a
[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License](https://github.com/bradleypallen/wsb-collection/blob/252e149277d7657007dc6ba8335c681938070012/LICENSE_data).
