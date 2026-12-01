# Enrichment run report, 27 November 2026

Run against `data.ttl` as cloned from GitHub (320 items, 17,863 triples). `data.ttl` was not changed.

## What was produced

**Entities (step 1).** 1,767 blank nodes collapsed into 228 URIs: 73 persons, 100 publishers, 37 places, 18 roles. No blank agent, place or role is left. All 228 transcribed place statements are kept verbatim as `bflc:simplePlace`.

**Links (step 2).** 155 links in `links.ttl`, each with a `wsbv:Match` record.

- 18 role links to LC relator terms.
- 92 Wikidata links from the first run of `enrich/reconcile.py` against the live service: 39 `skos:exactMatch` and 53 `skos:closeMatch`.
- 45 authority links carried over from the exact matches only: 17 LCNAF, 15 VIAF, 13 ISNI.

243 entities were looked up (103 persons, 103 publishers, 37 places). 151 have no link.

| | Exact | Close | No link |
|---|---|---|---|
| Persons | 9 | 38 | 56 |
| Publishers | 8 | 12 | 83 |
| Places | 22 | 3 | 12 |

Why entities got no link, as the reconciler recorded it in `reconciliation/matches.csv`:

| Reason | Persons | Publishers | Places |
|---|---|---|---|
| No plausible candidate in Wikidata | 37 | 70 | 1 |
| Several plausible candidates | 13 | 7 | |
| One candidate, nothing to corroborate it | 4 | 6 | |
| Qualifier did not select one candidate | | | 9 |
| No dominant candidate (Cambridge, Holland) | | | 2 |
| Close match removed by override | 2 | | |

The two overrides are in `reconciliation/overrides.csv`. `matches.csv` still shows both as close, because it records what the reconciler decided; the override applies when `links.ttl` is written.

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
3. **Final gate.** SHACL shapes, offset checks and dangling-reference checks pass, with the Wikidata links included. 15 unit tests pass.
4. **Site build.** The merged graph built into a Datasette database with `rdf-to-sqlite` and the repository's context. That build predates the Wikidata links and has not been repeated with them.
5. **Reconciliation.** All 94 Wikidata links from the run were read through once against the Wikidata label and description. Three were wrong, all in the close tier, all a lone namesake accepted without corroboration:
   - "Burroughs", a bare surname on two agent nodes in `data.ttl`, matched the painter Bryson Burroughs. Person lookups now apply `extractions/aliases.csv`, and it resolves to William S. Burroughs as an exact match.
   - Bob Gale, who drew for The Book of Breething, matched the screenwriter and film director. Removed by override.
   - Brad Morrow, addressee of a James Grauerholz inscription, matched an actor (1942-1997). Removed by override.

   No lookup failed. Every query is logged in `build/reconcile.log`, and the candidates each decision was made from are in `build/reconcile_candidates.json`.

The reviewer also listed 10 facts the extraction missed (in `extractions/review_misses.json`). They were not added, because they have not been through review themselves. Three concern the Book of Breething publisher's archive, which has no assertions at all.

## Not verified

- **The Wikidata links have had one read-through, not a check.** No link was compared with an outside source. The close tier is the weak one: 3 of the 56 links it first produced were wrong on sight, and others may be wrong less visibly. Four close matches have no Wikidata description to read against (Mary Beach, Philip Kaplan, Raymond Foye, Michael Barry Goodman).
- **The reconciliation run is one run on one day.** Wikidata changes, and the eight titles per entity that feed the title-overlap signal are not chosen in a stable order, so a later run can decide a few entities differently.
- **Seven relator codes** (`win`, `ivr`, `ive`, `cll`, `dpc`, `adp`, `bkd`) come from the MARC relator list from memory. The other eleven were checked against the ARM activity ontology. `reconciliation/roles.csv` marks which is which. (Since: every code was looked up at id.loc.gov on 29 November 2026, and the ARM activity ontology is no longer used.)
- **`bflc:simplePlace` and `bflc:simpleAgent`** are used from memory of LC's BIBFRAME extension; the copy of the BIBFRAME ontology available here does not define them. (Since: the BFLC ontology published at id.loc.gov was read on 1 December 2026; it declares both, as datatype properties, and `python -m publish.conformance` checks their use.)
- **RBMS terms** (`bf:genreForm` on items: presentation copy, association copy, proofs, autographs, inscriptions) use the URIs published in the ARM repository. LC now hosts the RBMS vocabularies; those URIs were not looked up. (Since: the ARM addresses stopped resolving, and on 29 November 2026 each term was replaced by its entry in the Library of Congress's RBMS Controlled Vocabulary, looked up by label.)
- **Accuracy.** The checks above measure grounding and agreement between two machine readers, not truth. The audit sample is what turns that into a precision figure.
- **The Enrich workflow file** has not been executed. The pipeline it runs has now been run by hand with `--online`.

## Decisions made without asking

- Refuted assertions were dropped, not repaired.
- An inscription "For X" does not by itself make X a former owner. Ownership needs a statement: personal copy, bookplate, ownership signature, presentation copy, or a dealer's word.
- "Number 22 of 100" is recorded on the item as a series size, not pushed to the instance as an edition size. The notes show why: one edition of 226 contains a lettered series of 26.
- Name normalisations made by the language-model pass and accepted by the reviewer: Wiessner to Carl Weissner, Hunke to Herbert Huncke, Monfort to Michael Montfort, Legarde to François Lagarde, Vale to V. Vale, Ansen to Alan Ansen, "Robert and Donna Jackson" to Robert H. Jackson. The written form is kept on each node as `wsbv:agentAsWritten`.
- Two signers stay as written, with no entity: "Wilson" (Bastard) and "De Sana" (Submission).
- "John Calder" is two entities, the person and the imprint, because `data.ttl` types them differently.
- The reconciliation queries were rewritten to run at all (the place query as written returned 1.6 GB and was cut off). The decision rules were not changed.
- Collection aliases apply to the names looked up in Wikidata, as they already did in the verifier.
- An entity whose lookup cannot be completed gets no link, not a decision on a partial candidate list.
- The two wrong close matches were removed through `overrides.csv`, with the owner's agreement, not by tightening the rule that produced them. That rule is still in place and will make the same kind of mistake for the next lone namesake.

## Findings worth keeping for the paper

- ARM's `Autograph` class explicitly excludes signatures added after production, and its `Marking` is defined around official marks. An author signing a copy years later, which is the commonest fact in this collection, has no class. It is modelled here as `arma:SignerActivity`.
- `arm:LimitationNote` is a string. Copy number, series size and designation type needed local terms.
- `arm:Enclosure` means a container, so laid-in material has no term in either ontology.
- `armc:Ownership` has no slot for the kind of evidence behind it.
- `vocab.ttl` records each of these gaps on the term that fills it.

These findings are about ARM 0.1, which the first run used. On 29 November 2026 the data was moved to ARM 1.0 (`ARM_MIGRATION.md`), which changes two of them: 1.0's autograph is a person's name in their own hand whenever it was written, so a signature is now an `arm:Autograph` on the copy; and 1.0 has no ownership class, a former owner being a contributor to an event in the copy's custodial history, still with no place for the kind of evidence. The other two stand: a limitation note is still a string, and an enclosure is still a container.

## Things in the data you may want to know

- Many instance records are stubs (type and `hasItem` only), so "signed by the author" can rarely be confirmed from the graph, and most signed copies get the general RBMS term "Autographs" where "Authors' autographs" would be more exact.
- Publishing the merged graph needs a one-line change to the item summary report's SQL, or it shows 411 rows for 320 items. `ENRICH.md` has the query.
- Item notes spell one photographer two ways (Legarde, Lagarde) and another as "Monfort" where the bibliography data has "Montfort".
- Wikidata has no statement linking Allen Ginsberg or Brion Gysin to Burroughs. The "linked to Burroughs" signal fires for only five persons (Ballard, Kerouac, Acker, Mailer, Vale); Ginsberg and Gysin are exact on a shared title, and the remaining two exact matches are Burroughs himself. This is why most well-known persons are close, not exact.
- Grove Press, Ace Books and Ballantine Books are close, not exact, because the collection says "New York" and Wikidata says "New York City". Olympia Press and Penguin Books miss for a similar reason: Wikidata gives only a country or a different city.
- Nine places with a qualifier got no link, for four different reasons:
  - Birmingham, Brighton and Ingatestone (both forms): the qualifier ("England", "Essex") is further up Wikidata's administrative chain than the two levels the query reads.
  - Berguette and Cherry Valley: two candidates fit the qualifier.
  - Sussex: only towns named Sussex are considered once any exist, so the English county is never a candidate.
  - Forest Knolls and Northridge: no settlement of that name in the stated region is among the candidates. One publication statement in `data.ttl` reads "Northridge, [UK]", while an item note for Lord John Press reads "Northridge, CA"; the press itself was matched exactly on "Northridge" alone.
- Two agent nodes in `data.ttl` are labelled "Burroughs" alone, so the linked graph has a second entity for him beside "William S. Burroughs". Both now link to the same Wikidata item.
