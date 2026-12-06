# Anything But Routine 5.0 as linked data

A machine-made rendering of Brian E. C. Schottlaender, *Anything But Routine: A Selectively Annotated
Bibliography of William S. Burroughs*, version 5.0 (2023), <https://escholarship.org/uc/item/61h5s0mr>.
The bibliography is licensed CC BY-NC-SA 4.0, and so is this rendering of it (`LICENSE_data` at the
repository root). Both PDFs close with the author's copyright notice (© 2016 in version 4.0, © 2023 in 5.0), so `abr50.ttl` and the dataset description in `data.ttl` name him as `dcterms:creator` and `dcterms:rightsHolder`, and carry each notice as printed (`dcterms:rights`), after the name of the version it closes; in `data.ttl` he stands beside the collection's owner, whose catalogue it is.

Version 5.0 is the bibliography the collection is identified against. Every entry has an identifier
and a description here, whether or not the collection holds a copy.

## Files

| File | What it is |
| --- | --- |
| `abr50.ttl` | All of 5.0 as Turtle: 1,600 works, 2,082 instances (the 2,081 editions it lists, and version 5.0 itself), 115,485 triples. The `enrich` pipeline reads it and writes a copy with entity URIs, which the linked data service loads as the named graph `https://wsburroughs.link/graph/abr50`. |
| `abr50_instances.csv` | One row per 5.0 instance with the fields the rules split from its citation, as they were before review. |
| `abr50_entries.csv` | One row per numbered entry with its heading as printed. |
| `review/` | The model review of titles and publication statements: what the model said, what a reviewer refuted, what was accepted and what was dropped; and the authors removed by rule. See below. |
| `abr_instance_crosswalk_40_to_50.csv` | Every 4.0 instance (1,567) with its 5.0 successor, a status, the basis, and how it was decided. |
| `scripts/` | The six scripts that rebuild the files above from the two PDFs, `review.py`, which checks and applies the review, and `repoint.py`, which re-pointed the collection's items (run once). |
| `repoint_report.json` | What `repoint.py` changed in `data.ttl`, and what it left alone. |
| `copies_linked.csv` | The copies that named no edition and are copies of one: the copy, the edition, who decided and why. `scripts/link_copies.py` writes each link into `data.ttl`, and `copies_linked_report.json` records what it did. |

Nothing in this directory is written by the `enrich` pipeline or by the service. The pipeline reads
`abr50.ttl` and writes what it derives under `build/` and `reconciliation/`.

## How `abr50.ttl` is modelled

- A work per numbered entry: `https://wsburroughs.link/data/Work/abr50-a1`.
- An instance per lettered edition, or one instance for an entry with no letters:
  `.../Instance/abr50-a1c`, `.../Instance/abr50-a34`.
- Prospectuses, postcards and similar numbered sub-items are instances linked by `bf:relatedTo`:
  `abr50-a1f1`, `abr50-a40.1`.
- 5.0 uses seven numbers twice (B26 to B29, C102, D4, D5) and skips G44. The second use gets a suffix,
  for example `abr50-b26-2`, and a note of type `numbering`.
- Every edition the bibliography lists carries the citation verbatim in `dcterms:bibliographicCitation`, and every work
  carries its entry heading the same way. A lettered edition often does not repeat the title, so
  the heading is where it is printed.
- Every instance with a 4.0 predecessor has `dcterms:replaces <.../Instance/abr40-…>` and a
  `Schottlaender v4.0` identifier. Works have the same link where all their editions came from one
  4.0 work.
- Section D works carry `bf:language`; 250 of 287 have `bf:translationOf` pointing at a section A work.
- Contributions inside periodical issues are `bf:note` with `bf:noteType "contribution"`.
- Sections are `wsbc:abr50-a` … `wsbc:abr50-i`. The dataset node is `wsb:abr50`.
- `wsb:abr50` is this rendering, not the bibliography. The bibliography enters itself at I12, with
  versions 1.0 to 4.0 as editions I12a to I12d; each citation ends "Posted at:" and an address, which
  `review.py apply` writes as the edition's `bf:electronicLocator`, as printed (`posted_at`). No other
  citation in the bibliography prints one.
- Version 5.0 is not an entry of itself. Its record, `wsbi:anything-but-routine-5.0`, is written whole
  by `review.py apply` (`RECORD_50`), after the dataset node: an edition of the work I12 with the title,
  address and date printed on the sheet that opens the PDF and the notice that closes it. It is the one
  edition in the file with no entry number, no section and no citation. The dataset node names it as
  `dcterms:source` and `prov:wasDerivedFrom`.
- Agents, places and roles are blank nodes with labels, as in `data.ttl`. In the copy the service
  loads they are the collection's `Agent`, `Place` and `Role` resources (see "Publishers, places and
  authors" below).

## How the collection is tied to it

`data.ttl` names, for each copy, the edition of 5.0 it is a copy of. It used to name an edition
numbered as in version 4.0, which is what the collector's notes cite; on 28 November 2026 the 277
items that named one were re-pointed, each to the one 5.0 edition that replaced it
(`scripts/repoint.py`, with what it did in `repoint_report.json`). The records `data.ttl` holds
under 4.0 numbers were kept. Each now says which 5.0 record replaced it, and no longer claims
the copies:

```
wsbit:ghost-of-chance-2  bf:itemOf             wsbi:abr50-a64b .     # data.ttl
wsbi:abr40-a66b          dcterms:isReplacedBy  wsbi:abr50-a64b .     # data.ttl
wsbi:abr50-a64b          dcterms:replaces      wsbi:abr40-a66b .     # abr50.ttl
```

The re-pointing moved only links that were already there. Forty-three copies named no edition at
all: they were catalogued with no number of the bibliography, some because the book was published
after version 4.0. A question that goes from editions to copies cannot see such a copy, and the
list of first editions not held showed two that are held (A82, A83). On 29 November 2026 the 43
were compared with version 5.0. Twelve are copies of an edition it lists and now say so
(`copies_linked.csv`, applied by `scripts/link_copies.py`): ten where the title, place, publisher
and year of the copy's note agree with the citation, and two the owner decided, where the imprint
or the printing differs (H3, G74a). The script refuses a link whose edition's citation and heading
do not print the copy's year unless the owner decided it. Ten of the editions so named have no
4.0 record in `data.ttl`, so those copies are described from the 5.0 entry alone. The other 31
copies name no edition because the bibliography does not list what they are: a foreword in
another writer's book, a letter, a drawing, an edition it does not record.

The last two lines are one statement made in two files. `build/publish/build_report.json` lists any
link `data.ttl` makes that the bibliography does not, and a test fails on one.

The 4.0 record is still what describes a copy's edition where it says anything: it names the
editor and illustrator, and it is what the collector checked the copy against. 115 of the 220
editions held have such a record (158 items). For the other 105 (119 items), whose 4.0 record was
only an identifier, the item index and the item page now take the section, publisher, place and
author from the 5.0 entry.

A 4.0 address that has a successor keeps resolving: one that `data.ttl` describes shows that
description and names its successor, and one it never described answers with the 5.0 edition that
replaces it. Seven 4.0 editions and one work that `data.ttl` describes name no successor and were
left as they were; no item names one of them. Six of the seven have none in 5.0. The seventh, A59d,
has one that only this file states (A57c, below). The six numbers that 5.0 dropped and `data.ttl`
never described (C403, C457, C474, C565, C590, E51b) have no record and do not resolve.

The collector's notes still cite 4.0 numbers ("Schottlaender A66b"). Nothing rewrites a note.

## Review of titles and publication statements

The rules in `scripts/fields.py` got the title wrong for about one edition in seven ("Ed", "Coley",
"Illustrated by Christof Kohlhöfer") and left 197 editions with a citation and nothing else. A
language model read the citations; code then kept only what the printed text bears out. This is the
same verify-or-drop rule `enrich` applies to item notes.

1. **Reading.** 1,571 records went to a model in thirteen batches: every edition that is not a
   periodical issue (1,336), the heading of every entry with lettered editions (195), and the 40
   periodical issues the rules could not split. For each it gave the title, and where asked the
   publication statement or the periodical and date. Its answers are `review/llm.jsonl`.
2. **Verification** (`review.py verify`). A value is kept only if it is found in the edition's
   citation or its entry heading, and what is kept is the printed span, with its offset, not the
   model's typing of it. A publication statement must read in printed order: place, publisher,
   then date. Which title names an edition is decided by rule, not by the model: the bibliography
   prints a title once and then "———.", which repeats the title printed just before it, so the
   editions of an entry are read in order (A1f "Junky." is followed by A1g "———.").
3. **Review.** Three reviewers that had not made the proposals read all 387 that would change
   something and tried to refute each from the printed text. They refuted 16; a refuted value is
   not applied and the rule-made one stays. The verdicts are `review/reviewed.jsonl`, the
   refutations `review/refuted.json`. Four refutations were of quotation marks left unpaired
   (“One”/“Two.” given as One”/“Two); the verifier now widens such a span to the marks printed
   round it, which settles those four.
4. **Applying** (`review.py apply`). The accepted values are written into `abr50.ttl` by
   identifier, as text edits to the lines `build_ttl.py` writes, so the diff shows what changed.

What came of it, as recorded in `review/report.json`:

| | |
| --- | --- |
| Edition titles verified | 1,290 of 1,336: 1,004 as the rules had them, 286 changed |
| Where the title was found | 995 in the edition's citation, 432 in the entry heading, 57 in an earlier edition's citation |
| Work titles read from headings | 194 |
| Editions left with the rule-made title | 46: 12 refuted, the rest with no title of their own printed (texts "In" a collection) |
| Publication statements added | 37 of the 197 citation-only editions |
| Periodical issues given a title and date | 34 |
| Still citation only | 126: cards, captions, cross-references and theses with no place or publisher printed |
| Rule-made imprints replaced | 7, where the rules had taken part of the title for the imprint ("Cash Cow: The Best of…") |

In a fixed sample of 40 editions read by eye after the review, 37 titles were right. One was a
label and not a title ("In Ah Pook Est La et Autres Contes, 1979"). One was wrong ("Material", the
performer, left in place because its correction had been refuted for its quotation marks) and one
had its quotation marks unpaired; the widening rule in step 3 has since put both right.

Seven records in `llm.jsonl` were read a second time: the editions whose rule-made imprint turned
out to be part of the title, which had not been asked for an imprint the first time.

### Publication statements the rules did split

The first pass read only the 197 statements the rules could not split. The 1,176 they did split
were then read as well, by ten readers who were given each citation and nothing the rules had made
of it (`review/llm_imprints.jsonl`). A reading is kept only if each place is printed in the
citation, then a colon, then its publisher, with the date after them. One that agrees with the
rules confirms them; one that differs is a proposal to replace them.

| | |
| --- | --- |
| Confirmed as the rules had them | 1,124 |
| Confirmed: the citation prints "[N.p., 1968?]", neither place nor publisher | 10 |
| Confirmed in the entry heading, for an item that prints no statement of its own | 13 |
| Replaced | 23 |
| Removed: what the rules took for an imprint is the entry's title | 2 |
| Settled in the first pass | 4 |

Of the 23 replaced, 14 had a distributor or manufacturer run into the publisher ("Grove Press;
distributed by Random House"), 5 had several publishers run together and are now a statement
each ("Howe Records; Mondo"), and 4 were wrong: B26 had title words in the place, I53 had
"Columbia, S. Carolina" cut to "Carolina", G22a kept a stray bracket and G106 a copyright sign.
A reviewer that had not made the proposals tried to refute all 25 changes and refuted none.
In a fixed sample of 40 confirmed statements read by eye afterwards, all 40 were right.

Two rules need no model. A copyright year printed with the date ("1966, ©1959") is not when the
edition was published, so the date is the first. The same holds for the year recorded as the
edition's date of origin: where the date printed has no full year of its own ("[197?], ©1959",
at D148), the edition has none, and `review.py apply` took out the 1959 the rules had given it
(`review/origin_dates_removed.jsonl`). An edition that prints only a copyright year keeps it. And an issue of a periodical prints no imprint:
eight issues whose title has a colon in it ("Rat: Subterranean News") had been given its two
halves as place and publisher, and `review.py apply` takes those out.

A statement can be read correctly and still print something odd. D84b prints "Amsterdam:
Amsterdam", D124 has "Birinci Baskı" (Turkish for "first printing") where the publisher should
be, and D4b has "Sugarco, Carnago". Those are as printed, and are kept out of the entities.

### Authors in sections E to I

Sections E to I are arranged by author, and an entry by the same author as the one before it is
headed "———." The rules carried a name forward only when it was written surname first, so a run of
dashes under "Various Artists." or "Takis." was given the last such name before it: E83 to E128,
all headed by dashes under "Various Artists.", were Tony Trischka's. `review.py apply` now reads the
entries in printed order and takes out an author that the heading an entry repeats does not print.
It removed 69: Tony Trischka from 44 entries, Steve Buscemi and Elliott Sharp from 9, Bernhard Lang
and Matthew Levi Stevens from 5 each, and six others. They are listed in
`review/authors_removed.jsonl`, which is added to and never rebuilt, since a later run cannot see
what is no longer in the file. No author was put in their place: "Various Artists" is not one, and
a name the rules did not recognise is a new reading.

## Publishers, places and authors

`python -m enrich all` gives the bibliography's publishers, places and authors the same kind of
identifier the collection's have, and writes the result to `build/abr50.linked.ttl`
(`enrich/bibliography.py`). A name the collection already has keeps the collection's identifier,
so Grove Press is one resource with the copies held and the 37 editions the bibliography gives
it. Names are matched without regard to case, punctuation, diacritics or how a state is
abbreviated ("Lawrence, Kans." is "Lawrence, Kansas"); nothing looser, so "Penguin" and "Penguin
Books" stay apart.

| | Named in the bibliography | Already in the collection | New |
| --- | --- | --- | --- |
| People | 143 | 18 | 125 |
| Publishers | 657 | 98 | 559 |
| Places | 256 | 35 | 221 |

5,193 blank nodes were replaced by these 1,056 names, which are 1,055 resources, and the one
role, "author". One name is a misprint: entry E150 is headed "Burroughs, William S. and Alan
Ginsberg". The citation is kept as printed, and `extractions/aliases.csv` says who is meant, so
the name is an alternative label of Allen Ginsberg's record and not a second person. Only a full
name is taken from that list for the bibliography; "Ginsberg" alone is a convention of the
collector's notes. From release 0.5 to 0.7.1 there was a record for the misprint, and its address
redirects.

A publication statement can print something that is not one body's name, so a string is made an
entity only where it is safe to call it a name. It is left as text, on the blank node it had, when

- it is on a periodical issue, which prints no imprint;
- "place: publisher" is printed in the title of the work or edition;
- it names more than one body ("John Calder in association with Olympia Press", "Printed at the
  Grenfell Press for Hanuman Books");
- a reviewer struck it out (`reconciliation/abr50_refuted.csv`: "Birinci Baskı", which is Turkish
  for "first printing", and "Amsterdam" printed where the publisher should be);
- it is an author statement that cannot be read into names without guessing.

Ten statements are left this way (nine distinct strings): 4 name more than one body, 4 were struck
out and 2 are not names ("????"). `reconciliation/abr50_skipped.csv` lists each with its reason and
where it occurs. Before the publication statements were reviewed there were 53; the review put the
other 43 right in `abr50.ttl` itself, so the first two reasons now catch nothing and are kept as a
guard. The refuted list comes from one reading of all the distinct strings.

An author statement is read from the heading that prints it: "Schottlaender, Brian E" as the rules
cut it becomes "Brian E. C. Schottlaender", and "Burroughs, William S. Jr." is not his father.

The new entities were reconciled against Wikidata by the rules the collection's are
(`python -m enrich.reconcile . abr50`, decisions in `reconciliation/matches_abr50.csv`).

| New entities | Exact | Close, unconfirmed | No link |
| --- | --- | --- | --- |
| People (125) | 3 | 53 | 69 |
| Publishers (559) | 66 | 75 | 418 |
| Places (221) | 105 | 37 | 79 |

All 348 proposed links were read. Eight were wrong and are set to no link in
`reconciliation/overrides.csv`: Michael Bliss (a Canadian historian of the same name), Paralela 45 (a
tour operator), Strawberry Hill (a house museum), Les Temps Modernes (the journal, not the record
label), Random House Mondadori (Random House), and the places Krakow (one in Wisconsin), Bossum (a
misprint for Bussum, matched to Bossonnens) and Lara (a state of Venezuela). The reading also showed
two faults in the rule for places, since corrected in `enrich/reconcile.py`: a bare country name was
matched to a township of that name ("Germany" to Germany Township, Pennsylvania), and a lone candidate
counted as exact however obscure. A close match is a plausible, unique candidate that nothing
independent confirms, and may be wrong.

## Contributors

The bibliography credits people in its citations ("Edited by James Grauerholz and Barry Miles.")
and in its notes ("Translated by Maria Emília Ferros Moura."). Until 29 November 2026 only the
author at the head of an entry was a record. `scripts/contributors.py` reads these statements of
responsibility and `review.py apply` writes each onto the edition that prints it:

```turtle
wsbi:abr50-a2p  bf:contribution
    [ a bf:Contribution ; bf:agent [ a bf:Agent, bf:Person ; rdfs:label "James Grauerholz" ] ;
      bf:role [ a bf:Role ; rdfs:label "editor" ] ] ,
    [ a bf:Contribution ; bf:agent [ a bf:Agent, bf:Person ; rdfs:label "Barry Miles" ] ;
      bf:role [ a bf:Role ; rdfs:label "editor" ] ] .
```

A statement is read only in a plain form: a phrase from a fixed table, "by", and names that end
where the statement ends. **The role is not read by anyone.** It follows from the phrase by that
table, and every role is a term of the Library of Congress relator list, each code looked up there
(`reconciliation/roles.csv`): an afterword's writer is a "writer of supplementary textual
content", because the list has no narrower term. "Written by" and "A film by" are read only in
the section of films. "Burroughs" alone is the bibliography's way of writing William S. Burroughs
and is the one name of a single word that is read.

| | |
| --- | --- |
| Statements read | 470, on 422 editions: 180 in citations, 290 in notes |
| Credits | 558, to 290 names |
| By role | translator 311, editor 52, writer of introduction 43, illustrator 33, producer 24, narrator 18, writer of preface 12, screenwriter 11, director 10, writer of foreword 7, photographer 6, composer 6, and seven others |
| Refuted by a reviewer | 3 of 473 |
| Not read: the names run on, are of one word, or are not names | 25 |
| Not read: a sentence with "by" in it and no phrase from the table | 172, many of them not credits at all |

Two reviewers that had not made the readings tried to refute all 473. They refuted three: a
translator whose name the bibliography itself prints with a query (D93), a band read as a person
(F4), and a translation of an accompanying piece by another writer (C60). A refuted statement is
dropped whole, so F4 loses Ravi Shankar with The Fugs. What was read is
`review/contributors.jsonl`, what was not and why `review/contributors_rejected.jsonl`, and the
refutations `review/contributors_refuted.json`.

In the copy the service loads, each person is a record (`enrich/bibliography.py`): 26 were already
in the collection, 245 are new, and 11 roles the collection never used are new too. Initials
printed with and without a space are one person ("J.G. Ballard" and "J. G. Ballard").

### The people at the head of an entry

In the sections arranged by author (E to I) the rules recognised one name written surname first.
A heading that names several people ("Maynard, Joe, and Barry Miles, comps."), or gives a role,
was left with nobody, and so was every entry it repeats with a dash. Telling a person's name from
a title, a band or a periodical takes a reader, so the 148 such headings were read by a language
model (`review/llm_authors.jsonl`): for each, the opening that names people and what they are, or
"none". `contributors.check_author` keeps a reading only where the statement is the exact opening
of the heading and what follows is what its role prints: a full stop for an author, "ed." or
"eds." for an editor, "comp." or "comps." for a compiler.

| | |
| --- | --- |
| Headings read | 148 |
| Open with people's names | 47: 46 kept, 1 dropped by the check (H6, which prints a comma where the full stop should be) |
| Open with a title, a band, a group, a periodical or a firm | 101 |
| Refuted by a reviewer | 0 of 47 |
| Works given the people at their head | 50, the 46 and four entries that repeat one with a dash |
| By role | author 24, editor 18, compiler 3, editor and compiler 1 |

The statement is written on the work as printed ("Maynard, Joe, and Barry Miles") and
`enrich/bibliography.py` reads it into the people it names, as it does every author statement:
54 more people are records. 171 of the 458 entries in these sections still have nobody at their
head, because their headings open with a title, a band or the like.

Not done here:

- **The new people are not linked to Wikidata.** That needs an online run of the reconciliation.
- **Some people are probably recorded twice under two printed forms:** J. M. and José Manuel
  Álvarez Flórez; George and Giōrgos Goutas; Takaaki and Takaki Iida; Dragana and Dragana R.
  Mašović; D. B., Dmitri B. and Dmitriia Volchek; H. and Hal Willner; Hiroo and Hirō Yamagata.
  Nothing here decides that; a line in `extractions/aliases.csv` would.
- **A shared surname is not completed** ("Translated by Katharina and Peter Behrens", ten
  statements), and a statement that qualifies who did what is left alone ("translated by X and
  “adapted” by Y").
- **Credits with no relator term assigned:** cover notes, calligraphy, transcription, "Covers by".
- **Entries headed by a band, a group or a firm** have nobody at their head (see below).

## Limitation series

The bibliography describes groups of copies below its entries and gives them no identifier: "Includes
125 numbered copies signed by Burroughs", "Limited to 174 numbered copies and 26 lettered and signed
copies". A copy's "Z of 26" therefore had nothing to point at. `python -m enrich all` now mints each
such group as a limitation series of its edition and writes them to `series.ttl`
(`enrich/series.py`), under `https://wsburroughs.link/data/Series/`:

```
<…/data/Series/abr50-i14a.lettered-26>  a wsbv:LimitationSeries, wsbv:Issue ;
    wsbv:subdivisionOf wsbi:abr50-i14a ;  wsbv:seriesSize 26 ;  wsbv:designationScheme "letters" ;
    wsbv:sourceQuote "26 lettered and signed copies" .
wsbit:collecting-william-s-burrough-1  wsbv:inSeries  <…/data/Series/abr50-i14a.lettered-26> .
```

This follows the proposal "Issue, state and limitation series", with three choices its owner made
on 28 November 2026. Only limitation series were minted at first. A copy is tied to its series by a derived
statement with a record of why; `bf:itemOf` in `data.ttl` still names the edition. And the
proposal's covering term, "bibliographic unit", is not used. It is not a bibliographer's term and
could not be cited, so the vocabulary keeps to the levels themselves: a limitation series is a kind
of issue, and impressions, states and variants are named as that (next section). The series were
published as "units" for a few hours in release 0.5; those addresses (`/data/Unit/…`) redirect.

| | |
| --- | --- |
| Series minted | 128, on 101 editions |
| How the copies are marked | 107 in arabic numerals, 20 lettered, 1 in roman numerals |
| Said to be signed | 55 |
| Readings dropped | 6: 2 struck out by a reviewer, 4 where one edition states two series of the same kind and size (H16a) |
| Notes that mention numbered or lettered copies and yield nothing | 25: 4 say the numbering did not happen; 21 are in a form the rules do not read, or are not about copies ("hand-lettered labels") |
| Copies in the collection tied to a series | 37 of the 55 whose note gives a series size |
| Copies not tied | 18: 7 give no number or letter, 6 whose edition's notes yield no series, 3 not recorded against an edition, 2 where no series has that size and kind |

A series is read only where a note states a count and says the copies are numbered or lettered, in
one of three plain forms, and the passage is kept with it. A note that says the numbering did not
happen yields nothing. All the readings were read once against their notes; two were struck out
(`extractions/series_refuted.json`): A33, where another note doubts any copy was numbered, and
A58a, whose 133 copies the note goes on to divide into 1–115 and i–xviii.

A copy is tied to a series only when its own note gives a number or letter of the same kind and
a size that exactly one series of its edition has. "One of 160" names a size and no number, and
ties nothing.

Not done here:

- A series inside a series (*The Retreat Diaries*: 26 lettered copies within 100 in a colour
  jacket). Every series is a subdivision of its edition.
- The notes the rules do not read, listed in `extractions/series_rejected.jsonl`: a count over
  several lines (A24a), ranges with no count ("numbered 1–40 and lettered A–O"), bracketed
  corrections (A34).
- Groups that only the collector's note establishes.

## Impressions, issues, states and variants

The same notes tell copies of an edition apart in other ways: "2nd printing, 1965", "Reprinted in
1970 and 1973 (the latter with a different cover)", "1st state: .50¢ cover price; 2nd state: (Ace
Star, 41841) and .60¢ cover price", "Two variants: one with red type on cover, one with brown".
`enrich/impressions.py` gives each an address under `/data/{Impression,Issue,State,Variant}/` and
writes them to `impressions.ttl`:

```turtle
<…/data/State/abr50-a1c.1>  a wsbv:State ;
    rdfs:label "Junkie (A1c): 1st state" ;
    wsbv:subdivisionOf wsbi:abr50-a1c ;  wsbv:ordinal 1 ;  wsbv:point ".50¢ cover price" ;
    wsbv:establishedBy wsbi:anything-but-routine-5.0 ;  wsbv:sourceQuote "1st state: .50¢ cover price" .
<…/data/Impression/abr50-a1c.1973>  a wsbv:Impression ;
    wsbv:subdivisionOf wsbi:abr50-a1c ;  bf:originDate "1973" ;  wsbv:point "with a different cover" .
wsbit:junkie-4  wsbv:inState       <…/data/State/abr50-a1c.1> .
wsbit:junkie-6  wsbv:inImpression  <…/data/Impression/abr50-a1c.1973> .
```

The terms are the bibliographer's and `vocab.ttl` cites a source for each: impression (a printing),
issue, state, variant and point, from Carter and Barker's *ABC for Book Collectors* (8th ed., 2004),
whose definitions of issue and state are Tanselle's (1975), and from the glossary of *Descriptive
Cataloging of Rare Materials (RDA Edition)*. BIBFRAME and ARM have no term below the edition. Four
choices were the owner's, made on 28 November 2026:

- **Impression, not printing**, as the name of the class and in addresses, labelled "Impression
  (printing)".
- **All four get addresses.** A state is strictly of the sheet or casing that differs, not of the
  whole book; the point says which part.
- **The class follows the word the note uses** and is never re-judged here. "Reprinted" is an
  impression of the entry it stands under, "Reissued" an issue. Where the bibliography holds the
  word at arm's length (`“issues”` in its own quotation marks at A2a, A6a and A54a, "so-called" at
  A5a) or says "variant", the class is `wsbv:Variant`, the word Carter and Barker recommend where
  the standing of a difference is in doubt.
- **Later printings of an entry now; text reprinted from elsewhere later.** A note such as
  "Reprinted from Mayfair" links one entry to another and is not a printing of the entry it is on.

Order is recorded (`wsbv:ordinal`) only where the note gives a number. For a printing the number
counts printings; for a state or an issue it is the source's claim about which came first. The
order in which a note lists two things is not recorded as an order: the two states of A9 have none.
The point (`wsbv:point`) is the note's own words and is not classified.

| | |
| --- | --- |
| Read | 198, on 100 editions: 166 impressions, 9 issues, 6 states, 17 variants |
| Read by rule / by a language model | 186 / 12, both through the same check |
| With a point | 66 |
| With a number | 45; the other impressions are known by year |
| Called a variant because the bibliography hedges "issue" | 7 |
| Readings dropped | 3: one struck out by a reviewer (C123), one year printed three times (A2d, 1965), one printing read twice (A10d, 1978) |
| Notes that name one and are not read | 25, in `extractions/impressions_rejected.jsonl` |
| Notes about text reprinted from elsewhere | 34, in the same file, for the later step |
| Copies in the collection tied | 5: three to a state, two to a printing |
| Copies whose note names one and are not tied | 9 |

A reading stands only on a passage that is in the note at its offset, uses the word for what it
is, and contains its number, date and point (`grounded`). Seven forms are read by rule; twelve
readings of irregular notes were made by a language model (`extractions/impressions_llm.jsonl`)
and pass the same check. An independent reviewer then tried to refute the readings that carry a
point, a number or a class other than impression (66 records, one run of printings standing for its
members) and a sample of 14 plain lists of reprints: it struck out one, a "later state" at C123 that may describe the separate publication.

A copy is tied only when its own note names a printing or a state and exactly one of its edition
answers: by number, or, for a later printing the bibliography lists only by year, by the copy's
own year (`wsbv:assignmentBasis "dated"`). So *Junkie* copies 4 and 5 are in the first and second
state of A1c, copy 6 ("third printing", 1973) is of the 1973 reprint, and the second printing of
*The Four Horsemen of the Apocalypse* is of the 1988 reprint. A copy of the Evergreen *Naked Lunch*
noted as "Second printing" is tied to nothing, because the entry says only "Reprinted several (17?)
times". The record of why is an `rdf:Statement` under the copy's evidence; `bf:itemOf` is untouched.

Not done here:

- Whether the bibliography's word is the right one. A1c's "2nd state" has a new series number and a
  higher price, and the entry also records a 1970 reprint: they may be the same thing. Nothing here
  decides that; `extractions/impressions_refuted.json` and a re-reading are how the owner would.
- What a variant or state is a subdivision of when the note says "of first printing" (A2a, A54a):
  each is recorded against its edition, not against that printing.
- Notes whose parts are separate notes ("Two printings:" at A17a, "two variants:" at A19b, "Four
  cover variations:" at C730), a year in which an entry was printed more than once, and printings
  the note counts without dating ("Reprinted several (17?) times").
- Copies tied to an issue or a variant. No copy's note names one by number yet.
- Text reprinted from another publication.

## Crosswalk summary (4.0 instances)

| Status | Count |
| --- | --- |
| same number | 296 |
| renumbered | 1,259 |
| moved to another section | 2 |
| merged into | 3 |
| not in 5.0 | 7 |

Decided by: near-identical text 1,442; further rules 71; reading both citations 54 (column `decided`).

Two of the three merged entries stood as unresolved until 4 December 2026. Each is a later printing
that 5.0 no longer gives an entry of its own and lists in a note under the edition it reprints:
A59d (*Queer*, Picador, 1987) is "Reprinted 1987" under A57c, and D146 (*Le Lettere dello Yage*,
Sugar, 1967) is "Reprinted 1967" under D271a, which 5.0 dates 1963. Both notes were found in the
text of 5.0 and are read as an impression of that edition (`impressions.ttl`). `data.ttl` describes
A59d and does not yet name its successor; that statement is the owner's to make.

Most numbers move between versions. *The Retreat Diaries* is A35 in 4.0 and A34 in 5.0; A35 in 5.0 is
*The Third Mind*.

Version 4.0 itself uses four numbers twice (C102, G22, G23, G24). The crosswalk calls the second use
`G22-2` and so on, so `abr40-g22` is the first entry printed under that number.

## What has not been done

- Titles and publication statements have been reviewed (above). The physical description has not.
  Where a field and the citation disagree, the citation is right.
- A copyright year printed with a date ("1966, ©1959") was read for about 70 editions and is in
  `review/llm_imprints.jsonl`, but is not recorded on the edition.
- Periodical issues (745) are labelled with their whole citation and were not reviewed, apart from
  the 40 the rules could not split.
- Editors, translators and foreword writers are still inside the citation text.
- Notes under a periodical contribution attach to the issue, not the contribution.
- The "Chronology" section of 5.0 is left out.
- The entities are only as good as the imprints they come from. A wrong split that still looks like
  a name is an entity; the reviewer's reading caught eight.
- Variant forms of one body are separate entities where they differ by more than spelling:
  "Christian Bourgois" and "C. Bourgois", "Penguin" and "Penguin Books".
- Authors the rules did not recognise have no entity: a heading that opens with a name not written
  surname first ("DJ Spooky", "Mc Neill, Malcolm"), and second and third authors beyond the first
  full stop. Editors, translators and others credited in a citation or note now do (see
  "Contributors").
- Periodicals (731 titles on section C entries) are still labelled blank nodes.
- No SHACL shapes have been run over `abr50.ttl`.
- A new copy should be recorded against its 5.0 edition directly (`bf:itemOf wsbi:abr50-…`). It
  then has no 4.0 record, and its edition is described by the 5.0 entry alone.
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

Then the review, which needs only the files in this directory:

```
python review.py entries ../work        # abr50_entries.csv, from the parse
python review.py verify                 # review/llm.jsonl -> accepted.jsonl, rejected.jsonl, report.json
python review.py apply                  # accepted values into ../abr50.ttl
```

`build_ttl.py` writes the rule-made file; `review.py apply` must follow it, or the reviewed titles are
lost. `review.py input WORK OUT` writes the batches a model is asked to read, should the reading be
repeated.

Requires `rdflib` and poppler's `pdftotext`. The PDFs are not in this repository. Rerun from the two
PDFs on 28 November 2026, the six scripts reproduced `abr50_instances.csv` and the crosswalk row
for row, and `abr50.ttl` (before review) line for line apart from the order of blank nodes.

Checks worth keeping: the parser finds 1,600 entries in 5.0 (its preface says 1,575) and 1,275 in 4.0
(the 5.0 preface says 1,271).
