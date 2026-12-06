# Ontology design: what is reused, what is added, and why

This document records the modelling decisions behind the data published at
[wsburroughs.link](https://wsburroughs.link): which vocabularies are reused and how, which local
terms were added and why, and the questions the model is meant to answer for the
people who use it. Every competency question below is given as a SPARQL query that runs against
the public endpoint, and a test runs them all on every build.

The companion document, [WORKFLOWS.md](WORKFLOWS.md), describes how the data was made.

## What is being described

Three things, kept apart:

1. **A collection.** 320 copies of works by and about William S. Burroughs, catalogued by hand in
   `data.ttl`. Most of what is known about each copy is a free-text note by the collector.
2. **A bibliography.** Every entry of Brian E. C. Schottlaender's *Anything But Routine* 5.0
   (1,600 entries, 2,081 editions), rendered from its text, whether or not a copy is held.
3. **What programs derive from the two.** One identifier per person, publisher and place; links to
   Wikidata and library authority files; facts about each copy read out of its note; and what the
   bibliography's notes tell apart within an edition.

## Design rules

These rules decided the cases below. They are listed first because most of the individual
decisions follow from them.

1. **Reuse before adding.** A term from BIBFRAME, ARM, PROV-O, SKOS, Dublin Core or RDF itself is
   used wherever one fits. A local term is added only where none does. The tables under "Terms
   added" say what each was needed for, so the list doubles as a set of findings about copy-level
   description; a few terms also carry the gap as a note in `vocab.ttl`. The terms for an
   impression, an issue, a state and a variant are stated against an edition and a copy only, and
   what BIBFRAME and ARM lack for them is recorded where they are mapped ("What these terms attach
   to" below).
2. **A term of the field must be citable.** Where a local term names a concept of descriptive
   bibliography, it uses the bibliographer's word and cites a source for it. No covering term is
   coined for convenience (see "The term that was withdrawn" below).
3. **The hand-written description is never rewritten.** `data.ttl` is read, never written. What
   programs derive lives in separate named graphs, and any derived layer can be deleted and rebuilt.
4. **Every derived statement quotes its source.** A fact read from a note carries the exact passage
   and its character offset, and says whether a rule or a language model read it.
5. **The class follows the source's word.** Where the data repeats a claim made by a source ("1st
   state"), the class records what the source calls the thing. It is an attributed claim, not this
   dataset's judgement.
6. **Precision over recall.** Anything uncertain is left out and logged with a reason. An absent
   value means "not said", never "no".
7. **A copy names its edition, and nothing finer.** `bf:itemOf` points at the edition. Finer ties
   (to a limitation series, a printing, a state) are derived statements with a record of why, and
   can be dropped without touching the catalogue.

## The model at a glance

```mermaid
flowchart TB
    W["bf:Work<br/>a numbered entry"] -->|"bf:hasInstance"| I["bf:Instance<br/>an edition (5.0 number)"]
    I -->|"dcterms:replaces"| I40["bf:Instance<br/>the record under its 4.0 number"]
    I40 -->|"dcterms:isReplacedBy"| I
    IT["bf:Item<br/>a copy in the collection"] -->|"bf:itemOf"| I
    I -->|"bf:provisionActivity"| P["bf:Publication<br/>place, publisher, date"]
    P -->|"bf:agent, bf:place"| A["bf:Agent, bf:Place<br/>one identifier each"]
    S["wsbv:Impression, wsbv:Issue,<br/>wsbv:State, wsbv:Variant,<br/>wsbv:LimitationSeries"] -->|"wsbv:subdivisionOf"| I
    IT -.->|"wsbv:inSeries, wsbv:inImpression,<br/>wsbv:inState (derived)"| S
    IT -->|"bf:note"| N["bf:Note of type<br/>armnote:descriptiveNote<br/>the collector's note"]
    E["Evidence node<br/>signature, inscription,<br/>limitation, ownership, ..."] -->|"prov:wasDerivedFrom"| IT
    IT -->|"arm:markedBy,<br/>arm:hasItemHistory, ..."| E
    E -.->|"wsbv:sourceQuote<br/>wsbv:sourceOffset"| N
    A -.->|"skos:exactMatch<br/>skos:closeMatch"| X["Wikidata, VIAF,<br/>LCNAF, ISNI"]
    M["wsbv:Match<br/>how a link was made"] -->|"wsbv:matchSubject"| A
```

Solid arrows are statements made in the source or in the bibliography. Dotted arrows are derived.

The data is served as one named graph per layer, so a consumer can query the hand-made description
alone or add the derived layers to it:

| Graph | Holds | Made by |
| --- | --- | --- |
| `…/graph/data` | The catalogue, with one identifier per agent, place and role | Hand, then one rewriting step |
| `…/graph/abr50` | *Anything But Routine* 5.0, entry by entry | Program, then review |
| `…/graph/evidence` | Facts about each copy read from its note | Rules and a language model, verified |
| `…/graph/series` | Limitation series, and the copies that belong to them | Rules |
| `…/graph/impressions` | Impressions, issues, states and variants, and the copies tied to them | Rules and a language model, verified |
| `…/graph/links` | Links to Wikidata and authority files, each with its record | Reconciliation |
| `…/graph/vocab` | The local vocabulary | Hand |
| `…/graph/meta` | The dataset description (VoID), counted at start-up | Program |

## Vocabularies reused

| Vocabulary | Used for | Notes |
| --- | --- | --- |
| [BIBFRAME 2](https://id.loc.gov/ontologies/bibframe.html) (`bf:`) | The backbone: `Work`, `Instance`, `Item`, titles, contributions, publication statements, identifiers, notes, classification; `electronicLocator` for where a version of the bibliography is published | Both the catalogue and the bibliography use the same shapes, so one query reads either |
| [ARM 1.0](https://w3id.org/arm/ontology/1.0/) (`arm:`) | Rare-materials description: `Binding`, `Enclosure`, `Frame`, `Mount`, `PhysicalCondition`; marks on a copy (`markedBy` an `Autograph`, `Inscription`, `Bookplate`, `Annotation` or `Marking`); a copy's history (`hasItemHistory` a `CustodialHistory` made of `Event`s); `hasType` for the type of a note or an enclosure | The data was moved from ARM 0.1 on 29 November 2026. 1.0 is one ontology where 0.1 was three, and it dropped 0.1's activity classes and note classes. [ARM_MIGRATION.md](ARM_MIGRATION.md) has the whole mapping and the owner's nine decisions |
| ARM 1.0 note types (`armnote:`) and relators (`armrel:`) | The type of a note (`descriptiveNote`, `limitationNote`); two roles the Library of Congress list does not have (`transferer`, `dealer`) | The concept is used, not a literal, so that a type can be queried |
| [RBMS Controlled Vocabulary](https://id.loc.gov/vocabulary/rbmscv.html) (`rbms:`) | Kinds of copy on `bf:genreForm` (presentation copy, association copy, author's copy, advance copy, authors' autographs); the type of an enclosure (dust jackets, slipcases) | As the Library of Congress publishes it. The thirteen addresses used before were in the ARM 0.1 repository and had stopped resolving |
| [PROV-O](https://www.w3.org/TR/prov-o/) (`prov:`) | Where a derived statement came from: `wasDerivedFrom` (the copy or edition), `wasGeneratedBy` (the run), `wasAttributedTo` (a dealer quoted) | |
| [SKOS](https://www.w3.org/TR/skos-reference/) (`skos:`) | Outbound links in two strengths (`exactMatch`, `closeMatch`); notes on local terms | A close match is plausible and unconfirmed |
| Dublin Core terms (`dcterms:`) | `bibliographicCitation` (the citation as printed), `replaces` and `isReplacedBy` (between versions of the bibliography), dataset metadata | |
| RDF reification (`rdf:Statement`) | A record attached to one derived triple: a kind of copy, or a copy's tie to a printing or state | Chosen over a new class for each kind of record |
| LC relators | Roles of contributors to a work or an edition, and of those who signed, inscribed, annotated or owned a copy | 34 roles, each linked to its term and each code looked up at id.loc.gov; two more are linked to ARM's relator list |
| BFLC (`bflc:`) | `simplePlace`, `simpleAgent`: the transcribed form of a place or publisher, kept beside the identifier | First used from memory of LC's extension (see `REPORT.md`). Checked against the published file on 1 December 2026: both are declared, as datatype properties, and are used as such |
| [VoID](https://www.w3.org/TR/void/) | The dataset description: layers as subsets, class partitions, linksets | Counts are computed, not written by hand |
| [SHACL](https://www.w3.org/TR/shacl/) | The constraints the derived layers must satisfy (`shapes.ttl`) | A failed validation fails the build |

## Reuse decisions

Each decision is given with the alternative considered and the reason.

**An entry of the bibliography is a `bf:Work`; a lettered edition is a `bf:Instance`.** The
bibliography numbers a work (A1) and letters its editions (A1a, A1c). That is BIBFRAME's own
distinction, so no new class is needed. Each edition the bibliography lists keeps its citation
verbatim in `dcterms:bibliographicCitation`, because the fields split from it were made by program
and the citation is what settles a disagreement.

**Two versions of the bibliography are related, not merged.** The collector's notes cite version
4.0 numbers, most of which changed in 5.0. A 5.0 edition says `dcterms:replaces` its 4.0 record,
and the 4.0 record says `dcterms:isReplacedBy`. The alternative, renaming the old records, would
have broken every published address and every note that cites one. A query that goes from a copy
to its edition uses `bf:itemOf/dcterms:replaces?`, so both records list the copy.

**The bibliography is one thing and its rendering here another.** `https://wsburroughs.link/abr50`
is the rendering: a `void:Dataset`, every entry as a work and its editions. The bibliography
itself is a work it already lists, because it enters itself (I12) with versions 1.0 to 4.0 as
editions. Each of those citations prints where the version is posted, and that address is the
edition's `bf:electronicLocator`, which BIBFRAME declares without a domain or a range. Version
5.0 is not an entry of itself, so its record is made here (`…/data/Instance/anything-but-routine-5.0`):
a fifth edition of that work, with its title, its address and its date from the sheet that opens
the PDF and its notice from the page that closes it. It has no entry number, no section and no
citation, and is the one edition in the layer of which that is true. The rendering names it as its
`dcterms:source` and says it `prov:wasDerivedFrom` it, and whatever a note of the bibliography
tells apart is `wsbv:establishedBy` it. Until 5 December 2026 all three named the rendering or an
address outside the dataset, and the site's links to "Anything But Routine 5.0" went to the
rendering's address. The rendering still names Schottlaender as its creator and rights holder, as
the owner decided on 2 December 2026; that is not revisited here.

**Agents and places are blank nodes in the source and named resources in the service.** The
catalogue was written with unnamed nodes carrying labels. Rather than edit it, one step collapses
them into one identifier per name (`…/data/Agent/grove-press`), keeping the transcribed form as
`bflc:simplePlace` and `bflc:simpleAgent`. The bibliography's names get the same identifiers, so a
publisher is one resource whether or not a copy is held.

**A credit is a contribution with a relator term for its role.** The bibliography's citations
and notes say who edited, translated, introduced or narrated an edition. Each is a
`bf:Contribution` on the edition that prints it, and its `bf:Role` is linked to a term of the
Library of Congress relator list. No role is coined: where the list has no narrow term, the
broader one is used (an afterword's writer is a "writer of supplementary textual content").
An author stays on the work, as BIBFRAME has it; the others are on the edition, because it is the
edition's citation that credits them.

**A signature is a mark on the copy, with its signer.** A copy is `arm:markedBy` an
`arm:Autograph`, and the autograph has a `bf:Contribution` whose role is signer. ARM 1.0 could
also say "signed by" with a contribution straight on the copy; the mark was chosen because a
signature here has a place on the copy, sometimes a date, and always a quoted passage, and those
belong to the signature and not to the person's relation to the book. An inscription is the same
shape, with an inscriber and the person it is to, and so are a bookplate (`arm:Bookplate`), a
notation or correction (`arm:Annotation`) and a drawing (`arm:Marking`). Under ARM 0.1 a signature
was an activity (`arma:SignerActivity`), because 0.1's autograph excluded a signature added after
production; 1.0 defines an autograph as a person's name in their own hand and has no activity
classes.

**Whoever acts on a copy has a role from a published list.** The roles are the dataset's own role
records, as for an author or an editor, each tied to a relator term: signer, inscriber, dedicatee,
annotator, artist and former owner in the Library of Congress list, transferer and dealer in ARM's.
The person an inscription is to is the dedicatee. No relator fits exactly ("addressee" is defined
for correspondence, ARM's "recipient" for a bequest or gift), and dedicatee is the counterpart of
inscriber, which the Library of Congress defines as the writer of a statement of dedication or gift.

**A former owner is an event in the copy's custodial history.** A copy `arm:hasItemHistory` an
`arm:CustodialHistory`, each claim of ownership is an `arm:Event` in it, and the owner is that
event's contributor in the role former owner. An event is not typed by how the copy changed hands
(sale, gift), because the notes rarely say; `wsbv:basis` says what the claim rests on instead.

**A note or an enclosure says what type it is with a concept.** ARM 1.0 has no class for a
descriptive note, a limitation note, a dust jacket or a slipcase: each is a `bf:Note` or an
`arm:Enclosure` with `arm:hasType`. The collector's note is typed with ARM's `descriptiveNote`, a
limitation with its `limitationNote`, and a jacket or slipcase with the RBMS term. An enclosure
the RBMS list has no word for (a chemise, an envelope) has a label and no type.

**A kind of copy is a reified statement.** "Presentation copy" is recorded as
`bf:genreForm` with an RBMS term. The triple itself cannot carry the passage it rests on, so an
`rdf:Statement` under the copy's evidence holds the triple together with its quote. The same
pattern records why a copy is tied to a printing or a state.

**Links come in two strengths, each with a record.** `skos:exactMatch` is used only where name,
type and dates agree and something independent corroborates the match; a plausible, unique
candidate that nothing confirms is `skos:closeMatch`. Each link has a `wsbv:Match` saying how it
was made and which signals agreed, so a consumer can choose which to trust.

**Derived layers are named graphs, not annotations on each triple.** Keeping the layers apart is
what lets rule 3 hold: the catalogue can be read without anything a program added to it.

## Terms added

All 42 local terms are in [`vocab.ttl`](vocab.ttl) under `https://wsburroughs.link/vocab/`, and each
resolves. The file is under the MIT licence, as the software is, and says so; the data is under CC BY-NC-SA 4.0. Each has one label and one definition, which `tests/test_vocab.py` holds. The file has two parts. The first holds nineteen terms for what a bibliography tells
apart within an edition and for a copy's place there ("Within an edition", "Tying a copy to what
it is one of" and "What these terms attach to" below). The second holds the other 23. Three of
those carry a note on the gap they fill or on how ARM differs (`wsbv:basis`, `wsbv:LaidInNote`,
`wsbv:markKind`); for the rest the tables below give the reason, where there is one.

### Provenance of what programs assert

| Term | What it records | Why it was needed |
| --- | --- | --- |
| `wsbv:sourceQuote`, `wsbv:sourceOffset` | The exact passage a statement was read from, and where it starts | PROV says what a statement derives from, not which words |
| `wsbv:sourceNote` | The whole note a passage is taken from | A note on a bibliography entry is an unnamed node with no address to point at |
| `wsbv:statedBy` | The statement rests on someone quoted, typically a bookseller | Separates the collector's observation from a dealer's word; a sub-property of `prov:wasAttributedTo` |
| `wsbv:certainty` | A hedge carried over from the note: presumed, uncertain | |
| `wsbv:agentAsWritten` | The name as written, where it differs from the entity's label | Keeps "Hunke" beside Herbert Huncke |
| `wsbv:mintedFrom` | Marks an agent first met in a note | |

### Describing a copy

| Term | What it records | Gap |
| --- | --- | --- |
| `wsbv:statedEditionSize` | An edition size a note states outright | |
| `wsbv:location` | Where on the copy a signature or inscription sits | |
| `wsbv:markKind` | The note's word for a mark: drawing, notation, correction, bookplate, ownership signature | ARM 1.0 has a class for most of them and the mark is typed with it; the word is kept because the classes are coarser than the notes (a notation and a correction are both an `arm:Annotation`, an owner's signature and an author's both an `arm:Autograph`) |
| `wsbv:basis` | What an ownership claim rests on | An `arm:Event` names the former owner and can be typed by how a copy changed hands; it has no place for the kind of evidence behind the claim |
| `wsbv:asIssued` | The housing is the one the publisher issued | |
| `wsbv:LaidInNote` | Material loosely inserted in a copy | `arm:Enclosure` is a container, not something enclosed |
| `wsbv:DealerDescription` | A bookseller's description quoted in the note | |

### Within an edition

A bibliography tells copies of one edition apart: by printing, by issue, by state, and where it
will not commit itself, as variants. These terms say so with the words of descriptive
bibliography. Each is defined against an edition and a copy of it, and against nothing else.

| Term | Meaning | Source for the term |
| --- | --- | --- |
| `wsbv:Impression` | All the copies of an edition printed at one time; a "printing" | Carter and Barker, *ABC for Book Collectors*, 8th ed. (2004), p. 87; the DCRMR glossary gives "printing" as a synonym |
| `wsbv:Issue` | Copies planned by the publisher as a publishing unit of their own, and marked as such | Tanselle, "The Bibliographical Concepts of Issue and State", *PBSA* 69 (1975), as given in Carter and Barker, pp. 133-135, and in the DCRMR glossary |
| `wsbv:LimitationSeries` | The numbered or lettered copies of an edition; a kind of issue | Follows from the definition of issue |
| `wsbv:State` | Copies of a sheet or casing that differ in a way the publisher does not present as a separate publishing effort | Tanselle, as above. Strictly a state is of the part that differs, not of the book |
| `wsbv:Variant` | Copies that differ, where which came first or what the difference amounts to is not settled | Carter and Barker, p. 227 |
| `wsbv:point` | What tells these copies from the others, in the note's own words | Carter and Barker, p. 170 |
| `wsbv:ordinal` | The number the source gives ("2nd printing", "2nd state") | A plain word. For a state or issue it is the source's claim about priority |
| `wsbv:subdivisionOf` | Every copy of this is also a copy of the edition named | A plain word. It names the edition and nothing finer |
| `wsbv:establishedBy` | The source that tells these copies apart | |
| `wsbv:designationScheme`, `wsbv:issuedSigned` | How a series is marked; whether its copies were issued signed | |
| `wsbv:copyDesignation`, `wsbv:designationType` | The number or letter a copy bears, and its kind | |
| `wsbv:seriesSize` | The N of "number 22 of N"; on a series, the number of its copies | Deliberately not an edition size: one edition often contains several series |

Four choices here were the owner's, made on 28 November 2026:

- **"Impression", not "printing",** as the class name and in addresses, labelled "Impression
  (printing)".
- **All four have addresses,** although a state is strictly of a part of the book.
- **The class follows the word the note uses.** "Reprinted" is an impression of the entry it stands
  under; "Reissued" is an issue. Where the bibliography holds a word at arm's length (`“issues”` in
  its own quotation marks, "so-called") or says "variant", the class is `wsbv:Variant`.
- **An order is recorded only where the note gives a number.** The order in which a note lists two
  states is not an order.

### Tying a copy to what it is one of

| Term | What it says |
| --- | --- |
| `wsbv:inIssue` | The copy is of this issue. No copy has this stated of it yet: see below |
| `wsbv:inSeries` | The copy is one of this limitation series; a kind of `wsbv:inIssue`, since a series is a kind of issue |
| `wsbv:inImpression` | The copy is of this impression |
| `wsbv:inState` | The copy shows this state |
| `wsbv:assignmentBasis` | Why: `stated` (the copy's note gives a number that exactly one answers to) or `dated` (the note says it is a later printing and the copy's year is that of exactly one printing listed) |
| `wsbv:SeriesAssignment`, `wsbv:assigns`, `wsbv:toSeries` | The record of why a copy is tied to a series |

Every tie is derived, never recorded by hand, and each has a record quoting the passage of the
copy's note it rests on. `wsbv:inIssue` was added on 1 December 2026 so that an issue has what an
impression, a state and a series have. It is declared and not yet stated. The 37 copies tied to a
series have it only as what `wsbv:inSeries` implies. The pipeline does read a copy's note for an
issue, and three notes say "First issue", but none can be tied: the bibliography's notes give no
issue for the one edition named, and the other two copies name no edition. Nothing yet writes
the property. Seven editions have an issue that is not a limitation series; the collection holds
four of them, in 6 copies. A variant has no tie at all.

### What these terms attach to

Nineteen of the terms in the two sections above are stated without naming what carries them:
all but `wsbv:SeriesAssignment`, `wsbv:assigns` and `wsbv:toSeries`, which are this dataset's own
record of a tie and lean on PROV. In `vocab.ttl` none of the nineteen has a superclass, a domain
or a range outside the nineteen, a datatype apart, and no label, definition or note of theirs
names a term of BIBFRAME, ARM, LRMoo or CIDOC CRM. They are defined against an edition and a
copy of it. Three are said on a statement of limitation about a copy, and one on the record of a
tie. They have no term of their own for a year. What plays each of those parts is said here,
once for each family of ontologies.

| Part | BIBFRAME and ARM | LRMoo and CIDOC CRM |
| --- | --- | --- |
| An edition | `bf:Instance` | `F3_Manifestation` |
| A copy | `bf:Item` | `F5_Item` |
| A copy is of an edition | `bf:itemOf` | `R7_exemplifies` |
| A statement of limitation about a copy | `bf:Note` typed `armnote:limitationNote` | `E13_Attribute_Assignment` |
| The record of why a copy is tied | `rdf:Statement`, `wsbv:SeriesAssignment` | `E13_Attribute_Assignment`, `E17_Type_Assignment` |
| The year of a printing or an issue | `bf:originDate` | `P4_has_time-span` |

`tests/test_vocab.py` holds the first two columns of the tables below to the data. For each row
it runs a query that says what the row says, the query has to cover every statement the data
makes with those terms, and the names in the cell have to be the names in the query, in order.
The third column of the first table is a reading of BIBFRAME and ARM and is not tested.

**In BIBFRAME and ARM,** which is how the data is published:

| Terms | Where they sit in the data | What BIBFRAME and ARM lack |
| --- | --- | --- |
| `wsbv:Impression`, `wsbv:Issue`, `wsbv:State`, `wsbv:Variant`, `wsbv:LimitationSeries` | A resource of its own, with no BIBFRAME or ARM class | A class between `bf:Instance` and `bf:Item`: which printing a copy is of, or which state it shows, can otherwise only be said in a note. An issue could be made a `bf:Instance`, as it was here until 1 December 2026; a copy would then be a copy of it or of the edition, not of both |
| `wsbv:subdivisionOf` | From that resource to a `bf:Instance` | `bf:partOf` and `bf:hasPart` describe components of a resource, not subsets of its copies |
| `wsbv:point`, `wsbv:ordinal`, `wsbv:establishedBy` | On that resource, beside its label, the passage that says so, what read it and, for a printing or a reissue, its year (`bf:originDate`) | |
| `wsbv:inImpression`, `wsbv:inIssue`, `wsbv:inSeries`, `wsbv:inState` | From a `bf:Item` whose `bf:itemOf` names the same edition, and is left naming it | A property from a copy to anything finer than its edition |
| `wsbv:assignmentBasis` | On the record of the tie: an `rdf:Statement` for an impression or a state, a `wsbv:SeriesAssignment` for a series | |
| `wsbv:copyDesignation`, `wsbv:designationType` | On the copy's statement of limitation, a `bf:Note` typed `armnote:limitationNote` | The note holds the statement only as a string, so "which copy is this" cannot be asked |
| `wsbv:seriesSize` | On that `bf:Note`, and on a `wsbv:LimitationSeries` | |
| `wsbv:designationScheme`, `wsbv:issuedSigned` | On a `wsbv:LimitationSeries` | |

**In LRMoo and CIDOC CRM,** which is what `publish/lrmoo.py` writes when it converts the data
([LRMOO.md](LRMOO.md) argues each choice):

| Terms | What the converter writes |
| --- | --- |
| `wsbv:Impression` | The `F32_Item_Production_Event` that made the copies; its year a `P4_has_time-span` |
| `wsbv:Issue`, `wsbv:LimitationSeries` | An `F3_Manifestation`, also an `E99_Product_Type`; a year through an `F30_Manifestation_Creation`. A reissue and a limitation series are told apart only by what else is said of them |
| `wsbv:State`, `wsbv:Variant` | An `E55_Type`, with the local class as its own type (`P2_has_type`) |
| `wsbv:subdivisionOf` | `R27_materialized` from a printing to its edition; `P127_has_broader_term` from an issue, a state or a variant |
| `wsbv:point` | `P3_has_note` |
| `wsbv:ordinal` | An `E41_Appellation` typed with the local term (`P1_is_identified_by`) |
| `wsbv:establishedBy` | Not converted |
| `wsbv:inImpression` | `R28_produced`, from the printing to the copy |
| `wsbv:inIssue` | Nothing: it has no statement of its own |
| `wsbv:inSeries` | `R7_exemplifies`: the copy exemplifies the series, and reaches its edition only through it |
| `wsbv:inState` | `P2_has_type` on the copy, made by an `E17_Type_Assignment` |
| `wsbv:assignmentBasis` | A type (`P2_has_type`) of the `E13_Attribute_Assignment` or `E17_Type_Assignment` that records the tie |
| `wsbv:copyDesignation` | An `E42_Identifier` of the copy, typed with the local term |
| `wsbv:designationType` | Not converted |
| `wsbv:seriesSize` | An `E54_Dimension` typed with the local term (`P43_has_dimension`): of the copy where its note gives the size, of the series where the bibliography does |
| `wsbv:designationScheme` | A type (`P2_has_type`) of the series |
| `wsbv:issuedSigned` | Not converted |

The terms ask one thing of whatever carries them: that a copy of an impression, an issue, a
state or a variant is still a copy of the edition. `wsbv:subdivisionOf` says so in as many words,
and each tie leaves the copy's tie to its edition as it is. BIBFRAME as used here allows that.
The conversion to LRMoo does not keep it for an issue. A copy there has exactly one publication,
and the conversion makes an issue a publication, so the 37 copies tied to a series exemplify the
series and reach their editions only through it. LRMoo declares no class for an issue; that
mapping follows a note of the IFLA model and an example of LRMoo's, was accepted in review partly
because this dataset then typed an issue as an instance, and has not been reviewed since it
stopped. So on this point the terms are not neutral between the two families: they take the side
the published data takes.

Five working answers are behind this section. The agent proposed them and the owner accepted
them to work from on 1 December 2026; each can be reopened.

- **An impression is the copies printed at one time, not the event of printing them.** The LRMoo
  mapping says they are what one production event made. Whether a state is a group of copies at
  all stays open: strictly it is of a part of the book.
- **An issue is not an edition in its own right.** Until that day `wsbv:Issue` was a subclass of
  `bf:Instance` and the 128 limitation series were typed as instances, though no copy's
  `bf:itemOf` ever named one. The IFLA model says a change made during production strictly gives
  a new manifestation, which may be called a state or an issue, and the rare-books cataloguing
  rules by default make one record for each issue ([LRMOO.md](LRMOO.md), "What follows" and
  "Earlier work"). The conversion to LRMoo follows them.
- **A copy's tie to an issue is declared** (`wsbv:inIssue`). Nothing states it yet.
- **These terms have no name of their own.** They are named by what they describe: impression,
  issue, state and variant, and a copy's place among them (rule 2).
- **The stated scope is modern publications.** The bibliography is of one twentieth-century
  author. Its entries are books, pamphlets and broadsides, and also contributions to
  periodicals and sound and video recordings: 55 of the 326 impressions, issues, states, variants
  and series are on entries of sections C, E, F and G. The four classes are the field's general
  terms and are untested on earlier books. The terms for limitation belong to modern publishing
  practice. Format, collation and cancels are not covered. The scope is stated here, not in
  `vocab.ttl`.

Two reviewers that had not made the change tried to refute it on 1 December 2026, one on the
terms and the two mappings, one on the test and on anything the service could lose. Nothing was
found lost: all 33 questions, the pages, `series.ttl` and the terms' addresses are as they were,
apart from the type that was removed. Both mapping tables held, row by row. What the reviewers
refuted was in the prose and in the test, and is corrected above:

- that no copy's note had been read for an issue (three say "First issue");
- that the terms take no side between the two families;
- that an impression is a group of copies "like a state", which the vocabulary itself doubts;
- that each of the other 23 terms states the gap it fills (three do);
- that the scope is books;
- that the test held the two tables to the data. It checked that the rows were there. It now
  holds each row to a query.

Left as they stand and recorded here or under "Known tensions": where the nineteen terms end;
that nothing writes `wsbv:inIssue`; that the mapping of an issue to a publication in LRMoo has
not been reviewed since its second ground went; and the domain of `bf:originDate`, which one
reviewer could not reach and which was then read. The reviewers were language models, and what
was changed after their reports has not been reviewed again.

### Reconciliation

`wsbv:Match` with `wsbv:matchSubject`, `wsbv:matchRelation`, `wsbv:matchObject`, `wsbv:method` and
`wsbv:signals` records how one outbound link was made.

## The term that was withdrawn

Limitation series were first published, for a few hours, under a covering class
`wsbv:BibliographicUnit`, with addresses under `/data/Unit/`. The idea was one class for any group
of copies below an entry. When the owner asked for a definition of "unit" with an attribution, the
only attribution available was this project. Descriptive bibliography already has edition,
impression, issue, state and variant, each with a literature behind it, and a new umbrella word
would have hidden an open question (is a state a group of copies at all?) behind an abstraction.

The term was withdrawn, the series were renamed as what they are (an issue), and the old addresses
redirect. Rule 2 above is the result. There is still no covering term: a query that wants "anything
within an edition" asks for `wsbv:subdivisionOf`.

## Constraints

`shapes.ttl` states what the derived layers must satisfy, and the build fails if they do not:

- every evidence node quotes a passage and names the copy it derives from;
- a contribution has one role, and an agent or at least the name as written;
- a signature is a mark on exactly one copy and names its signer, unless it is an owner's
  signature the note does not attribute;
- a claim of former ownership is an event in the custodial history of exactly one copy, and says
  what it rests on;
- a limitation series has a size, a scheme and exactly one edition;
- an impression, issue, state or variant names exactly one edition, quotes its note, and has at
  most one ordinal, one point and one date;
- a copy is tied to at most one series, one impression and one state, and each tie has its record;
- every record of an outbound link names its subject, its object, the relation, the method and the date.

Beyond SHACL, the validator checks that every quoted passage is in its source at the stated offset.

## Use against declarations

The vocabularies above are reused. This section says whether they are used as they declare
themselves. `python -m publish.conformance` takes every statement in the data layers whose
property belongs to BIBFRAME, BFLC, ARM, PROV-O, SKOS or Dublin Core, or is a local property
declared a kind of one, and holds it to the domain and range that property declares. The
declarations were read from each vocabulary's published file on 1 December 2026 and are kept in
`publish/declarations.json`, with each file's size and SHA-256; a term is never added there by
hand. A test runs the check on every build and holds the figures below to it.

Every class and property the data uses from the six is declared by its vocabulary. No node falls
on both sides of any of the eight class disjointnesses the six declare (BIBFRAME declares none).
The data uses 54 such properties. 31 declare a domain or a range, and of those the eleven below
are not used as declared. 12 more are held only to being given a resource or a literal, which
they are (`bf:agent`, `bf:place`, `bf:hasPart`, `bf:partOf` and `arm:hasType` among them), and
the other 11, most of them Dublin Core's, declare nothing that binds.

| Property | Declared | In the data | Statements | What the departure is |
| --- | --- | --- | --- | --- |
| `bf:source` | An object property, its value a `bf:Source` | A string naming the scheme ("Schottlaender v5.0") | 7,290 of 7,290 | A wrong kind of value |
| `bf:originDate` | For a `bf:Work` | On editions, copies, impressions and issues | 2,630 of 4,219 | A type that is false of the thing |
| `bf:instanceOf` | From a `bf:Instance` to a `bf:Work` | From three copies to a record made under a 4.0 number | 3 of 2,270 | A type that is false of the thing; a target nothing here describes |
| `prov:generatedAtTime` | An `xsd:dateTime` | An `xsd:date` | 640 of 640 | A wrong kind of value |
| `skos:exactMatch`, `skos:closeMatch` | Between two `skos:Concept`s | From records of agents, places and roles to other datasets | 640 of 640 | A common practice; a target nothing here describes |
| `arm:markedBy` | On an `arm:Marking` | On the copy that bears the marking | 165 of 165 | The vocabulary's own declaration |
| `prov:wasDerivedFrom`, `prov:wasGeneratedBy`, `prov:wasAttributedTo`, `wsbv:statedBy` | From a `prov:Entity`, to a `prov:Entity`, a `prov:Activity` or a `prov:Agent` | On marks, notes, records of ties, impressions, issues, states and variants, none typed directly with a PROV class | 1,792 of 1,829 | An inference that is true of the thing |

Eighteen findings are behind those rows, one for each property, side and kind of departure.
`publish/conformance_known.json` lists them: what each is taken to be, which file or stage writes
its statements, and the layers and classes it is found on. The build fails on a finding that is
not listed, on a listed one that has gone, on a known one in a new layer or on a new class, and
where an entry sets a limit, on more of it. The readings are the agent's. The owner has not
ruled on any of them, and nothing in the data was changed on account of this check.

- **A wrong kind of value** cannot be read as declared. A string is not a `bf:Source`. And in
  XML Schema a date is not a value of `xsd:dateTime`, so `prov:generatedAtTime` is the one
  finding that a reasoner which knows both datatypes would call a contradiction. The reasoner
  run here does not, and the next section says why.
- **A type that is false of the thing** is what a reasoner adds: each dated edition, copy,
  impression and issue a work; each of three copies an edition. Nothing declares the classes
  disjoint, so it adds the type and reports nothing. `bf:date` may be the property for a
  printing's year: it declares no domain, and its definition names printing and issue.
- **The vocabulary's own declaration.** ARM defines `arm:markedBy` as a resource's relationship
  to a marking it bears, and its guidelines write a copy marked by an inscription, which is how
  the data uses it. Its declared domain is `arm:Marking`, as is that of `arm:marks`, the
  relationship the other way.
- **A common practice.** SKOS declares its mapping properties between concepts. Using them from
  a record of a person to Wikidata is usual and says, strictly, that the record is a concept.
- **An inference that is true of the thing.** PROV-O declares its domains and ranges so that
  what is derived or generated is an entity and who it is attributed to an agent. A mark read
  from a note is one and a bookseller the other. Only 37 of these statements are on something
  typed so, the records of series ties.
- **A target nothing here describes** is in another dataset, or is one of two 4.0 records that
  three copies name and nothing describes.

Four copies in `data.ttl` are typed `bf:Text` as well as `bf:Item`. `bf:Text` is a kind of work,
so they pass wherever a work is declared: the four carry `bf:originDate` too, which makes 2,634
in all on something that is not a work. No declaration is broken, because BIBFRAME declares
nothing disjoint, and the check lists every node typed as two of work, instance and item.

What the check cannot say:

- **Only formal declarations are read.** BIBFRAME gives most of its properties a "Suggested use"
  in a comment, and Dublin Core says what a domain or range "includes". Neither binds, and
  neither is checked.
- **Four vocabularies were not read:** VoID, whose file could not be fetched, FOAF, the Dublin
  Core elements and RDF's own. One thing is visible there without a check: the sections of the
  bibliography are records typed `bf:Classification`, and their hierarchy is stated with
  `rdfs:subClassOf`, which makes each a class as well.
- **The vocabulary and the dataset's description of itself are not checked** (the `vocab` and
  `meta` layers). Checking them adds no finding.
- **The table cannot be verified from this repository.** The ontology files are not in it.
- **A use that keeps to every declaration can still be a poor use of the term.**

Two reviewers that had not made the check tried to refute it on 1 December 2026, one against
the ontology files, one on the test and this section. The table was found to be a faithful
reading and every count reproduced. What they refuted is corrected above: `wsbv:statedBy` was
not checked though it is declared a kind of a PROV property; four dated copies were hidden by
their second type; a symmetric property was not treated as an object property; the readings
mixed where a statement comes from with what its departure means, and called a PROV domain an
intended inference where a BIBFRAME one was a fault, without saying why; and the test could be
passed with a known finding widened, a listed one silently gone, or the table edited. The
corrections were not reviewed again, and the reviewers were language models.

## What a reasoner makes of the data

The check above takes one statement at a time and draws no inference. On 1 December 2026 a
reasoner was given the six vocabularies' files and the eight graphs together, to ask two things:
whether, with everything the vocabularies' axioms entail, they contradict themselves, and what
they entail that the data does not say. `python -m publish.reasoner` does this with owlrl 7.6.2,
which applies the rules of the OWL 2 RL profile. It is run by hand, because it needs the
ontology files and takes minutes, and it writes `publish/reasoner_report.json`. A test holds
every figure in this section to that file. The figures are of the data as released in 0.13:
135,286 statements in the eight graphs.

**No contradiction was found.** The six files and `vocab.ttl` alone are 5,998 statements, and
17,353 once the rules have run. With the eight graphs they are 140,684 and 327,960. In both the
reasoner reports no error and puts nothing in `owl:Nothing`.

**That says less than it seems to.** A contradiction needs an axiom to break, and the six
vocabularies give few. Between them they declare eight class disjointnesses and one functional
property. BIBFRAME, BFLC and Dublin Core declare neither. The reasoner has three limits of its
own as well:

- **Unions.** OWL 2 RL has no rule for a union in a domain or a range, and the vocabularies
  declare seven unions there. The data states none of the six properties that carry them. One,
  `prov:wasInfluencedBy`, follows 1,830 times from what is stated.
- **Dates.** OWL 2 does not list `xsd:date` among its datatypes, and owlrl sets it apart from
  no other.
- **Plain strings.** owlrl passes over a string that carries no datatype. RDF 1.1 makes it an
  `xsd:string`, so the module gives each one that datatype before the rules run.

Fourteen cases were added to the vocabularies, one at a time, so that the reasoner's silence is
not taken for more than it is.

| Case | Under OWL 2 RL | The reasoner |
| --- | --- | --- |
| Nothing added | Nothing to report | Silent |
| One thing typed as two disjoint classes | A contradiction | Reported |
| The same, in ARM's one disjointness | A contradiction | Reported |
| Disjoint types that follow from two domains | A contradiction | Reported |
| Disjoint types through a chain of sub-properties | A contradiction | Reported |
| A record of a link, as the dataset types it, used as an activity | A contradiction | Reported |
| A string where a date and time is declared | A contradiction | Reported |
| A date and time that is no date | A contradiction | Reported |
| Two different values of a functional property | A contradiction | Reported |
| A value where at most none is allowed | A contradiction | Reported |
| A date where a date and time is declared, as the dataset writes `prov:generatedAtTime` | No rule for it | Silent |
| A date that is no date | No rule for it | Reported |
| A value outside every member of a declared union | No rule for it | Silent |
| A string where a resource is declared, as the dataset writes `bf:source` | No rule for it | Silent |

**The one contradiction the section above names is not reported.** The 640 records of links
give `prov:generatedAtTime` a date. The closure calls each of the three dates they carry an
`xsd:dateTime` as well and reports nothing, which is the second limit above. A reasoner that
reads XML Schema's own account of the two datatypes would report it. None of that kind has been
tried.

**What the data entails and does not say.** These are the types the closure adds to things the
data describes.

| Stated as | Entailed to be | Nodes | By |
| --- | --- | --- | --- |
| Editions, copies, impressions and issues | `bf:Work` | 2,633 | `bf:originDate`, declared for a work |
| Copies | `bf:Instance` | 3 | `bf:instanceOf`, declared from an instance |
| Copies | `arm:Marking` | 109 | `arm:markedBy`, declared on a marking |
| Agents, places and roles | `skos:Concept` | 467 | The SKOS mapping properties, declared between concepts |
| What they are matched to in other datasets | `skos:Concept` | 611 | The same |
| Bindings in the bibliography | `arm:Enclosure` | 1,224 | ARM's declaration that a binding is an enclosure |

The first three rows are false of the things. None is reported, because nothing declares a
work, an instance and an item disjoint, or a copy and a marking. The first row is the figure
the section above gives "in all", reached another way and as it stood at release 0.13: one
edition has been given its date since, which makes that figure 2,634. The closure also makes a `prov:Entity`
of 1,881 nodes, which is the inference PROV-O's declarations are there to give.

**Were impression, issue, state and variant declared disjoint, the data would contradict
nothing.** The run supposes the four set apart from one another, in six statements that are
stated nowhere here, and the reasoner reports no error. Whether to declare them so is the
owner's decision.

What the pass cannot say:

- **It is not a complete reasoner.** OWL 2 RL is a part of OWL 2. No description-logic reasoner
  such as HermiT or Pellet has been run, and one would find a value outside a declared union.
- **Four vocabularies were not loaded,** the four the check above did not read.
- **The report is of release 0.13.** Nothing holds it to the data as it stands later. It gives
  the date of its run and the size of each layer then.
- **No contradiction is not agreement.** Every departure in the section above stands.
- **The pass has not been reviewed.** What OWL 2 lists as its datatypes was read from the
  W3C's pages by a language model.

## Known tensions

These are places where the model is inconsistent or incomplete, stated so that a consumer is not
surprised.

- **`wsbv:inIssue` is declared and never stated.** A copy tied to a limitation series has it only
  by implication, and the store draws no inferences, so a query has to ask for
  `wsbv:inIssue|wsbv:inSeries`. No stage writes it, no shape constrains it and no page asks for it.
- **A variant has no tie.** A copy can be placed in an impression, an issue, a series or a state,
  and not in a variant.
- **The two mappings of the terms within an edition are tables in this document, not RDF.** A test
  holds them to the data and to the converter, but nothing can load them.
- **Where the nineteen terms end is a judgement.** `wsbv:SeriesAssignment`, `wsbv:assigns` and
  `wsbv:toSeries` record a copy's place in a series and are left out because they lean on PROV;
  `wsbv:statedEditionSize` sits on the same notes as `wsbv:seriesSize` and is left out because
  it is about the edition. Neither mapping table covers them.
- **Some properties are used otherwise than their vocabularies declare,** `bf:originDate` and
  `bf:source` most of all. "Use against declarations" above lists them. The store draws no
  inferences, so nothing follows from them in the published data; "What a reasoner makes of the
  data" gives what would.
- **Two patterns record why a copy is tied.** Series use `wsbv:SeriesAssignment`; printings and
  states use `rdf:Statement`. The second avoids new classes and the first could be folded into it.
- **A state or variant "of the first printing" is recorded against its edition,** not against that
  printing.
- **"First edition" is read from an entry's number, not stated.** The edition lettered "a" is the
  first the bibliography lists for a work, and questions C6 and C7 rely on that. The numbering is the
  bibliography's own and agrees with the dates wherever both are given, but no statement in the
  data says which edition is the first.
- **A role in a copy's evidence is a record of the dataset, not the relator itself.** The
  contribution's `bf:role` is `…/data/Role/signer`, which is tied to `relators:sgn` by
  `skos:exactMatch` in the links layer, as an author's role is. A consumer who expects the relator
  address on the contribution has one more step to take.
- **"Dedicatee" is the nearest relator for the person an inscription is to, not an exact one.**
- **Events of ownership are untyped,** where the ARM guidelines type an event with a term for a
  sale or a gift. Two owner's signatures name nobody and are autographs with no contributor.
- **ARM 1.0 may not be developed further.** Its guidelines (March 2021) say each sponsoring body
  decides on adoption for itself, and no later statement was found.
- **Publishers have no kind.** People are `bf:Person`, and the three bookshops named only in the
  collector's notes are `bf:Organization`, but the 660 agents that appear as publishers are plain
  `bf:Agent`. "Publisher" is a role an agent plays in a publication statement, the bibliography
  does not say what kind of body each is, and some are individuals. For an agent met only in a
  note the kind rests on the form of the name ("Books", "Press" and the like make a body).
- **Periodical titles (731) are labelled blank nodes** in the bibliography, not resources.
- **`bf:originDate` holds a copyright year on ten editions of the bibliography,** those whose
  citation prints no other date ("©1996"). Where a publication date is printed, the copyright
  year is not used, and an edition dated only to a decade ("[197?], ©1959") has no
  `bf:originDate`. The publication statement's `bf:date` always keeps the date as printed.
- **The physical description of each edition was split by rule and has not been reviewed.** The
  citation is right where a field and the citation disagree.
- **The class follows the source's word, so a source's loose usage is carried over.** One entry's
  "2nd state" has a new series number and a higher price and may be a later printing.

## Competency questions

The questions are grouped by who asks them. Each number is a link that runs the question on the
live site, where the same list is on the [Queries](https://wsburroughs.link/sparql) page. Each was
run against the data on 28 November 2026 (the nine that use ARM terms again on 29 November, after
the move to ARM 1.0, when C6 and C7 were added), and the last column records what came back then; a link
answers from the data as it is now. The queries follow the tables. They are kept in one file,
`web/src/questions.json`, which the Queries page lists, and `tests/test_docs.py` checks that this
document says the same and runs every one of them, so a question that stops being answerable fails
the build. (The two about links to Wikidata, L3 and X2, are only checked to be well-formed there, because
the test build is made without the reconciliation decisions.)

Common prefixes (`bf:`, `arm:`, `armnote:`, `rbms:`, `wsbv:`, `prov:`, `skos:`, `dcterms:`, `wsba:`,
`wsbr:`, `wsbi:`, `wsbit:`, `wsbw:`, `wsbc:`, `wsbg:`) are supplied by the endpoint and need not be declared.

### Collector

The owner of the collection, keeping track of what is held and what is wanted.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [C1](https://wsburroughs.link/sparql?cq=C1) | Which of my copies are signed by Burroughs, and where does my note say so? | `arm:Autograph`, `bf:contribution`, `wsbv:sourceQuote` | Local | 81 copies, each with the passage that says so |
| [C2](https://wsburroughs.link/sparql?cq=C2) | Which numbered or lettered copies do I hold, and which series is each one of? | `arm:hasType`, `wsbv:copyDesignation`, `wsbv:seriesSize`, `wsbv:inSeries` | Local | 48 copies; 37 of them tied to a series |
| [C3](https://wsburroughs.link/sparql?cq=C3) | Which editions in section A of the bibliography do I not hold? | `bf:classification`, `bf:itemOf` | BIBFRAME and ARM | 168 editions |
| [C4](https://wsburroughs.link/sparql?cq=C4) | Which of my copies have no edition in the bibliography? | `bf:itemOf` | Other standard | 31 copies |
| [C5](https://wsburroughs.link/sparql?cq=C5) | Which of my copies are of a named printing or show a named state? | `wsbv:inImpression`, `wsbv:inState`, `rdf:Statement`, `wsbv:assignmentBasis` | Local | 5 copies: three in a state, two of a printing |
| [C6](https://wsburroughs.link/sparql?cq=C6) | Which first editions of the works in section A do I hold, and which do I lack? | `bf:classification`, `bf:instanceOf`, `bf:identifiedBy`, `bf:itemOf` | BIBFRAME and ARM | 85 first editions, one for each work; 76 held |
| [C7](https://wsburroughs.link/sparql?cq=C7) | Which first editions of the works in section A are missing from my collection? | `bf:classification`, `bf:instanceOf`, `bf:identifiedBy`, `bf:itemOf` | BIBFRAME and ARM | 9 first editions: the wish list |

<details>
<summary>Queries for the collector's questions</summary>

**C1.** Which of my copies are signed by Burroughs, and where does my note say so?

```sparql
SELECT ?item ?title ?quote WHERE {
  ?item a bf:Item ; dc:title ?title ; arm:markedBy ?m .
  ?m a arm:Autograph ; wsbv:sourceQuote ?quote ; bf:contribution ?c .
  ?c bf:role wsbr:signer ; bf:agent wsba:william-s-burroughs .
} ORDER BY ?title
```

**C2.** Which numbered or lettered copies do I hold, and which series is each one of?

```sparql
SELECT ?item ?designation ?size ?series WHERE {
  ?item bf:note ?n . ?n arm:hasType armnote:limitationNote ; wsbv:copyDesignation ?designation .
  OPTIONAL { ?n wsbv:seriesSize ?size }
  OPTIONAL { ?item wsbv:inSeries ?series }
} ORDER BY ?item
```

**C3.** Which editions in section A of the bibliography do I not hold?

```sparql
SELECT ?edition ?title ?date WHERE {
  GRAPH wsbg:abr50 { ?edition a bf:Instance ; bf:classification wsbc:abr50-a ; rdfs:label ?title .
                     OPTIONAL { ?edition bf:originDate ?date } }
  FILTER NOT EXISTS { ?item bf:itemOf ?edition }
} ORDER BY ?date
```

**C4.** Which of my copies have no edition in the bibliography?

```sparql
SELECT ?item ?title WHERE {
  GRAPH wsbg:data { ?item a bf:Item ; dc:title ?title . FILTER NOT EXISTS { ?item bf:itemOf ?e } }
} ORDER BY ?title
```

**C5.** Which of my copies are of a named printing or show a named state?

```sparql
SELECT ?item ?what ?label ?basis WHERE {
  ?item ?p ?of . FILTER(?p IN (wsbv:inImpression, wsbv:inState))
  ?of a ?what ; rdfs:label ?label . FILTER(?what IN (wsbv:Impression, wsbv:State))
  ?why rdf:subject ?item ; rdf:object ?of ; wsbv:assignmentBasis ?basis .
} ORDER BY ?item
```

**C6.** Which first editions of the works in section A do I hold, and which do I lack?

```sparql
SELECT ?number ?title ?date ?edition ?held WHERE {
  GRAPH wsbg:abr50 {
    ?work a bf:Work ; bf:classification wsbc:abr50-a .
    ?edition bf:instanceOf ?work ; rdfs:label ?title ;
             bf:identifiedBy [ bf:source "Schottlaender v5.0" ; rdf:value ?number ] .
    FILTER REGEX(?number, "^A[0-9]+a?$")
    OPTIONAL { ?edition bf:originDate ?date }
  }
  BIND(EXISTS { ?item bf:itemOf ?edition } AS ?held)
} ORDER BY ?date ?number
```

Nothing in the data says "first edition". The bibliography letters the editions of a work in the
order they were published, so the first is the one lettered "a", or the only one where an entry
has no letters, and the query reads that from the entry number. No work in section A has an edition
dated earlier than the one this finds. A copy counts as held whichever printing of that edition it is.

**C7.** Which first editions of the works in section A are missing from my collection?

```sparql
SELECT ?number ?title ?date ?edition WHERE {
  GRAPH wsbg:abr50 {
    ?work a bf:Work ; bf:classification wsbc:abr50-a .
    ?edition bf:instanceOf ?work ; rdfs:label ?title ;
             bf:identifiedBy [ bf:source "Schottlaender v5.0" ; rdf:value ?number ] .
    FILTER REGEX(?number, "^A[0-9]+a?$")
    OPTIONAL { ?edition bf:originDate ?date }
  }
  FILTER NOT EXISTS { ?item bf:itemOf ?edition }
} ORDER BY ?date ?number
```

The wish list: C6 with only the first editions no copy names. "First" is read the same way.
The list is only as good as the links: a copy that names no edition cannot take its edition off
it. Two first editions (A82, A83) stood here while copies of them were in the collection, until
those copies were given their editions (`bibliography/copies_linked.csv`). C4 lists the copies
that still name none.

</details>

### Bibliographer

Someone studying the publication history: editions, printings and states, and how the bibliography itself changed between versions.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [B1](https://wsburroughs.link/sparql?cq=B1) | What does the bibliography tell apart within an edition, and what is the point of each? | `wsbv:subdivisionOf`, `wsbv:ordinal`, `wsbv:point` | Local | For A2a: three printings, and two “issues” the bibliography puts in quotation marks, so variants |
| [B2](https://wsburroughs.link/sparql?cq=B2) | Where does the bibliography tell states or issues apart without saying which came first? | `wsbv:State`, `wsbv:Variant`, absence of `wsbv:ordinal` | Local | 14, on 7 editions |
| [B3](https://wsburroughs.link/sparql?cq=B3) | What is entry A66b of version 4.0 called in version 5.0? | `dcterms:replaces`, `dcterms:bibliographicCitation` | Other standard | A64b, *Ghost of Chance*, with its citation |
| [B4](https://wsburroughs.link/sparql?cq=B4) | A census: which copies of a limitation series are located, and which letter does each bear? | `wsbv:inSeries`, `wsbv:designationScheme`, `wsbv:copyDesignation` | Local | 6 lettered copies, each with its letter |
| [B5](https://wsburroughs.link/sparql?cq=B5) | How many editions does the bibliography give each publisher, and how many of them are held? | `bf:provisionActivity`, `bf:agent`, `bf:itemOf` | BIBFRAME and ARM | Grove Press: 38 editions, 16 held |
| [B6](https://wsburroughs.link/sparql?cq=B6) | Which editions were printed again, and in which years? | `wsbv:Impression`, `bf:originDate` | Local | 82 editions, with the years |

<details>
<summary>Queries for the bibliographer's questions</summary>

**B1.** What does the bibliography tell apart within an edition, and what is the point of each?

```sparql
SELECT ?what ?label ?n ?date ?point WHERE {
  ?s wsbv:subdivisionOf wsbi:abr50-a2a ; a ?what ; rdfs:label ?label .
  FILTER(STRSTARTS(STR(?what), STR(wsbv:)))
  OPTIONAL { ?s wsbv:ordinal ?n } OPTIONAL { ?s bf:originDate ?date } OPTIONAL { ?s wsbv:point ?point }
} ORDER BY ?what ?n ?date
```

**B2.** Where does the bibliography tell states or issues apart without saying which came first?

```sparql
SELECT ?edition ?label ?point WHERE {
  ?s a ?what ; wsbv:subdivisionOf ?edition ; rdfs:label ?label ; wsbv:point ?point .
  FILTER(?what IN (wsbv:State, wsbv:Variant))
  FILTER NOT EXISTS { ?s wsbv:ordinal ?n }
} ORDER BY ?edition
```

**B3.** What is entry A66b of version 4.0 called in version 5.0?

```sparql
SELECT ?now ?title ?citation WHERE {
  ?now dcterms:replaces wsbi:abr40-a66b ; rdfs:label ?title ; dcterms:bibliographicCitation ?citation .
}
```

**B4.** A census: which copies of a limitation series are located, and which letter does each bear?

```sparql
SELECT ?series ?size ?item ?designation WHERE {
  ?item wsbv:inSeries ?series ; bf:note ?n .
  ?n arm:hasType armnote:limitationNote ; wsbv:copyDesignation ?designation .
  ?series wsbv:seriesSize ?size ; wsbv:designationScheme "letters" .
} ORDER BY ?series ?designation
```

**B5.** How many editions does the bibliography give each publisher, and how many of them are held?

```sparql
SELECT ?publisher (COUNT(DISTINCT ?e) AS ?editions) (COUNT(DISTINCT ?held) AS ?heldEditions) WHERE {
  GRAPH wsbg:abr50 { ?e a bf:Instance ; bf:provisionActivity/bf:agent ?p . ?p rdfs:label ?publisher }
  OPTIONAL { ?item bf:itemOf ?e . BIND(?e AS ?held) }
} GROUP BY ?publisher ORDER BY DESC(?editions) LIMIT 15
```

**B6.** Which editions were printed again, and in which years?

```sparql
SELECT ?edition ?title (GROUP_CONCAT(?year; separator=", ") AS ?years) WHERE {
  { SELECT ?edition ?year WHERE { ?p a wsbv:Impression ; wsbv:subdivisionOf ?edition ; bf:originDate ?year } ORDER BY ?year }
  ?edition rdfs:label ?title .
} GROUP BY ?edition ?title ORDER BY ?edition
```

</details>

### Cataloguer

A rare-books cataloguer or special-collections librarian describing copies: provenance, inscriptions and authority control.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [L1](https://wsburroughs.link/sparql?cq=L1) | Who owned this copy before, and on what does each claim rest? | `arm:hasItemHistory`, `arm:Event`, `bf:contribution`, `wsbv:basis` | Local | 18 claims, each with its basis and passage |
| [L2](https://wsburroughs.link/sparql?cq=L2) | Which copies are inscribed, by whom, to whom, and in what words? | `arm:Inscription`, `bf:contribution`, `bf:role` | Other standard | 19 inscriptions, one of them to two people |
| [L3](https://wsburroughs.link/sparql?cq=L3) | Which people and publishers are tied to a Library of Congress name authority record? | `skos:exactMatch` | Other standard | 61 agents |
| [L4](https://wsburroughs.link/sparql?cq=L4) | Which copies carry an RBMS provenance term, and which passage supports it? | `rdf:Statement`, `bf:genreForm`, RBMS terms | Local | 9 copies |
| [L5](https://wsburroughs.link/sparql?cq=L5) | Which copies are in the housing the publisher issued? | `wsbv:asIssued`, `arm:Enclosure`, `arm:hasType` | Local | 4 copies |

<details>
<summary>Queries for the cataloguer's questions</summary>

**L1.** Who owned this copy before, and on what does each claim rest?

```sparql
SELECT DISTINCT ?item ?owner ?basis ?quote WHERE {
  ?item arm:hasItemHistory/bf:hasPart ?e .
  ?e a arm:Event ; wsbv:basis ?basis ; wsbv:sourceQuote ?quote ; bf:contribution ?c .
  ?c bf:role wsbr:former-owner ; bf:agent/rdfs:label ?owner .
} ORDER BY ?item
```

**L2.** Which copies are inscribed, by whom, to whom, and in what words?

```sparql
SELECT DISTINCT ?item ?by ?to ?text WHERE {
  ?i a arm:Inscription ; prov:wasDerivedFrom ?item .
  OPTIONAL { ?i rdf:value ?text }
  OPTIONAL { ?i bf:contribution ?a . ?a bf:role wsbr:inscriber ; bf:agent/rdfs:label ?by }
  OPTIONAL { ?i bf:contribution ?b . ?b bf:role wsbr:dedicatee ; bf:agent/rdfs:label ?to }
} ORDER BY ?item
```

**L3.** Which people and publishers are tied to a Library of Congress name authority record?

```sparql
SELECT DISTINCT ?agent ?name ?lcnaf WHERE {
  GRAPH wsbg:links { ?agent skos:exactMatch ?lcnaf . FILTER(STRSTARTS(STR(?lcnaf), "http://id.loc.gov/authorities/names/")) }
  ?agent rdfs:label ?name .
} ORDER BY ?name
```

**L4.** Which copies carry an RBMS provenance term, and which passage supports it?

```sparql
SELECT ?item ?term ?label ?quote WHERE {
  GRAPH wsbg:evidence { ?s a rdf:Statement ; rdf:subject ?item ; rdf:predicate bf:genreForm ; rdf:object ?term ;
                        rdfs:label ?label ; wsbv:sourceQuote ?quote }
} ORDER BY ?label
```

**L5.** Which copies are in the housing the publisher issued?

```sparql
SELECT ?item ?kind ?type ?quote WHERE {
  ?h wsbv:asIssued true ; a ?kind ; prov:wasDerivedFrom ?item ; wsbv:sourceQuote ?quote .
  FILTER(STRSTARTS(STR(?kind), STR(arm:)))
  OPTIONAL { ?h arm:hasType ?type }
}
```

</details>

### Bookseller

A dealer identifying a copy and describing it for sale.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [D1](https://wsburroughs.link/sparql?cq=D1) | Which copies are described in a bookseller's words, and whose? | `wsbv:DealerDescription`, `prov:wasAttributedTo` | Local | 6 dealers; James Musser most often, 8 times |
| [D2](https://wsburroughs.link/sparql?cq=D2) | What tells the first state of this edition from the second? | `wsbv:State`, `wsbv:ordinal`, `wsbv:point` | Local | A1c: a 50¢ cover price, then a new series number and 60¢ |
| [D3](https://wsburroughs.link/sparql?cq=D3) | Which signed copies of a limited issue are there, with the size of the series? | `arm:Autograph`, `arm:hasType`, `wsbv:seriesSize` | Local | 38 copies |
| [D4](https://wsburroughs.link/sparql?cq=D4) | Which facts about a copy rest on a dealer's statement, not on the collector's own observation? | `wsbv:statedBy` | Local | 19 facts in 18 rows: two signatures on one copy rest on the same passage |

<details>
<summary>Queries for the bookseller's questions</summary>

**D1.** Which copies are described in a bookseller's words, and whose?

```sparql
SELECT ?dealer (COUNT(DISTINCT ?d) AS ?descriptions) WHERE {
  ?d a wsbv:DealerDescription ; prov:wasAttributedTo/rdfs:label ?dealer .
} GROUP BY ?dealer ORDER BY DESC(?descriptions)
```

**D2.** What tells the first state of this edition from the second?

```sparql
SELECT ?n ?point ?quote WHERE {
  ?s a wsbv:State ; wsbv:subdivisionOf wsbi:abr50-a1c ; wsbv:ordinal ?n ; wsbv:point ?point ; wsbv:sourceQuote ?quote .
} ORDER BY ?n
```

**D3.** Which signed copies of a limited issue are there, with the size of the series?

```sparql
SELECT ?item ?title ?designation ?size WHERE {
  ?item dc:title ?title ; arm:markedBy ?m ; bf:note ?n .
  ?m a arm:Autograph ; bf:contribution ?c . ?c bf:role wsbr:signer ; bf:agent wsba:william-s-burroughs .
  ?n arm:hasType armnote:limitationNote ; wsbv:copyDesignation ?designation ; wsbv:seriesSize ?size .
} ORDER BY ?size
```

**D4.** Which facts about a copy rest on a dealer's statement, not on the collector's own observation?

```sparql
SELECT DISTINCT ?item ?fact ?dealer ?quote WHERE {
  ?e wsbv:statedBy ?d ; a ?fact ; prov:wasDerivedFrom ?item ; wsbv:sourceQuote ?quote . ?d rdfs:label ?dealer .
} ORDER BY ?item
```

</details>

### Scholar

A reader of Burroughs asking about translation, collaborators, places and periodicals.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [S1](https://wsburroughs.link/sparql?cq=S1) | Into which languages was Naked Lunch translated, and in how many editions? | `bf:translationOf`, `bf:language` | BIBFRAME and ARM | 21 languages; German has most editions, 9 |
| [S2](https://wsburroughs.link/sparql?cq=S2) | Who worked on the editions held, and in what role? | `bf:Contribution`, `bf:role` | BIBFRAME and ARM | 18 roles; 9 editors, 9 translators |
| [S3](https://wsburroughs.link/sparql?cq=S3) | In which places was Burroughs published in the 1960s, and how often? | `bf:provisionActivity`, `bf:place`, `bf:originDate` | BIBFRAME and ARM | New York 21, Paris 15, London 10 |
| [S4](https://wsburroughs.link/sparql?cq=S4) | Which periodicals carried Burroughs most often? | `bf:partOf` | BIBFRAME and ARM | *Crawdaddy* 31 entries, *Mayfair* 27 |
| [S5](https://wsburroughs.link/sparql?cq=S5) | Who signed copies besides Burroughs? | `arm:Autograph`, `bf:contribution` | BIBFRAME and ARM | Brion Gysin 11 copies, Allen Ginsberg 9 |
| [S6](https://wsburroughs.link/sparql?cq=S6) | Who translated Burroughs most often? | `bf:Contribution`, `bf:role` | BIBFRAME and ARM | Giulio Saponaro, 17 editions; Mary Beach, 13 |

<details>
<summary>Queries for the scholar's questions</summary>

**S1.** Into which languages was Naked Lunch translated, and in how many editions?

```sparql
SELECT ?language (COUNT(DISTINCT ?e) AS ?editions) WHERE {
  GRAPH wsbg:abr50 { ?w bf:translationOf wsbw:abr50-a2 ; bf:language/rdfs:label ?language ; bf:hasInstance ?e }
} GROUP BY ?language ORDER BY DESC(?editions) ?language
```

**S2.** Who worked on the editions held, and in what role?

```sparql
SELECT ?role (COUNT(DISTINCT ?agent) AS ?people) WHERE {
  GRAPH wsbg:data { ?c a bf:Contribution ; bf:agent ?agent ; bf:role/rdfs:label ?role }
} GROUP BY ?role ORDER BY DESC(?people)
```

**S3.** In which places was Burroughs published in the 1960s, and how often?

```sparql
SELECT ?place (COUNT(DISTINCT ?e) AS ?editions) WHERE {
  GRAPH wsbg:abr50 { ?e a bf:Instance ; bf:originDate ?date ; bf:provisionActivity/bf:place/rdfs:label ?place .
                     FILTER(?date >= "1960" && ?date < "1970") }
} GROUP BY ?place ORDER BY DESC(?editions) LIMIT 12
```

**S4.** Which periodicals carried Burroughs most often?

```sparql
SELECT ?periodical (COUNT(DISTINCT ?entry) AS ?entries) WHERE {
  GRAPH wsbg:abr50 { ?entry a bf:Work ; bf:partOf/rdfs:label ?periodical }
} GROUP BY ?periodical ORDER BY DESC(?entries) LIMIT 12
```

**S5.** Who signed copies besides Burroughs?

```sparql
SELECT ?name (COUNT(DISTINCT ?item) AS ?copies) WHERE {
  ?item arm:markedBy ?m . ?m a arm:Autograph ; bf:contribution ?c .
  ?c bf:role wsbr:signer ; bf:agent ?p . ?p rdfs:label ?name .
  FILTER(?p != wsba:william-s-burroughs)
} GROUP BY ?name ORDER BY DESC(?copies) LIMIT 12
```

**S6.** Who translated Burroughs most often?

```sparql
SELECT ?translator (COUNT(DISTINCT ?edition) AS ?editions) WHERE {
  GRAPH wsbg:abr50 { ?edition a bf:Instance ; bf:contribution ?c .
                     ?c bf:role/rdfs:label "translator" ; bf:agent/rdfs:label ?translator }
} GROUP BY ?translator ORDER BY DESC(?editions) ?translator LIMIT 15
```

</details>

### Data consumer

A developer or auditor asking where each statement came from and how far to trust it.

| | Question | Terms it needs | Vocabulary | Answer |
| --- | --- | --- | --- | --- |
| [X1](https://wsburroughs.link/sparql?cq=X1) | For every derived fact about one copy: what kind, from which passage, read by what? | `prov:wasDerivedFrom`, `prov:wasGeneratedBy`, `wsbv:sourceQuote`, `wsbv:sourceOffset` | Local | For one copy: 2 facts, one read by a rule and one by a language model |
| [X2](https://wsburroughs.link/sparql?cq=X2) | How was each link to Wikidata made, and which signals agreed? | `wsbv:Match`, `wsbv:matchRelation`, `wsbv:method` | Local | 213 exact and 218 close links |
| [X3](https://wsburroughs.link/sparql?cq=X3) | What layers does the dataset have, and how large is each? | `void:subset`, `void:triples` | Other standard | 7 layers, from 172 to 106,442 triples |
| [X4](https://wsburroughs.link/sparql?cq=X4) | How many facts about copies were read by a rule, and how many by a language model? | `prov:wasGeneratedBy` | Local | 293 by rule, 96 by a language model |
| [X5](https://wsburroughs.link/sparql?cq=X5) | Does every derived fact quote a passage that is really in its source at the stated offset? | `wsbv:sourceQuote`, `wsbv:sourceOffset`, `arm:hasType` | Local | 389 checked, none out of place |

<details>
<summary>Queries for the data consumer's questions</summary>

**X1.** For every derived fact about one copy: what kind, from which passage, read by what?

```sparql
SELECT ?fact ?kind ?quote ?offset ?by WHERE {
  ?fact prov:wasDerivedFrom wsbit:junkie-2 ; a ?kind ; wsbv:sourceQuote ?quote ; wsbv:sourceOffset ?offset ;
        prov:wasGeneratedBy ?by .
} ORDER BY ?offset
```

**X2.** How was each link to Wikidata made, and which signals agreed?

```sparql
SELECT ?relation ?method (COUNT(*) AS ?links) WHERE {
  GRAPH wsbg:links { ?m a wsbv:Match ; wsbv:matchRelation ?relation ; wsbv:method ?method ; wsbv:matchObject ?o .
                     FILTER(STRSTARTS(STR(?o), "http://www.wikidata.org/entity/")) }
} GROUP BY ?relation ?method ORDER BY ?relation DESC(?links)
```

**X3.** What layers does the dataset have, and how large is each?

```sparql
SELECT ?layer ?title ?triples WHERE {
  GRAPH wsbg:meta { <https://wsburroughs.link/> void:subset ?layer . ?layer void:triples ?triples ; dcterms:title ?title .
                    FILTER(STRSTARTS(STR(?layer), STR(wsbg:))) }
} ORDER BY DESC(?triples)
```

**X4.** How many facts about copies were read by a rule, and how many by a language model?

```sparql
SELECT ?by (COUNT(?e) AS ?facts) WHERE {
  GRAPH wsbg:evidence { ?e wsbv:sourceQuote ?q ; prov:wasGeneratedBy ?by }
} GROUP BY ?by
```

**X5.** Does every derived fact quote a passage that is really in its source at the stated offset?

```sparql
SELECT (COUNT(?e) AS ?checked) (SUM(IF(SUBSTR(?note, xsd:integer(?offset) + 1, STRLEN(?quote)) = ?quote, 0, 1)) AS ?mismatches) WHERE {
  GRAPH wsbg:evidence { ?e prov:wasDerivedFrom ?item ; wsbv:sourceQuote ?quote ; wsbv:sourceOffset ?offset }
  GRAPH wsbg:data { ?item bf:note ?n . ?n arm:hasType armnote:descriptiveNote ; rdf:value ?note }
}
```

</details>

### What the questions need

The "Vocabulary" column says what each query uses: BIBFRAME and ARM alone, another standard
vocabulary as well, or a local term. It is worked out from the query, and the test checks it.

| What the query needs | Count | Questions |
| --- | --- | --- |
| BIBFRAME and ARM only | 10 | C3, C6, C7, B5, S1, S2, S3, S4, S5, S6 |
| Another standard vocabulary, no local term | 5 | C4, B3, L2, L3, X3 |
| A local term | 18 | C1, C2, C5, B1, B2, B4, B6, L1, L4, L5, D1, D2, D3, D4, X1, X2, X4, X5 |

| Role | BIBFRAME and ARM | Other standard | Local |
| --- | --- | --- | --- |
| Scholar | 6 | 0 | 0 |
| Collector | 3 | 1 | 3 |
| Bibliographer | 1 | 1 | 4 |
| Cataloguer | 0 | 2 | 3 |
| Bookseller | 0 | 0 | 4 |
| Data consumer | 0 | 1 | 4 |

The reused vocabularies cover what was published, by whom, where and in what language, which is
all the scholar's questions ask. The local terms are needed for what tells one copy from another
and for why a statement can be trusted, which is what the bookseller and the data consumer ask.

Three finer points:

- **Of the five that need another standard vocabulary,** three need it essentially: B3 needs
  `dcterms:replaces`, L3 needs `skos:exactMatch` and X3 needs VoID. C4 and L2 use `dc:title` and
  `prov:wasDerivedFrom` for convenience and could be rewritten in BIBFRAME and ARM alone.
- **Of the eighteen that need a local term,** fourteen cannot be asked without one: which copy
  within a series (C2, B4, D3), anything within an edition (C5, B1, B2, B6, D2), a dealer's
  description and what rests on it (D1, D4), housing as issued (L5), and where a statement came
  from (X1, X2, X5). The other four are half answered by the reused vocabularies: ARM says which
  copies Burroughs signed (C1) and who owned a copy (L1), BIBFRAME carries the RBMS term on a copy
  (L4), and PROV-O says what read a fact (X4). The local terms add the passage each rests on and,
  for ownership, the basis of the claim.
- **The column describes the vocabulary a query uses, not where the data came from.** S5 (who
  else signed copies) is pure ARM, but the signature records it counts were read out of the
  collector's notes by the pipeline; the hand-written catalogue has none. C3, C6, C7, B5, S1, S3 and S4
  are answered from the rendering of the bibliography. S6 counts credits read from the bibliography's citations and notes. Of the ten, only S2 can be answered from
  `data.ttl` as it was written by hand.

### Where the answers come from

Which vocabulary a query uses and where its answer comes from are two things, and the second is
measured. `python -m publish.baseline` runs every question, as it is written, against three sets
of data, and a test fails if this table says anything else.

| Data | Answered | Questions |
| --- | --- | --- |
| The catalogue as written by hand (`data.ttl`) | 2 | C4, S2 |
| The catalogue and the bibliography as committed (`data.ttl`, `bibliography/abr50.ttl`), with no derived layer | 11 | C3, C4, C6, C7, B3, B5, S1, S2, S3, S4, S6 |
| Every layer | 33 | all |

- **The two analyses agree.** None of the eighteen questions that need a local term has an
  answer in the two source files, and eleven of the fifteen that need none do.
- **Four questions use standard vocabulary alone and still have no answer there: L2, L3, S5, X3.**
  Inscriptions (L2) and the signers of copies (S5) are in the collector's notes as prose until the
  pipeline reads them; the authority links (L3) are made by reconciliation; and the sizes of the
  layers (X3) are counted when the service loads.
- **The questions are run as written, and they are written for the whole dataset.** "Not
  answered" means that the query as asked returns nothing, not that no query could. The catalogue
  never described the editions of the bibliography, so most of what separates the first row from
  the second is what it was never meant to say. The second row is the fairer baseline for the
  model: BIBFRAME for both the catalogue and the bibliography, and nothing read from a note.
- **The bibliography in the second row is itself made by program,** from the PDF by rule and
  then reviewed (`WORKFLOWS.md`). "As committed" means with no layer derived from it, not
  written by hand. The credits S6 counts were read from its citations and are in that file.

### The same questions put to LRMoo

BIBFRAME and ARM are what this dataset reuses, so the table above is about them. Whether LRMoo
with CIDOC CRM would have answered the eighteen questions that need a local term is a separate
reading, in [LRMOO.md](LRMOO.md): from its declarations, seven are declared and eleven are declared
in part. An impression is there as an event and a reprint as a new publication; a state has no
class, and an issue is a second publication, which takes its copies off the edition.

The reading is also a test. `publish/lrmoo.py` converts what those eighteen questions read to
LRMoo and CIDOC CRM, holds every converted statement to the domain and range its property
declares, and asks each question again of the converted data, where it has to return what the
question printed below returns. The 37 copies the dataset ties to a limitation series come off
their editions there, and reach them only through the series.

### Questions the model declines to answer

A model is also defined by what it will not say. These questions are out of scope by design, and
the reason for each is one of the rules above.

| Question | Why there is no answer |
| --- | --- |
| Which of the two states of *The Coldspring News* came first? | The note lists two states and gives no order, and listing order is not recorded as one (rule 6) |
| Is the "2nd state" of the 1964 *Junkie* really a state? | The class repeats the source's word and is not re-judged (rule 5) |
| How large was the edition? | A copy's "22 of 100" is the size of a series. An edition often holds several, so nothing is promoted to the edition unless a note states an edition size |
| Is this copy unsigned? | Absence of a signature fact means the note does not say (rule 6) |
| Which text was reprinted from which periodical? | Notes such as "Reprinted from Mayfair" are logged and not yet modelled |
| What is a copy worth? | Prices and valuations are not recorded |
