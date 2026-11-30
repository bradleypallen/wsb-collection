# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

The William S. Burroughs Collection is a linked data project applying semantic web principles to descriptive bibliography: a hand-maintained RDF catalog of a personal collection (`data.ttl`), a machine-made rendering of the bibliography the collection is identified against (`bibliography/abr50.ttl`), an enrichment pipeline that derives machine layers from the catalog (`enrich/`), a linked data service over an embedded Oxigraph store (`publish/`) and a React interface to it (`web/`), published at wsburroughs.link.

`ONTOLOGY.md` records the modelling decisions (what is reused, what is added and why, competency questions by role) and `WORKFLOWS.md` how the resource was made (the pattern of readers, verifier, reviewers and the owner's decisions, and what each application yielded). A change to the vocabulary or to how a layer is made belongs in them too. `LRMOO.md` reads LRMoo 1.1.1 and CIDOC CRM 7.1.3 against the questions that need a local term; a test holds its table to those questions, so a new question that needs a local term needs a row there, and `ONTOLOGY.md` repeats its two counts.

Software is MIT licensed; the data in `data.ttl` and `bibliography/` is CC BY-NC-SA 4.0 (`LICENSE_data`).

## Commands

```bash
# Dependencies. requirements.txt covers the Datasette site; the enrich pipeline needs pyshacl;
# the linked data service needs pyoxigraph and starlette.
pip install -r requirements.txt -r requirements-enrich.txt -r requirements-publish.txt
pip install datasette-template-sql   # needed locally for the item summary report page
# requirements-enrich.txt and requirements-publish.txt pin exact versions, the ones CI and the
# container run. A machine with older ones can plan a SPARQL query differently and hide a slow one.

# Tests. Always pass tests/ — see "Untracked scratch files" below.
pytest tests/
pytest tests/test_enrich.py::test_place_decisions      # single test

# Lint (same two passes as CI; the first one is the gate)
flake8 enrich tests --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 enrich tests --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

# Enrichment pipeline (run from the repo root; prints a JSON report, exits 1 if validation fails)
python -m enrich all            # offline: collapse, extract, verify, emit, validate, merge
python -m enrich all --online   # the same, plus Wikidata reconciliation
python -m enrich.reconcile . abr50   # reconcile only the entities met in the bibliography (online)
python -m enrich.audit . 30     # draw the fixed-seed accuracy sample into audit_sample.csv

# Linked data service prototype (needs the layers written by `python -m enrich all`)
python -m publish build         # dumps, VoID and the item index into build/publish/
python -m publish serve         # SPARQL, resource URIs, dumps and the web app on http://127.0.0.1:8000
python -m publish.baseline      # every competency question against the catalogue alone, the two source files, and every layer

# Web application (web/, React + Vite + TypeScript). The service serves web/dist if it exists.
cd web && npm ci
npm test                        # vitest; one test: npx vitest run -t "round-trips a search"
npm run build                   # type-check, then build into web/dist
VITE_API_BASE=http://127.0.0.1:8000 npm run dev    # hot reload against a running service

# Check a running copy of the service from the outside (local, or a Cloud Run candidate URL)
python publish/smoke.py http://127.0.0.1:8000

# Build and serve the Datasette site locally
rdf-to-sqlite data.db data.ttl --format turtle --context context.json
datasette serve data.db --metadata metadata.json --template-dir=templates/ --static static:static/
```

## Architecture

### Source of truth

`data.ttl` is edited by hand and is **read, never written** by any code. It describes `bf:Work` / `bf:Instance` / `bf:Item` resources (BIBFRAME plus ARM 1.0) under `https://wsburroughs.link/data/{Work,Instance,Item,Classification}/`. Each item names the edition of the current bibliography it is a copy of (`bf:itemOf wsbi:abr50-…`), which `data.ttl` does not describe. The works and editions it does describe are records made under version 4.0 numbers (`abr40-…`); each says which 5.0 record replaced it (`dcterms:isReplacedBy`). The one exception to "never written" is `bibliography/scripts/repoint.py`, a one-off run on 28 November 2026 at the owner's request that made exactly that change; it is in no pipeline. `bibliography/scripts/arm10.py` is the other: run on 29 November 2026, also at the owner's request, it moved `data.ttl` and `abr50.ttl` from ARM 0.1 to ARM 1.0 as text (the prefix, each descriptive note, two entries of the vocabulary list) and wrote `bibliography/arm10_report.json`. A third, `bibliography/scripts/link_copies.py`, gives a copy that named no edition its `bf:itemOf`, one line each, from the decisions in `bibliography/copies_linked.csv` (twelve on 29 November 2026; a new decision is a new row there, then the script, never a hand-made guess). Agents, places, roles and notes are blank nodes with `rdfs:label` / `rdf:value`; most copy-level description lives as free text in each item's descriptive note, a `bf:Note` with `arm:hasType armnote:descriptiveNote`. Item slugs match the thumbnail filenames in `static/thumbnail/`.

### Bibliography (`bibliography/`)

`abr50.ttl` is every entry of Schottlaender's *Anything But Routine* 5.0 (1,600 works, 2,081 instances) under `…/data/{Work,Instance,Classification}/abr50-…`, in the same shape as `data.ttl` (blank-node agents and places). It is built by the scripts in `bibliography/scripts/` from the two PDFs, which are not in the repository, and then corrected by `review.py apply`; nothing in `enrich/` or `publish/` writes it. `bibliography/README.md` has the model, the review, the 4.0 to 5.0 crosswalk and the list of what is not done.

```bash
# Run from bibliography/scripts/. Neither needs the PDFs.
python review.py verify     # review/llm.jsonl (+ refuted.json) -> accepted.jsonl, rejected.jsonl, report.json
python review.py apply      # accepted values into ../abr50.ttl; safe to run twice
pytest tests/test_bibliography.py tests/test_bibliography_entities.py
```

- Publication statements the rules did split were read a second time by readers who did not see the rules' answer (`review/llm_imprints.jsonl`, 1,176 readings). `check_imprint` keeps a reading only if each place is printed, then a colon, then its publisher, with the date after; one that agrees with the rules confirms them, one that differs goes to a reviewer and, unrefuted, replaces the rule-made statement. A copyright year printed with the date ("1966, ©1959") is not the publication date, and `year_of` in `review_apply.py` gives no `bf:originDate` to an edition whose printed date has no full year ("[197?], ©1959"); what `apply` takes out for that reason is kept in `review/origin_dates_removed.jsonl`. `unstated` handles an item that prints no statement of its own. `review.py imprint-input` and `imprint-review` write the readers' and the reviewer's batches.
- The review (`bibliography/review/`) follows the same verify-or-drop rule as `enrich`: `llm.jsonl` is what a model said the titles and unsplit imprints are and cannot be regenerated by code; `refuted.json` is what a reviewer struck out; `accepted.jsonl` holds only spans found in the citation or the entry heading, with offsets. A new reading is appended to `llm.jsonl` and goes through `verify`, never straight into the Turtle.
- Which title an edition has is decided in `resolve_titles`, not by the model: "———." repeats the title printed just before it (the heading, or an earlier edition's own variant), except that a bracketed descriptor such as "[Promotional Postcard]" is never carried forward.
- `review.py apply` edits `abr50.ttl` as text, block by block, so diffs stay readable; it relies on the line shapes `build_ttl.py` (rdflib) writes. Re-serializing the file with rdflib reorders every blank-node list.

- Statements of responsibility ("Edited by …", "Translated by …") are read by `bibliography/scripts/contributors.py` from each edition's citation and notes into `review/contributors.jsonl`, and `review.py apply` writes them onto the edition as `bf:contribution`, replacing whatever is there. Run `python contributors.py read` before `apply`. The role is never read: it follows from the phrase by the `PHRASES` table, and every role must be a row of `reconciliation/roles.csv` with a relator code looked up at id.loc.gov (a test checks). A statement is read only where the names end where the statement ends; `review/contributors_refuted.json` (`{"ID|statement": reason}`) strikes one out, and a struck statement is dropped whole. An author stays on the work; other contributors are on the edition. Headings in sections E to I that the rules left with nobody were read by a model (`review/llm_authors.jsonl`: the opening that names people and their role, or "none"); `contributors.py authors` keeps a reading only where the statement opens the heading and is followed by what its role prints (`check_author`), and `apply` writes it on the work as printed, for `people()` to split. In `enrich/bibliography.py` a contribution on an edition takes the whole alias list ("Burroughs" there is William S. Burroughs), and `agent_key` treats "J.G." and "J. G." alike.
- Which author an entry has in sections E to I is decided the same way (`repeated_headings`): "———." repeats the author of the nearest heading before it that is not a dash, whatever that heading opens with. `apply` removes an author the repeated heading does not print (the rules had carried Tony Trischka through 44 entries headed "Various Artists.") and keeps the record in `review/authors_removed.jsonl`, which is added to and never rebuilt.
- In `abr50.ttl` agents, places and roles are blank nodes with labels. `enrich/bibliography.py` reads the file and writes `build/abr50.linked.ttl`, which is what the service loads: there they are the collection's `Agent`, `Place` and `Role` resources, shared where the collection has the same name.
- Each instance keeps its citation verbatim (`dcterms:bibliographicCitation`), and each work its entry heading. Titles and publication statements (place, publisher, date) have been through the review; the physical description was split by rule and has not, so show the citation where it matters.
- Items name their 5.0 edition directly. The same link between a 4.0 record and its successor is stated in both files: `dcterms:replaces` here, `dcterms:isReplacedBy` in `data.ttl`. `build_report.json` lists any that `data.ttl` makes and the bibliography does not, and a test fails on one. Queries that go from items to works, editions, publishers or sections use `bf:itemOf/dcterms:replaces?` so the 5.0 edition and the 4.0 record both list the copy. The collector's notes still cite 4.0 numbers, in text that nothing rewrites.
- An item's contributors, imprint and section are read from the 4.0 record where the collection has one that says anything (`store.RECORD`, `common.edition_records`): it names editors and illustrators and is what the note was checked against. Where the 4.0 record is only an identifier, the 5.0 entry is used.
- Version 4.0 uses G22, G23, G24 and C102 twice; the second use is `abr40-g22-2` and so on.

### Datasette site (being replaced)

Still what wsburroughs.link serves until a release or a promoted manual run of the Publish workflow moves traffic to the linked data service.

`rdf-to-sqlite` turns the graph into SQLite using `context.json`: each RDF class becomes a table, and each multi-valued property becomes a `Class_property` join table (`subject`, `object`). `metadata.json` hides those join tables from the Datasette index, so a new property or class in the data usually needs a matching entry in both files. `templates/pages/item-summary-report.html` renders the summary report from an inline `sql()` call (the `datasette-template-sql` plugin), so its SQL depends on those generated table names. Since the items were re-pointed, `bf:itemOf` names editions that are not in `data.ttl`, so this site no longer shows a copy's edition; it is a way back only to the commit before that change.

### Enrichment pipeline (`enrich/`)

`python -m enrich all` runs the stages in a fixed order (`enrich/__main__.py`); each stage reads files the previous one wrote. `ENRICH.md` documents the policy; `REPORT.md` records the first run, what was not verified, and modelling decisions.

1. `entities.py` — collapses blank agent/place/role nodes into one URI per entity (`…/data/{Agent,Place,Role}/`) using `common.norm_key`. Writes `build/data.linked.ttl` and `reconciliation/entities.csv`.
2. `extract.py` — rule-based extraction of formulaic facets (signature, limitation, housing, condition, dealer description) from item notes → `extractions/rules.jsonl`.
3. `verify.py` — checks every assertion from `rules.jsonl` **and** `extractions/llm.jsonl`: the quoted span must be verbatim in the note at its offset, names and numbers grounded in it. Drops ids listed in `extractions/refuted.json`. Writes `accepted.jsonl`, `rejected.jsonl`, and `reconciliation/entities_evidence.csv` for agents that appear only in notes.
4. `evidence.py` — turns accepted assertions into `evidence.ttl`; every node carries `wsbv:sourceQuote` / `wsbv:sourceOffset`. The shapes are ARM 1.0's (`ARM_MIGRATION.md` has the mapping and the owner's nine decisions; do not reintroduce a 0.1 term, and `tests/test_arm10.py` fails on one): a signature is an `arm:Autograph` the copy is `arm:markedBy`, with a `bf:Contribution` whose `bf:role` is the dataset's `Role/signer`; an inscription has an inscriber and a dedicatee the same way; a former owner is the contributor to an `arm:Event` in the copy's `arm:CustodialHistory` (`arm:hasItemHistory`), which keeps `wsbv:basis`; a limitation is a `bf:Note` typed `armnote:limitationNote`; a dust jacket or slipcase is an `arm:Enclosure` typed with an RBMS term. RBMS terms are the Library of Congress's (`http://id.loc.gov/vocabulary/rbmscv/…`); the address of a term's record on a copy keeps its old name (`…/term-rbprov36`). Every role used here is a row of `reconciliation/roles.csv`, where a relator that is not a Library of Congress code is written as a whole address (ARM's `transferer` and `dealer`).
5. `bibliography.py` — the same collapse for `bibliography/abr50.ttl`, written to `build/abr50.linked.ttl`. It runs after `verify.py` so that a name already met in `data.ttl` or in an item note keeps its URI; a name met only in the bibliography gets a new one and a row in `reconciliation/entities_abr50.csv`. Its matching key is looser than `norm_key` (diacritics folded, "Kans." read as "Kansas"). A reviewed publication statement can still print something that is not one body's name, so a string is left on its blank node unless it is safe to call a name: not on a periodical issue, not printed inside a title, not two bodies ("X; distributed by Y"), not listed in `reconciliation/abr50_refuted.csv`, and for an author, printed at the head of the entry it repeats. Every string left out is in `reconciliation/abr50_skipped.csv` with the reason. `people()` reads an author statement written surname first and is pure. A person's full name that the bibliography misprints is resolved through `extractions/aliases.csv` ("Alan Ginsberg" at E150 is Allen Ginsberg; the printed form becomes a `skos:altLabel`); only entries of two words or more are used there, since "Ginsberg" or "Miles" alone are conventions of the collector's notes. A record merged away this way gets a redirect in `MOVED_RESOURCES` in `publish/app.py`.
6. `series.py` — limitation series, the numbered and lettered copies within an edition (`…/data/Series/abr50-a64b.numbered-125`), written to `series.ttl`. `read_note()` reads a series from a note on an edition only in three plain forms ("100 numbered and 26 lettered copies", "50 copies, numbered 1–50", "49 of which are numbered") and `grounded()` drops a reading whose count or kind is not in its passage; both are pure. A note that says the numbering did not happen yields nothing. `extractions/series_refuted.json` lists readings a reviewer struck out. A copy is tied to a series (`wsbv:inSeries`, with a `wsbv:SeriesAssignment` under the item's evidence) only when its own limitation fact gives a number or letter of the same kind and a size that exactly one series of its edition has. `bf:itemOf` is never changed: it names the edition. This stage mints only limitation series; later printings, other issues, states and variants are the next stage's. The vocabulary names the bibliographer's levels (`wsbv:Issue`, of which `wsbv:LimitationSeries` is a kind) and has no covering term: the proposal's "bibliographic unit" was dropped at the owner's request because it is not a term of the field. Do not reintroduce it, or any other invented umbrella term, in `vocab.ttl`, property names or addresses. The series were public as `/data/Unit/…` for a few hours in release 0.5; `moved()` in `publish/app.py` redirects those addresses and the three renamed terms.
7. `impressions.py` — what else the same notes tell apart within an edition: impressions (printings), issues, states and variants, under `…/data/{Impression,Issue,State,Variant}/abr50-a1c.1`, written to `impressions.ttl`. `read_note()` reads seven plain forms (a numbered printing, a run of printings, a printing known by year, a list of reprints, a reissue, numbered states or issues, an unordered pair), `grounded()` drops a reading whose number, date or point is not in its passage, `hedged()` finds the bibliography holding a word at arm's length, and `read_copy()` reads what a copy's note says it is; all are pure. **The class follows the word the note uses and is never re-judged** ("Reprinted" is an impression, "Reissued" an issue); where the bibliography writes “issues” in its own quotation marks or "so-called", or says "variant", the class is `wsbv:Variant`. `wsbv:ordinal` is set only where the note gives a number: listing order is not an order. `wsbv:point` is the note's words, unclassified. Irregular notes are read into `extractions/impressions_llm.jsonl` and pass the same check; `extractions/impressions_refuted.json` strikes a reading out. A copy is tied (`wsbv:inImpression`, `wsbv:inState`) only when its own note names a printing or state and exactly one of its edition answers, by number or, for a later printing, by the copy's year; the record of why is an `rdf:Statement` under the item's evidence, not a new class. None of these is typed `bf:Instance`. Every term cites its source in `vocab.ttl` (Carter and Barker, Tanselle, DCRMR); the four choices behind this were the owner's and are listed in `bibliography/README.md`. Text reprinted from another publication ("Reprinted from Mayfair") is logged and not modelled.
8. `reconcile.py` (only with `--online`) — queries Wikidata and writes `reconciliation/matches.csv`, then runs again over the bibliography's entities (`run(out, "abr50")` → `matches_abr50.csv`, with its own log and candidate file under `build/`), so reconciling one set never rewrites the other's decisions. Names are resolved to items first, then each candidate's properties are read as `(item, key, value)` rows; do not fold these back into one wide query. Every query is logged to `build/reconcile.log` and the raw candidates are kept in `build/reconcile_candidates.json`. The `decide_*` functions are pure so they can be tested without network.
9. `links.py` — writes `links.ttl` from the three entity tables, `roles.csv`, both matches files and optional `overrides.csv`; each link gets a `wsbv:Match` provenance record.
10. `validate.py` — final gate: no blank entities left in the collection's graph, Work/Instance/Item sets unchanged, quotes match offsets, no dangling references, every entity the bibliography names described, every series, impression, issue, state and variant quoting a note its edition carries, SHACL (`shapes.ttl`).
11. `site.py` — merges everything into `build/site.ttl` and `build/context.json` for optional publishing.

Which files are which:

- **Built from the PDFs, which are not here:** `bibliography/abr50_instances.csv`, `abr50_entries.csv`, the crosswalk CSV, and `abr50.ttl` before review.
- **Model and reviewer inputs for the bibliography:** `bibliography/review/llm.jsonl`, `llm_imprints.jsonl`, `refuted.json`, `reviewed.jsonl`. Generated from them and committed: `review/accepted.jsonl`, `rejected.jsonl`, `report.json`, `apply_report.json`, `authors_removed.jsonl`, and the corrected `abr50.ttl`.
- **Hand-maintained inputs:** `data.ttl`, `vocab.ttl` (local `wsbv:` terms, each recording the BIBFRAME/ARM gap it fills), `shapes.ttl`, `reconciliation/roles.csv`, `extractions/aliases.csv`, optional `reconciliation/overrides.csv`, `reconciliation/abr50_refuted.csv` (strings in the bibliography's imprints that are not names).
- **Language-model / reviewer inputs, not reproducible by the code:** `extractions/llm.jsonl`, `extractions/refuted.json`, `extractions/review_misses.json`, `extractions/series_refuted.json`, `extractions/impressions_llm.jsonl`, `extractions/impressions_refuted.json`. New facets needing judgement are appended to `llm.jsonl` and go through the same verifier.
- **Generated and committed:** `links.ttl`, `evidence.ttl`, `series.ttl`, `impressions.ttl`, `extractions/{rules,accepted,rejected}.jsonl`, `extractions/series.jsonl`, `series_rejected.jsonl` and `series_assignments.csv`, `extractions/impressions.jsonl`, `impressions_rejected.jsonl` and `impressions_assignments.csv`, `reconciliation/entities*.csv`, `reconciliation/abr50_skipped.csv`. The two `matches*.csv` files are written only by an online run and, as committed, decide the links of every offline build.
- **Generated and ignored:** `build/`, `*.db`.

Agents say what kind they are only where it is known: people are `bf:Person`; an agent met only in an item note is `bf:Person` or `bf:Organization` by the form of its name (`verify.ORG_WORDS`); publishers stay plain `bf:Agent`, at the owner's decision, because the bibliography does not say what kind of body each is.

Design rule throughout: **precision over recall** — anything uncertain is dropped and logged with a reason, not queued for review.

Regeneration is not byte-stable: `links.ttl`, `evidence.ttl`, `series.ttl` and `impressions.ttl` embed the run date, and the `titles` column of `reconciliation/entities.csv` reorders between runs. Expect that noise in diffs.

### Linked data service (`publish/`)

The replacement for the Datasette site, deployed by the Publish workflow. One Starlette process embeds an in-memory Oxigraph store (`pyoxigraph`), loaded at start-up from the layer files with **one named graph per layer** (`https://wsburroughs.link/graph/{data,links,evidence,series,impressions,vocab,abr50,meta}`). The `abr50` graph is `build/abr50.linked.ttl`, the bibliography with entity URIs; it is five times the size of the rest together.

- The dataset description (VoID) is `void_description()` in `store.py`: the hand-written block in `data.ttl` (`wsb: a void:Dataset`), one subset per layer, and statistics counted when the store loads (`statistics()`: total triples, a class partition for each of `COUNTED_CLASSES`, a linkset per link target and predicate). It is served at `/`, `/.well-known/void` and `void.ttl`. A number is never written by hand there; a new class worth counting is added to `COUNTED_CLASSES`. A limitation series is typed `wsbv:Issue` and `bf:Instance`, so both counts include the series.
- `store.py` — loads the graphs, describes a resource, writes dumps, `search-index.json` and `build_report.json` (which records how many held editions are matched to the bibliography, and lists any that are not). Resource documents are built by `describe()`, not SPARQL `DESCRIBE`, because the latter stops at blank nodes and would drop every note and publication statement. An item's document also includes the evidence nodes minted under it.
- `app.py` — `/sparql` (queries only), content negotiation and extensions (`.ttl`, `.nt`, `.jsonld`, `.rdf`, `.trig`, `.nq`, `.html`) on `/data/...` and `/vocab/...`, `/.well-known/void`, `/dumps/`. The request path is mapped onto `https://wsburroughs.link`, so the dataset's own URIs resolve on any host.
- HTML responses: if `web/dist/index.html` exists, the service returns that application shell with the page title, a plain rendering of the resource inside `<div id="root">` and the resource as a JSON-LD island; otherwise it returns the plain rendering alone. `web/index.html` must keep `<div id="root"></div>` exactly, because the service replaces that string.
- The endpoint is read-only by construction: update requests are refused before parsing, and `SERVICE` is refused because pyoxigraph would otherwise make outbound requests on a caller's behalf. Keep both refusals if the query handler changes.
- Requests are logged as JSON lines to `build/publish/access.log`.
- Responses over 4 kB are gzip-compressed for clients that accept it (`GZipMiddleware`). The agents list, its three query results, the item index and the script come to 1.35 MB plain and 176 kB compressed.

### Web application (`web/`)

A React single-page app that is a client of the service above and owns the HTML for the same paths (`/`, `/data/...`, `/vocab/...`, `/sparql`, `/about`), so routes in `src/App.tsx` and in `publish/app.py` have to stay in step.

- The item page fetches three documents: the item, the 5.0 edition it names, and the 4.0 record that edition replaced (found as an inbound `dcterms:isReplacedBy`). Other copies of an edition are its inbound `bf:itemOf`; there is no `bf:hasItem` any more.
- Works and editions exist twice: under 4.0 numbers in the `data` graph and under 5.0 numbers in `abr50`. The class lists leave out a record that a later one replaces, the home page counts the two apart, and a query that counts per member starts from the items (a few hundred), not from the members (thousands): the earlier single query took three seconds once the bibliography was loaded.
- In a query with a `UNION`, say inside each branch that `?item a bf:Item`, never once after the union. Stated after, Oxigraph works out every connection in the dataset before keeping the items: the per-agent item count took 1.7 seconds here and 4.6 on the live service, and the related-items query took a second for Burroughs, against a few milliseconds each with the pattern inside the branches. A test (`test_the_queries_behind_the_lists_start_from_the_items`) reads both queries out of the TypeScript, refuses the slow shape and times them.
- Pages for people, publishers and places list the editions of the bibliography that name them as well as the copies held. That query finds the editions in a sub-select starting from the name and only then joins titles; as one flat pattern with `DISTINCT` and `ORDER BY` it took five seconds for Burroughs's 1,553 editions. Sorting is done in the page.
- A limitation series is a resource under `/data/Series/` and is shown by the generic resource page; the item page reads a copy's series from `search-index.json` (`series`). Impressions, issues, states and variants are shown the same way (`WITHIN` in `Resource.tsx`), and a copy's printing and state come from the index (`impression`, `state`). `bibliographyNumber` takes the last dotted part off such an address only under those classes, because an entry's own number can hold a full stop (G89.2).
- **Three data sources, no others.** `search-index.json` (every item, loaded once; search and facets run in memory in `src/search.ts`), the resource's own JSON-LD document (`fetchDoc` requests `{path}.jsonld`; `src/rdf.ts` reads the flat expanded JSON-LD pyoxigraph emits), and SPARQL for anything across resources (related items, class lists). Adding a field to browse or filter on means adding it to `search_index()` in `publish/store.py` first.
- Item pages highlight the passages of the descriptive note that evidence nodes quote, using `wsbv:sourceOffset` and `wsbv:sourceQuote`.
- Links to the dataset's own IRIs are router links; links to a format (`.ttl`, `.jsonld`) are plain anchors because they leave the app for the service.
- **Competency questions live in one file**, `web/src/questions.json` (`roles`, and `questions` with `id`, `role`, `question`, `query`). Three things read it: the Queries page (`pages/Sparql.tsx`, the menu item once labelled "SPARQL") lists them by role and runs one from `/sparql?cq=B1`; `ONTOLOGY.md` prints each question and query and links each number to that address; and `tests/test_docs.py` runs every query and fails if the document and the file differ. Change a question in the file and in `ONTOLOGY.md` together. `publish/baseline.py` reads the file too: it measures which questions the hand-written catalogue and the two source files can answer and writes `build/publish/baseline_report.json`, and a test holds the table in `ONTOLOGY.md` ("Where the answers come from") to it, so a new question changes that table as well. The address `/sparql` is the endpoint and stays; `?q=` still carries a whole query.
- An effect must not return an expression's value (`useEffect(() => window.scrollTo(0, 0))` crashed navigation); use a block body.
- Avoid directory names the root `.gitignore` swallows (`lib/`, `build/`, `dist/`, `bin/`, `env/`).

### Container (`Dockerfile`)

Two stages: Node builds `web/dist`; Python installs the enrich and publish requirements, runs `python -m enrich all` (offline, so `reconciliation/matches.csv` and `overrides.csv` as committed decide the links) and `python -m publish build`, then starts `python -m publish serve --host 0.0.0.0 --no-build --log -` as a non-root user on `$PORT`. A failed validation fails the image build. Nothing is written at run time. Of `bibliography/` only `abr50.ttl` is copied in. `.dockerignore` is an allowlist: a new top-level file or directory the image needs must be added both there and to a `COPY` line.

### CI (`.github/workflows/`)

- **Test** — push/PR to `main`. Python 3.12, matching the `Dockerfile`: flake8 then bare `pytest`. Node 22: `npm ci`, `npm test`, `npm run build` in `web/`.
- **Enrich** — manual dispatch, Python 3.11: runs the pipeline (online by default), then commits `links.ttl`, `evidence.ttl`, `series.ttl`, `impressions.ttl`, `reconciliation/` and `extractions/`.
- **Publish** — on release, or by hand: runs the Test workflow's jobs, then `gcloud run deploy --source .` builds the `Dockerfile` with Cloud Build and deploys a revision of the `wsb-collection` service **with no traffic**, tagged `candidate`. `publish/smoke.py` checks the candidate's own URL; only if it passes is traffic moved (`update-traffic --to-latest`). A manual run stops after the check unless `promote` is ticked. Each revision is capped at two instances (`MAX_INSTANCES`) and requests at 60 seconds (`REQUEST_TIMEOUT`), so a flood of SPARQL queries costs availability, not money. This replaced the `datasette publish cloudrun` deployment; `metadata.json`, `templates/`, `context.json` and the Datasette entries in `requirements.txt` are kept only as a way back.

## Untracked scratch files

The repo root holds many untracked scripts and Turtle files (`schottlaender_*`, `create_*`, `extract_*`, `query_*`, root-level `test_*.py`, …). Nothing tracked or in CI references them. Bare `pytest` and `flake8 .` pick them up locally, which is why the commands above are scoped to `tests/` and `enrich`.
