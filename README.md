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
- **People, publishers, places and works** have their own pages, linked to Wikidata, VIAF, the Library of Congress and ISNI where a match was found. A publisher's page lists the copies in the collection and every edition the bibliography gives it.
- **Limitation series**: where the bibliography says an edition includes "100 numbered copies signed by Burroughs" or "26 lettered copies", that group has a page of its own, and a copy whose note says "Z of 26" is listed under it.
- **Printings, issues, states and variants**: where a note in the bibliography tells copies of an edition apart ("2nd printing, 1965", "Reprinted in 1970 and 1973", "1st state: .50¢ cover price"), each has a page of its own with the point that distinguishes it, in the note's words. What each is called follows the word the note uses. A copy whose own note says "second state" or "third printing" is listed under the one that answers.
- **The bibliography**: every entry of Brian E. C. Schottlaender's [*Anything But Routine* 5.0](https://escholarship.org/uc/item/61h5s0mr) has a page with its citation as printed, whether or not the collection holds a copy, and each copy is shown with the number its edition has there.

### The data
Every identifier beginning `https://wsburroughs.link/data/` resolves. A browser gets a page; a program asking for RDF gets Turtle, JSON-LD, N-Triples, RDF/XML or TriG. Adding `.ttl` or `.jsonld` to an address picks a format by hand.

```
curl -H "Accept: text/turtle" https://wsburroughs.link/data/Item/naked-lunch-1
```

- **SPARQL**: a read-only endpoint at [https://wsburroughs.link/sparql](https://wsburroughs.link/sparql). In a browser the same address is the Queries page, which lists thirty-three questions the data is meant to answer, grouped by who would ask them, and runs each at a click.
- **Downloads**: everything as [N-Quads](https://wsburroughs.link/dumps/all.nq) or [TriG](https://wsburroughs.link/dumps/all.trig), and one Turtle file per layer.
- **Description**: the dataset, its endpoint and its layers are described in [VoID](https://wsburroughs.link/.well-known/void).

The description written by hand (`data.ttl`) is kept apart from what programs derive from it. Each layer is a named graph: the bibliographic description, the links to other datasets, the copy-level evidence read from item notes, the local vocabulary, and the bibliography (*Anything But Routine* 5.0). Every derived fact quotes the passage it was read from, and every outbound link records how it was made. Links marked *close* are plausible but unconfirmed, and may be wrong.

### Architecture

```mermaid
flowchart LR
    data["data.ttl<br/>written by hand"] --> enrich["enrich/<br/>derive, verify, validate"]
    wikidata[("Wikidata")] -.-> enrich
    enrich --> layers["layers<br/>data, links, evidence, vocab"]
    layers --> service["publish/<br/>Oxigraph store + HTTP service"]
    abr["bibliography/abr50.ttl<br/>Anything But Routine 5.0"] --> enrich
    enrich --> book["abr50 layer<br/>the bibliography with shared identifiers"]
    book --> service
    service --> sparql["SPARQL endpoint"]
    service --> uris["resolvable identifiers<br/>HTML or RDF"]
    service --> dumps["downloads and VoID"]
    service --> web["web/<br/>React interface"]
```

**Source.** `data.ttl` is the catalogue itself, written by hand. It describes works, editions and the items in the collection with [BIBFRAME](https://www.loc.gov/bibframe/) and the [Art and Rare Materials](https://github.com/Art-and-Rare-Materials-BF-Ext/arm) ontologies. No program writes to it.

**Bibliography** (`bibliography/`). Every entry of *Anything But Routine* 5.0 as works and editions, made by program from the text of the bibliography and published as a layer of its own. Each edition keeps its citation as printed. Titles and publication statements were then read by a language model and kept only where they are found word for word in the printed text; the physical description was split by rule and has not been reviewed. Each edition also names the version 4.0 number it replaces. The catalogue records each copy against its 5.0 edition and keeps the records it made under 4.0 numbers, each naming its successor, so every 4.0 address still resolves and the collector's notes, which cite 4.0 numbers, can still be followed. [bibliography/README.md](bibliography/README.md) describes the model, the crosswalk between the two versions and what is not yet done.

**Enrichment** (`enrich/`). A pipeline derives everything else from the source, and can be rerun at any time:

- It gives each person, publisher, place and role one identifier, in place of the unnamed nodes the source uses. The bibliography's publishers, places and authors get the same identifiers, so Grove Press is one record whether or not the collection holds a copy; a string in the bibliography that is not safely a name is left as text and listed with the reason.
- It reads facts about each copy (signatures, inscriptions, limitation, former owners, condition) out of the item notes. Every fact must quote the passage it came from, and anything that cannot be verified against the note is dropped.
- It links people, publishers and places to Wikidata, and through it to VIAF, the Library of Congress and ISNI, recording how each link was made. The matching against Wikidata is a separate online run whose decisions are kept in the repository, so a build needs no network.
- It validates the result, and a failed validation stops the build.

[ENRICH.md](ENRICH.md) explains how it decides; [REPORT.md](REPORT.md) records what the first run produced and what has not been verified.

**Service** (`publish/`). One small Python process loads the layers into an in-memory [Oxigraph](https://github.com/oxigraph/oxigraph) store, one named graph per layer, and serves everything from it: the SPARQL endpoint, each identifier as a page or as RDF, the downloads and the dataset description. It is read-only: there is no way to change the data through it. Because the store is rebuilt from the files at start-up, there is no database to maintain.

**Interface** (`web/`). A React application served by the same process at the same addresses. It is a client of the public data like any other: it loads an index of the items for search and filtering, reads each record's own linked data document, and uses the SPARQL endpoint for anything that spans records. Record pages are readable without scripts.

**Deployment.** A release, or a manual run of the Publish workflow, builds one container image holding the interface, the data and the service, and deploys it to Google Cloud Run. The new version first runs with no visitors and is checked from the outside; only if every check passes does it replace the live one. The service is capped at two instances.

To run it locally:

```
pip install -r requirements.txt -r requirements-enrich.txt -r requirements-publish.txt
python -m enrich all
(cd web && npm ci && npm run build)
python -m publish serve
```

### Design and method

- [ONTOLOGY.md](ONTOLOGY.md): which vocabularies are reused and how, which terms were added and why, what the terms for impression, issue, state and variant attach to in BIBFRAME and in LRMoo, the decisions behind those choices, how the reused vocabularies are used against their own declarations, and thirty-three competency questions for six kinds of reader, each given as a query that a test runs on every build.
- [LRMOO.md](LRMOO.md): what LRMoo 1.1.1 and CIDOC CRM 7.1.3 can say for the eighteen questions that need a local term here, read from their declarations level by level and question by question, and then tested: what those questions read is converted to the two models, and each question, written again for the converted data, has to return the same answer.
- [ARM_MIGRATION.md](ARM_MIGRATION.md): the move from version 0.1 to version 1.0 of the Art and Rare Materials extension to BIBFRAME, term by term, and the nine decisions it took.
- [WORKFLOWS.md](WORKFLOWS.md): how the resource was made by an AI coding agent under the owner's direction. It sets out the pattern of rule and model readers, a verifier, independent reviewers and the owner's decisions; the pipeline that pattern produced; and what each application of it yielded.

### License
The software in this repository, and with it the vocabulary in `vocab.ttl` and the shapes in `shapes.ttl`, is made available under an [MIT License](https://github.com/bradleypallen/wsb-collection/blob/252e149277d7657007dc6ba8335c681938070012/LICENSE). The data are separately made available under a
[Creative Commons Attribution-NonCommercial-ShareAlike 4.0 International License](https://github.com/bradleypallen/wsb-collection/blob/252e149277d7657007dc6ba8335c681938070012/LICENSE_data): the catalogue in `data.ttl`; the rendering of *Anything But Routine* 5.0 in `bibliography/`, derived from a work Brian E. C. Schottlaender published under the same licence; and what is derived from those two, which is `links.ttl`, `evidence.ttl`, `series.ttl`, `impressions.ttl` and the files in `extractions/` and `reconciliation/`. `series.ttl`, `impressions.ttl` and the files they are made from quote the bibliography's notes word for word, so its share-alike term reaches them.
