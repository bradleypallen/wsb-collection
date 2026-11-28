# Enrichment pipeline

Generates two machine layers on top of `data.ttl`, which is read and never written.

| File | What it holds |
|---|---|
| `build/data.linked.ttl` | `data.ttl` with one URI per distinct agent, place and role in place of blank nodes. Build artifact. |
| `links.ttl` | Outbound links for those entities (LC relators, Wikidata, VIAF, LCNAF), each with a `wsbv:Match` record of how it was made. |
| `evidence.ttl` | Copy-level facts read from item notes: signatures, inscriptions, limitation, former owners, housing, condition, laid-in material, dealer descriptions. Each node quotes the passage it came from. |
| `vocab.ttl` | Local terms used where BIBFRAME and ARM have none, with the gap each one fills. |
| `shapes.ttl` | SHACL shapes the layers must satisfy. |

Both layers can be deleted and rebuilt at any time.

## Run

```
pip install -r requirements.txt -r requirements-enrich.txt
python -m enrich all            # offline: collapse, extract, verify, emit, validate
python -m enrich all --online   # the same, plus Wikidata reconciliation
pytest tests/test_enrich.py
```

Or run the **Enrich** workflow from the Actions tab. It runs the pipeline and commits the regenerated layers.

## How it decides

**Precision over recall.** Anything uncertain is dropped, not queued for review.

1. `enrich/entities.py` collapses blank nodes by a conservative key (case, punctuation, brackets, `&`/`and`, leading "The"). Transcribed forms stay on the publication statement as `bflc:simplePlace` and `bflc:simpleAgent`.
2. `enrich/reconcile.py` proposes Wikidata matches. A link is `skos:exactMatch` only when name, type and dates agree and something independent corroborates it (a statement linking the person to Burroughs, or a Wikidata work whose title is in the collection; for publishers, a matching place of publication). Plausible but uncorroborated matches are `skos:closeMatch`. Ambiguous ones get no link.
3. `enrich/extract.py` reads the formulaic facets from item notes by rule. `extractions/llm.jsonl` holds the facets that need judgement, produced by a language-model pass.
4. `enrich/verify.py` checks every assertion from either source: the quoted span must be verbatim in the note, names and numbers must be grounded in it, and copy numbers must fit their series. `extractions/refuted.json` lists assertions struck by an independent review pass. Rejections go to `extractions/rejected.jsonl` with the reason.
5. `enrich/validate.py` is the final gate: SHACL, offsets, dangling references. It fails the build if anything is wrong.

## Human input, all optional

- `reconciliation/overrides.csv` (`uri,qid,decision`) overrides any match.
- `extractions/aliases.csv` holds collection conventions ("Burroughs" means William S. Burroughs).
- `python -m enrich.audit . 30` draws a fixed random sample for a yes/no accuracy check.

## New acquisitions

Add the item to `data.ttl` as before and run the workflow. The rule-based facets and the entity links are picked up automatically. Facets that need judgement (inscriptions, former owners, laid-in material) need a new language-model pass appended to `extractions/llm.jsonl`; without one those facts simply stay in the note.

## Publishing the enriched graph (optional)

`python -m enrich all` also writes `build/site.ttl` (everything merged) and `build/context.json`. To serve it from the existing site, change the publish workflow's build step to:

```
python -m enrich all
rdf-to-sqlite data.db build/site.ttl --format turtle --context build/context.json
python -m enrich metadata data.db
```

and pass `--metadata build/metadata.json` to `datasette publish`.

One template change is required first. `templates/pages/item-summary-report.html` joins every `bf:note` on an item, and the evidence layer adds notes, so the report would show repeated rows. Join the descriptive note only:

```
... from Item left join Item_note on Item.id = Item_note.subject
    join DescriptiveNote as note on note.id = Item_note.object order by date, id
```
