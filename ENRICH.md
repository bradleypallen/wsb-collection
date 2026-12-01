# Enrichment pipeline

Generates two machine layers on top of `data.ttl`, and gives the bibliography in
`bibliography/abr50.ttl` the same entity URIs. Both files are read and never written.

| File | What it holds |
|---|---|
| `build/data.linked.ttl` | `data.ttl` with one URI per distinct agent, place and role in place of blank nodes. Build artifact. |
| `build/abr50.linked.ttl` | `bibliography/abr50.ttl` with the same URIs for its publishers, places and authors: the collection's where it has one, a new one otherwise. Build artifact. |
| `links.ttl` | Outbound links for those entities (LC relators, Wikidata, VIAF, LCNAF), each with a `wsbv:Match` record of how it was made. |
| `series.ttl` | Limitation series ("100 numbered copies signed by Burroughs") read from the notes of *Anything But Routine* 5.0, each an issue of its edition, and which copies in the collection belong to which. |
| `impressions.ttl` | Impressions (printings), issues, states and variants that the notes of *Anything But Routine* 5.0 tell apart within an edition, each with the point that distinguishes it in the note's words, and which copies in the collection are of which. The class follows the word the note uses. |
| `evidence.ttl` | Copy-level facts read from item notes: signatures, inscriptions, limitation, former owners, housing, condition, laid-in material, dealer descriptions. Each node quotes the passage it came from. |
| `vocab.ttl` | Local terms used where BIBFRAME and ARM have none. `ONTOLOGY.md` says what each was needed for. |
| `shapes.ttl` | SHACL shapes the layers must satisfy. |

Both layers can be deleted and rebuilt at any time.

## Run

```
pip install -r requirements.txt -r requirements-enrich.txt
python -m enrich all            # offline: collapse, extract, verify, emit, bibliography, validate
python -m enrich all --online   # the same, plus Wikidata reconciliation of both sets of entities
python -m enrich.reconcile . abr50   # reconcile only the entities met in the bibliography
pytest tests/test_enrich.py tests/test_bibliography_entities.py
```

Or run the **Enrich** workflow from the Actions tab. It runs the pipeline and commits the regenerated layers.

## How it decides

**Precision over recall.** Anything uncertain is dropped, not queued for review.

1. `enrich/entities.py` collapses blank nodes by a conservative key (case, punctuation, brackets, `&`/`and`, leading "The"). Transcribed forms stay on the publication statement as `bflc:simplePlace` and `bflc:simpleAgent`.
2. `enrich/reconcile.py` proposes Wikidata matches. A link is `skos:exactMatch` only when name, type and dates agree and something independent corroborates it (a statement linking the person to Burroughs, or a Wikidata work whose title is in the collection; for publishers, a matching place of publication). Plausible but uncorroborated matches are `skos:closeMatch`. Ambiguous ones get no link.
3. `enrich/extract.py` reads the formulaic facets from item notes by rule. `extractions/llm.jsonl` holds the facets that need judgement, produced by a language-model pass.
4. `enrich/verify.py` checks every assertion from either source: the quoted span must be verbatim in the note, names and numbers must be grounded in it, and copy numbers must fit their series. `extractions/refuted.json` lists assertions struck by an independent review pass. Rejections go to `extractions/rejected.jsonl` with the reason.
5. `enrich/bibliography.py` does for *Anything But Routine* 5.0 what step 1 does for `data.ttl`, with two differences. A name the collection already has keeps the collection's URI, so a publisher is one resource whether or not a copy is held. And because a publication statement can print something that is not one body's name, a string is left as text unless it is safe to call a name: not on a periodical issue (which prints no imprint), not printed inside the title, not a statement about two bodies ("X; distributed by Y"), not struck out in `reconciliation/abr50_refuted.csv`, and for an author, printed at the head of the entry and readable into names without guessing. Every string left out is in `reconciliation/abr50_skipped.csv` with the reason. The entities met only in the bibliography are in `reconciliation/entities_abr50.csv` and are reconciled into `matches_abr50.csv` by the same rules as step 2.
6. `enrich/series.py` mints a limitation series for each group of numbered or lettered copies that a note on an edition states in a plain form, keeping the passage. It reads nothing from a note that says the numbering did not happen, and nothing from "126 lettered and numbered copies", where one count covers two kinds. A copy is tied to a series only when its own note gives a number or letter of the same kind and a size that exactly one series of its edition has; "one of 160" gives no number and ties nothing. Readings dropped, notes not read and copies not tied are listed in `extractions/series_rejected.jsonl` and `extractions/series_assignments.csv`.
7. `enrich/impressions.py` reads what else the same notes tell apart within an edition: a numbered printing ("2nd printing, 1965"), a run of printings, a list of reprints by year, a reissue, numbered states and issues ("1st state: .50¢ cover price; 2nd state: …") and an unordered pair ("Two states: one with …, one without"). Each becomes a `wsbv:Impression`, `wsbv:Issue`, `wsbv:State` or `wsbv:Variant` under `/data/{Impression,Issue,State,Variant}/`, with `wsbv:point` (what marks it, verbatim), `wsbv:ordinal` only where the note gives a number, and the passage it was read from. The class follows the note's word and is never re-judged; where the bibliography holds "issue" at arm's length (its own quotation marks, "so-called") or says "variant", the class is `wsbv:Variant`. Notes in other forms are read by a language model into `extractions/impressions_llm.jsonl` and pass the same check (`grounded`). A copy is tied (`wsbv:inImpression`, `wsbv:inState`, with an `rdf:Statement` under its evidence saying why) only when its own note names a printing or a state and exactly one of its edition answers, by number, or for a later printing by the copy's year. The terms and their sources are in `vocab.ttl`; `bibliography/README.md` has the counts.
8. `enrich/validate.py` is the final gate: SHACL, offsets, dangling references. It fails the build if anything is wrong.

## Human input, all optional

- `reconciliation/overrides.csv` (`uri,qid,decision`) overrides any match.
- `extractions/series_refuted.json` (`{"series id": "reason"}`) strikes out a limitation series the rules read wrongly.
- `extractions/impressions_refuted.json` (`{"Class/id": "reason"}`) strikes out an impression, issue, state or variant read wrongly; `extractions/impressions_llm.jsonl` holds readings of notes the rules do not read, one JSON object a line with the passage and its offset.
- `reconciliation/roles.csv` (`label,relator,checked_against`) says which Library of Congress relator term each role is. A role the bibliography's credits use must have a row.
- `bibliography/review/contributors_refuted.json` (`{"ID|statement": "reason"}`) strikes out a statement of responsibility read wrongly from a citation or note.
- `reconciliation/abr50_refuted.csv` (`kind,label,reason`) lists strings in the bibliography's publication statements that are not names. A string listed there is never made an entity.
- `extractions/aliases.csv` holds collection conventions ("Burroughs" means William S. Burroughs).
- `python -m enrich.audit . 30` draws a fixed random sample for a yes/no accuracy check.

## New acquisitions

Add the item to `data.ttl` and run the workflow. Record it against its edition in the current bibliography (`bf:itemOf wsbi:abr50-…`, the number in *Anything But Routine* 5.0), not against a 4.0 number. The rule-based facets and the entity links are picked up automatically. Facets that need judgement (inscriptions, former owners, laid-in material) need a new language-model pass appended to `extractions/llm.jsonl`; without one those facts simply stay in the note.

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
