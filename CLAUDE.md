# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

The William S. Burroughs Collection is a linked data project applying semantic web principles to descriptive bibliography: a hand-maintained RDF catalog of a personal collection (`data.ttl`), an enrichment pipeline that derives machine layers from it (`enrich/`), a linked data service over an embedded Oxigraph store (`publish/`) and a React interface to it (`web/`), published at wsburroughs.link.

Software is MIT licensed; the data in `data.ttl` is CC BY-NC-SA 4.0 (`LICENSE_data`).

## Commands

```bash
# Dependencies. requirements.txt covers the Datasette site; the enrich pipeline needs pyshacl;
# the linked data service needs pyoxigraph and starlette.
pip install -r requirements.txt -r requirements-enrich.txt -r requirements-publish.txt
pip install datasette-template-sql   # needed locally for the item summary report page

# Tests. Always pass tests/ — see "Untracked scratch files" below.
pytest tests/
pytest tests/test_enrich.py::test_place_decisions      # single test

# Lint (same two passes as CI; the first one is the gate)
flake8 enrich tests --count --select=E9,F63,F7,F82 --show-source --statistics
flake8 enrich tests --count --exit-zero --max-complexity=10 --max-line-length=127 --statistics

# Enrichment pipeline (run from the repo root; prints a JSON report, exits 1 if validation fails)
python -m enrich all            # offline: collapse, extract, verify, emit, validate, merge
python -m enrich all --online   # the same, plus Wikidata reconciliation
python -m enrich.audit . 30     # draw the fixed-seed accuracy sample into audit_sample.csv

# Linked data service prototype (needs the layers written by `python -m enrich all`)
python -m publish build         # dumps, VoID and the item index into build/publish/
python -m publish serve         # SPARQL, resource URIs, dumps and the web app on http://127.0.0.1:8000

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

`data.ttl` is edited by hand and is **read, never written** by any code. It describes `bf:Work` / `bf:Instance` / `bf:Item` resources (BIBFRAME plus the ARM ontologies) under `https://wsburroughs.link/data/{Work,Instance,Item,Classification}/`. Agents, places, roles and notes are blank nodes with `rdfs:label` / `rdf:value`; most copy-level description lives as free text in each item's `arm:DescriptiveNote`. Item slugs match the thumbnail filenames in `static/thumbnail/`.

### Datasette site (being replaced)

Still what wsburroughs.link serves until a release or a promoted manual run of the Publish workflow moves traffic to the linked data service.

`rdf-to-sqlite` turns the graph into SQLite using `context.json`: each RDF class becomes a table, and each multi-valued property becomes a `Class_property` join table (`subject`, `object`). `metadata.json` hides those join tables from the Datasette index, so a new property or class in the data usually needs a matching entry in both files. `templates/pages/item-summary-report.html` renders the summary report from an inline `sql()` call (the `datasette-template-sql` plugin), so its SQL depends on those generated table names.

### Enrichment pipeline (`enrich/`)

`python -m enrich all` runs the stages in a fixed order (`enrich/__main__.py`); each stage reads files the previous one wrote. `ENRICH.md` documents the policy; `REPORT.md` records the first run, what was not verified, and modelling decisions.

1. `entities.py` — collapses blank agent/place/role nodes into one URI per entity (`…/data/{Agent,Place,Role}/`) using `common.norm_key`. Writes `build/data.linked.ttl` and `reconciliation/entities.csv`.
2. `extract.py` — rule-based extraction of formulaic facets (signature, limitation, housing, condition, dealer description) from item notes → `extractions/rules.jsonl`.
3. `verify.py` — checks every assertion from `rules.jsonl` **and** `extractions/llm.jsonl`: the quoted span must be verbatim in the note at its offset, names and numbers grounded in it. Drops ids listed in `extractions/refuted.json`. Writes `accepted.jsonl`, `rejected.jsonl`, and `reconciliation/entities_evidence.csv` for agents that appear only in notes.
4. `evidence.py` — turns accepted assertions into `evidence.ttl`; every node carries `wsbv:sourceQuote` / `wsbv:sourceOffset`.
5. `reconcile.py` (only with `--online`) — queries Wikidata and writes `reconciliation/matches.csv`. Names are resolved to items first, then each candidate's properties are read as `(item, key, value)` rows; do not fold these back into one wide query. Every query is logged to `build/reconcile.log` and the raw candidates are kept in `build/reconcile_candidates.json`. The `decide_*` functions are pure so they can be tested without network.
6. `links.py` — writes `links.ttl` from the entity tables, `roles.csv`, `matches.csv` and optional `overrides.csv`; each link gets a `wsbv:Match` provenance record.
7. `validate.py` — final gate: no blank entities left, Work/Instance/Item sets unchanged, quotes match offsets, no dangling references, SHACL (`shapes.ttl`).
8. `site.py` — merges everything into `build/site.ttl` and `build/context.json` for optional publishing.

Which files are which:

- **Hand-maintained inputs:** `data.ttl`, `vocab.ttl` (local `wsbv:` terms, each recording the BIBFRAME/ARM gap it fills), `shapes.ttl`, `reconciliation/roles.csv`, `extractions/aliases.csv`, optional `reconciliation/overrides.csv`.
- **Language-model / reviewer inputs, not reproducible by the code:** `extractions/llm.jsonl`, `extractions/refuted.json`, `extractions/review_misses.json`. New facets needing judgement are appended to `llm.jsonl` and go through the same verifier.
- **Generated and committed:** `links.ttl`, `evidence.ttl`, `extractions/{rules,accepted,rejected}.jsonl`, `reconciliation/entities*.csv`.
- **Generated and ignored:** `build/`, `*.db`.

Design rule throughout: **precision over recall** — anything uncertain is dropped and logged with a reason, not queued for review.

Regeneration is not byte-stable: `links.ttl` and `evidence.ttl` embed the run date, and the `titles` column of `reconciliation/entities.csv` reorders between runs. Expect that noise in diffs.

### Linked data service (`publish/`)

The replacement for the Datasette site, deployed by the Publish workflow. One Starlette process embeds an in-memory Oxigraph store (`pyoxigraph`), loaded at start-up from the layer files with **one named graph per layer** (`https://wsburroughs.link/graph/{data,links,evidence,vocab,meta}`).

- `store.py` — loads the graphs, describes a resource, writes dumps and `search-index.json`. Resource documents are built by `describe()`, not SPARQL `DESCRIBE`, because the latter stops at blank nodes and would drop every note and publication statement. An item's document also includes the evidence nodes minted under it.
- `app.py` — `/sparql` (queries only), content negotiation and extensions (`.ttl`, `.nt`, `.jsonld`, `.rdf`, `.trig`, `.nq`, `.html`) on `/data/...` and `/vocab/...`, `/.well-known/void`, `/dumps/`. The request path is mapped onto `https://wsburroughs.link`, so the dataset's own URIs resolve on any host.
- HTML responses: if `web/dist/index.html` exists, the service returns that application shell with the page title, a plain rendering of the resource inside `<div id="root">` and the resource as a JSON-LD island; otherwise it returns the plain rendering alone. `web/index.html` must keep `<div id="root"></div>` exactly, because the service replaces that string.
- The endpoint is read-only by construction: update requests are refused before parsing, and `SERVICE` is refused because pyoxigraph would otherwise make outbound requests on a caller's behalf. Keep both refusals if the query handler changes.
- Requests are logged as JSON lines to `build/publish/access.log`.

### Web application (`web/`)

A React single-page app that is a client of the service above and owns the HTML for the same paths (`/`, `/data/...`, `/vocab/...`, `/sparql`, `/about`), so routes in `src/App.tsx` and in `publish/app.py` have to stay in step.

- **Three data sources, no others.** `search-index.json` (every item, loaded once; search and facets run in memory in `src/search.ts`), the resource's own JSON-LD document (`fetchDoc` requests `{path}.jsonld`; `src/rdf.ts` reads the flat expanded JSON-LD pyoxigraph emits), and SPARQL for anything across resources (related items, class lists). Adding a field to browse or filter on means adding it to `search_index()` in `publish/store.py` first.
- Item pages highlight the passages of the descriptive note that evidence nodes quote, using `wsbv:sourceOffset` and `wsbv:sourceQuote`.
- Links to the dataset's own IRIs are router links; links to a format (`.ttl`, `.jsonld`) are plain anchors because they leave the app for the service.
- An effect must not return an expression's value (`useEffect(() => window.scrollTo(0, 0))` crashed navigation); use a block body.
- Avoid directory names the root `.gitignore` swallows (`lib/`, `build/`, `dist/`, `bin/`, `env/`).

### Container (`Dockerfile`)

Two stages: Node builds `web/dist`; Python installs the enrich and publish requirements, runs `python -m enrich all` (offline, so `reconciliation/matches.csv` and `overrides.csv` as committed decide the links) and `python -m publish build`, then starts `python -m publish serve --host 0.0.0.0 --no-build --log -` as a non-root user on `$PORT`. A failed validation fails the image build. Nothing is written at run time. `.dockerignore` is an allowlist: a new top-level file or directory the image needs must be added both there and to a `COPY` line.

### CI (`.github/workflows/`)

- **Test** — push/PR to `main`. Python 3.12, matching the `Dockerfile`: flake8 then bare `pytest`. Node 22: `npm ci`, `npm test`, `npm run build` in `web/`.
- **Enrich** — manual dispatch, Python 3.11: runs the pipeline (online by default), then commits `links.ttl`, `evidence.ttl`, `reconciliation/` and `extractions/`.
- **Publish** — on release, or by hand: runs the Test workflow's jobs, then `gcloud run deploy --source .` builds the `Dockerfile` with Cloud Build and deploys a revision of the `wsb-collection` service **with no traffic**, tagged `candidate`. `publish/smoke.py` checks the candidate's own URL; only if it passes is traffic moved (`update-traffic --to-latest`). A manual run stops after the check unless `promote` is ticked. Each revision is capped at two instances (`MAX_INSTANCES`) and requests at 60 seconds (`REQUEST_TIMEOUT`), so a flood of SPARQL queries costs availability, not money. This replaced the `datasette publish cloudrun` deployment; `metadata.json`, `templates/`, `context.json` and the Datasette entries in `requirements.txt` are kept only as a way back.

## Untracked scratch files

The repo root holds many untracked scripts and Turtle files (`schottlaender_*`, `create_*`, `extract_*`, `query_*`, root-level `test_*.py`, …). Nothing tracked or in CI references them. Bare `pytest` and `flake8 .` pick them up locally, which is why the commands above are scoped to `tests/` and `enrich`.
