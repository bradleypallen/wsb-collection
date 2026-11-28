# Enrichment run report, 27 November 2026

Run against `data.ttl` as cloned from GitHub (320 items, 17,863 triples). `data.ttl` was not changed.

## What was produced

**Entities (step 1).** 1,767 blank nodes collapsed into 228 URIs: 73 persons, 100 publishers, 37 places, 18 roles. No blank agent, place or role is left. All 228 transcribed place statements are kept verbatim as `bflc:simplePlace`.

**Links.** 18 role links to LC relator terms. No Wikidata, VIAF or LCNAF links yet: this workspace could not reach those services, so `enrich/reconcile.py` has not been run against them.

**Evidence (step 3).** 389 assertions on 163 of the 320 items, 4,290 triples.

| Facet | Assertions |
|---|---|
| Signature | 140 |
| Limitation | 61 |
| Condition | 61 |
| Housing | 45 |
| Inscription | 19 |
| Ownership | 18 |
| Dealer description | 17 |
| Laid-in material | 12 |
| Copy type | 9 |
| Annotation | 6 |
| Acquisition | 1 |

293 came from the rule-based pass and 96 from the language-model pass. 81 items are recorded as signed by Burroughs, 48 copies carry a number or letter, and 16 former owners are named. 33 agents appear only in notes and were minted as new entities.

## How it was checked

1. **Automated verifier.** Every assertion's quoted span is verbatim in its note at the recorded offset, names and numbers are grounded in the note, and copy numbers fit their series. One rule-based assertion was dropped ("signed by the author" where the note does not name the author).
2. **Independent review.** A separate reviewer that had not seen the extraction read all 392 surviving assertions against the notes and tried to refute each. It refuted 3, all from the language-model pass, and they were dropped:
   - an inscription whose text was truncated and whose recipient the note only presumes;
   - a stated edition size of 70 where the colophon says 70 plus 5;
   - a notation attributed to Ginsberg that the note does not attribute.
3. **Final gate.** SHACL shapes, offset checks and dangling-reference checks pass. 13 unit tests pass.
4. **Site build.** The merged graph builds into a Datasette database with `rdf-to-sqlite` and the repository's context.

The reviewer also listed 10 facts the extraction missed (in `extractions/review_misses.json`). They were not added, because they have not been through review themselves. Three concern the Book of Breething publisher's archive, which has no assertions at all.

## Not verified

- **Wikidata reconciliation has never run against the live service.** The decision logic is unit-tested with synthetic candidates; the SPARQL queries are untested. Expect to fix something on the first run of the Enrich workflow.
- **Seven relator codes** (`win`, `ivr`, `ive`, `cll`, `dpc`, `adp`, `bkd`) come from the MARC relator list from memory. The other eleven were checked against the ARM activity ontology. `reconciliation/roles.csv` marks which is which.
- **`bflc:simplePlace` and `bflc:simpleAgent`** are used from memory of LC's BIBFRAME extension; the copy of the BIBFRAME ontology available here does not define them.
- **RBMS terms** (`bf:genreForm` on items: presentation copy, association copy, proofs, autographs, inscriptions) use the URIs published in the ARM repository. LC now hosts the RBMS vocabularies; those URIs were not looked up.
- **Accuracy.** The checks above measure grounding and agreement between two machine readers, not truth. The audit sample is what turns that into a precision figure.
- **The Enrich workflow file** has not been executed.

## Decisions made without asking

- Refuted assertions were dropped, not repaired.
- An inscription "For X" does not by itself make X a former owner. Ownership needs a statement: personal copy, bookplate, ownership signature, presentation copy, or a dealer's word.
- "Number 22 of 100" is recorded on the item as a series size, not pushed to the instance as an edition size. The notes show why: one edition of 226 contains a lettered series of 26.
- Name normalisations made by the language-model pass and accepted by the reviewer: Wiessner to Carl Weissner, Hunke to Herbert Huncke, Monfort to Michael Montfort, Legarde to François Lagarde, Vale to V. Vale, Ansen to Alan Ansen, "Robert and Donna Jackson" to Robert H. Jackson. The written form is kept on each node as `wsbv:agentAsWritten`.
- Two signers stay as written, with no entity: "Wilson" (Bastard) and "De Sana" (Submission).
- "John Calder" is two entities, the person and the imprint, because `data.ttl` types them differently.

## Findings worth keeping for the paper

- ARM's `Autograph` class explicitly excludes signatures added after production, and its `Marking` is defined around official marks. An author signing a copy years later, which is the commonest fact in this collection, has no class. It is modelled here as `arma:SignerActivity`.
- `arm:LimitationNote` is a string. Copy number, series size and designation type needed local terms.
- `arm:Enclosure` means a container, so laid-in material has no term in either ontology.
- `armc:Ownership` has no slot for the kind of evidence behind it.
- `vocab.ttl` records each of these gaps on the term that fills it.

## Things in the data you may want to know

- Many instance records are stubs (type and `hasItem` only), so "signed by the author" can rarely be confirmed from the graph, and most signed copies get the general RBMS term "Autographs" where "Authors' autographs" would be more exact.
- Publishing the merged graph needs a one-line change to the item summary report's SQL, or it shows 411 rows for 320 items. `ENRICH.md` has the query.
- Item notes spell one photographer two ways (Legarde, Lagarde) and another as "Monfort" where the bibliography data has "Montfort".
