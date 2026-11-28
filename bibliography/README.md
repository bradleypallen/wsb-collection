# Anything But Routine 5.0 as linked data

A machine-made rendering of Brian E. C. Schottlaender, *Anything But Routine: A Selectively Annotated
Bibliography of William S. Burroughs*, version 5.0 (2023), <https://escholarship.org/uc/item/61h5s0mr>.
The bibliography is licensed CC BY-NC-SA 4.0, and so is this rendering of it (`LICENSE_data` at the
repository root).

Version 5.0 is the bibliography the collection is identified against. Every entry has an identifier
and a description here, whether or not the collection holds a copy.

## Files

| File | What it is |
| --- | --- |
| `abr50.ttl` | All of 5.0 as Turtle: 1,600 works, 2,081 instances, 108,046 triples. The linked data service loads it as the named graph `https://wsburroughs.link/graph/abr50`. |
| `abr50_instances.csv` | One row per 5.0 instance with the fields split from its citation. For review. |
| `abr_instance_crosswalk_40_to_50.csv` | Every 4.0 instance (1,567) with its 5.0 successor, a status, the basis, and how it was decided. |
| `scripts/` | The six scripts that rebuild the files above from the two PDFs. |

Nothing in this directory is written by the `enrich` pipeline or by the service. `abr50.ttl` is read
as it is.

## How `abr50.ttl` is modelled

- A work per numbered entry: `https://wsburroughs.link/data/Work/abr50-a1`.
- An instance per lettered edition, or one instance for an entry with no letters:
  `.../Instance/abr50-a1c`, `.../Instance/abr50-a34`.
- Prospectuses, postcards and similar numbered sub-items are instances linked by `bf:relatedTo`:
  `abr50-a1f1`, `abr50-a40.1`.
- 5.0 uses seven numbers twice (B26 to B29, C102, D4, D5) and skips G44. The second use gets a suffix,
  for example `abr50-b26-2`, and a note of type `numbering`.
- Every instance carries the citation verbatim in `dcterms:bibliographicCitation`.
- Every instance with a 4.0 predecessor has `dcterms:replaces <.../Instance/abr40-…>` and a
  `Schottlaender v4.0` identifier. Works have the same link where all their editions came from one
  4.0 work.
- Section D works carry `bf:language`; 250 of 287 have `bf:translationOf` pointing at a section A work.
- Contributions inside periodical issues are `bf:note` with `bf:noteType "contribution"`.
- Sections are `wsbc:abr50-a` … `wsbc:abr50-i`. The dataset node is `wsb:abr50`.
- Agents, places and roles are blank nodes with labels, as in `data.ttl`. They have not been collapsed
  into the collection's entity URIs.

## How the collection is tied to it

`data.ttl` records each copy against an edition numbered as in version 4.0, which is what the
collector's notes cite. Nothing in `data.ttl` was changed to adopt 5.0. The step from a copy to its
5.0 edition is two statements, one in each file:

```
wsbit:ghost-of-chance-2  bf:itemOf        wsbi:abr40-a66b .     # data.ttl
wsbi:abr50-a64b          dcterms:replaces wsbi:abr40-a66b .     # abr50.ttl
```

The service follows that path (`bf:itemOf/^dcterms:replaces`) for the item index, the item page and
the lists of copies under a 5.0 work or edition. A 4.0 address keeps resolving: one that `data.ttl`
describes shows that description and names its successor, and one it never described answers with
the 5.0 edition that replaces it. `build/publish/build_report.json` records how many held editions
are matched and lists any that are not.

A wrong `bf:itemOf` in `data.ttl` therefore gives a wrong 5.0 number. The link is only as good as the
4.0 number the copy was recorded against.

## Crosswalk summary (4.0 instances)

| Status | Count |
| --- | --- |
| same number | 296 |
| renumbered | 1,259 |
| moved to another section | 2 |
| merged into | 1 |
| not in 5.0 | 7 |
| unresolved | 2 |

Decided by: near-identical text 1,442; further rules 71; reading both citations 54 (column `decided`).
Unresolved: A59d (*Queer*, Picador 1987; probably A57c) and D146 (Italian *Yage Letters* dated 1967;
5.0 has 1963 and 1977).

Most numbers move between versions. *The Retreat Diaries* is A35 in 4.0 and A34 in 5.0; A35 in 5.0 is
*The Third Mind*.

Version 4.0 itself uses four numbers twice (C102, G22, G23, G24). The crosswalk calls the second use
`G22-2` and so on, so `abr40-g22` is the first entry printed under that number.

## What has not been done

- The fields in `abr50.ttl` were split from the citations by rule and have not been reviewed. In a
  40-instance sample the title was wrong in 6 and a split imprint wrong in 1. Sections B and G are
  weakest. 197 instances carry the citation only. Where a field and the citation disagree, the
  citation is right.
- Editors, translators and foreword writers are still inside the citation text.
- Notes under a periodical contribution attach to the issue, not the contribution.
- The "Chronology" section of 5.0 is left out.
- The entity and reconciliation steps of `enrich` have not been run over `abr50.ttl`, so its
  publishers and places are not the collection's `Agent` and `Place` resources and have no links out.
- No SHACL shapes have been run over `abr50.ttl`.
- Items in `data.ttl` still name 4.0 editions. Re-pointing them at `abr50-…` identifiers is a change
  to the hand-maintained file and has not been made.
- 5.0 will be superseded in turn, and numbers will move again. The crosswalk has to be rebuilt then.

## Rebuilding

The scripts expect a sibling `work/` directory and are run from `scripts/`. `pass2.py` and
`finalize.py` read and write `../work/` by fixed relative paths. `finalize.py` contains decisions made
by reading both versions (the dictionaries `READ`, `ORDER`, `GONE`, `OPEN`); they are specific to 4.0
and 5.0.

```
pdftotext -layout abr50.pdf work/layout.txt
pdftotext -layout abr40.pdf work/layout40.txt
cd scripts
python parse50.py ../work/layout.txt   ../work/abr50.json
python parse50.py ../work/layout40.txt ../work/abr40.json
python fields.py ../work/abr50.json ../work/units50.json ../work/units50.csv
python fields.py ../work/abr40.json ../work/units40.json ../work/units40.csv
python crosswalk.py ../work/units40.json ../work/units50.json ../work/crosswalk_40_50.csv ../work/crosswalk.json
python pass2.py
python finalize.py
python build_ttl.py ../work/abr50.json ../work/units50.json ../work/crosswalk_final.json ../abr50.ttl
```

Requires `rdflib` and poppler's `pdftotext`. The PDFs are not in this repository. The scripts have not
been rerun here: the files above are as they were delivered.

Checks worth keeping: the parser finds 1,600 entries in 5.0 (its preface says 1,575) and 1,275 in 4.0
(the 5.0 preface says 1,271).
