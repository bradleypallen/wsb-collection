# What LRMoo can say between the edition and the copy

`ONTOLOGY.md` shows that BIBFRAME and ARM have nothing between an edition and a copy, and that
eighteen of the thirty-three competency questions need a local term for that reason or for the
evidence behind a statement. The same question has to be put to LRMoo, the IFLA Library Reference
Model as an extension of CIDOC CRM, because it is the other model a description of this kind
could have been built on. This document reads LRMoo's declarations against the same eighteen
questions.

It is a comparison on paper. No data was converted to LRMoo and no query was written in it.

## What was read, and how

- **LRMoo 1.1.1** (November 2025, the current official release), from its Classes and Properties
  Declarations: all 16 classes and 37 properties were listed, and the scope notes and examples
  were read for `F3 Manifestation`, `F5 Item`, `F30 Manifestation Creation`,
  `F32 Item Production Event`, `F33 Reproduction Event` and the properties `R7`, `R10`, `R15`,
  `R27`, `R28`, `R29`, `R30`, `R69`, `R70`, `R71` and `R78`.
  <https://cidoc-crm.org/extensions/lrmoo/html/LRMoo_v1.1.1.html>
- **CIDOC CRM 7.1.3**, the version LRMoo 1.1.1 is declared against, from its Classes and
  Properties Declarations: the scope notes of the classes and properties named below, and no
  others. <https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html>
- Both were read on 29 November 2026 by the agent. A second agent, given this document and not
  the reasoning behind it, then read the same declarations to refute each row; "Review" at the
  end says what it found and what was changed. The introduction of the LRMoo document, its
  mapping to the IFLA LRM, and CRM's section on types were not read.
- What a scope note says is given here in paraphrase. Before the paper quotes a declaration, the
  wording should be taken from the source.
- A search of LRMoo's declarations for the field's words found no class or property for an
  impression, an issue, a state or a variant in the bibliographer's sense, none for a limited
  or numbered copy, and none for an inscription or a former owner. Those last come from CIDOC
  CRM.

Two verdicts are used:

- **Declared**: LRMoo or CIDOC CRM has a class or property whose scope covers it. The value may
  still be a term from an outside vocabulary, as a technique or a genre term is.
- **In part**: some of what is asked for is declared, and the rest has no class or property of
  its own. It can only be carried by a general device: a type on something else (`E55 Type`
  through `P2 has type`), a dimension or identifier told apart by its type, or a note
  (`P3 has note`). The model has the slot and not the distinction.

There is no third verdict, because nothing is strictly without a place: `P3 has note` may be
attached to anything.

## Level by level

| In this dataset | In LRMoo and CIDOC CRM | Verdict |
| --- | --- | --- |
| Edition (a lettered entry of the bibliography, `bf:Instance`) | `F3 Manifestation`: a publication defined by its content and the form of its presentation. | Declared |
| Copy (`bf:Item`, `bf:itemOf`) | `F5 Item`, tied to its publication by `R7 exemplifies`. `R7` is many to one: a copy exemplifies exactly one publication. | Declared |
| Impression (`wsbv:Impression`, `wsbv:inImpression`) | `F32 Item Production Event`: the production of a series of items. `R27 materialized` names the publication and `R28 produced` each copy; the date is the event's time-span (`P4`). One of LRMoo's own examples is a second print run, six years after the first, of one publication. It is an event that made the copies, not a group the copies belong to. | Declared |
| A reprint or reissue published as such | A new `F3 Manifestation` made by an `F33 Reproduction Event`, which `R30 reproduced publication` ties to the earlier one. LRMoo names reprints and reissues among its products. `R30` says that one publication reproduces another, not that its copies are copies of the earlier one. | Declared |
| Issue (`wsbv:Issue`), including a limitation series (`wsbv:LimitationSeries`) | A further `F3 Manifestation`, where the copies differ in presentation: LRMoo's example is that a hardback and a paperback of the same text are two publications. Because a copy exemplifies exactly one publication, a copy of an issue so described is no longer a copy of the edition. Two publications of one text may be tied as alternatives (`R78 has alternate`), and one can be called narrower than another only as product types (`P127`, below). `R71 has part` is for a component, such as one volume of a set. Where an issue had a production of its own, that event (`F32`) groups its copies. | In part |
| State (`wsbv:State`) and variant (`wsbv:Variant`) | No class. LRMoo expects copies of one publication to differ: the scope notes of `F5 Item` and `R70 has dimension` put a difference that arose by accident in one copy, or in some of the copies, on the item and not on the publication, and `R7` speaks of defects. A difference made on purpose in the course of printing, such as a corrected page or a changed price, is not addressed: the declarations do not say whether it stays on the items or makes another publication. CIDOC CRM's own examples of `E12 Production` include the making of the seventh state of an etching, which is a state as the event that made it. A group of copies sharing a difference can otherwise be named as a type the copies have (`E55 Type`, `P2 has type`). | In part |
| "Of this edition" (`wsbv:subdivisionOf`, one relation for every level) | Three unlike paths: `R27` from a production event, `R30` from a reproduction event, and for a type only a broader type (`P127`), which holds if the publication is itself taken as an `E99 Product Type`, as LRMoo says an industrially produced publication also is. | In part |
| The point (`wsbv:point`) | A note on the type or the item (`P3 has note`). | In part |
| The number a source gives (`wsbv:ordinal`) | Impressions are events and can be ordered in time (`P4`, and the temporal relations `P173` to `P176` and `P182` to `P185`); so can the making of an issue taken as a publication. States taken as types have no order. In no case is the number itself there, except as a name. | In part |
| The source that tells the copies apart (`wsbv:establishedBy`) | For a state or variant taken as a type, `E83 Type Creation`, which `P135 created type`, was `P14 carried out by` someone and `P136 was based on` the things used as evidence; CRM's own account of it is the naming of a taxon from specimens. For an impression or an issue, the bibliography as an `E31 Document` that `P70 documents` the event or the publication. | Declared |
| The number or letter of a copy (`wsbv:copyDesignation`) | An `E42 Identifier` of the item (`P1 is identified by`), unique only within its series. Whether it is a number, a letter or a roman numeral (`wsbv:designationType`) is a type on the identifier, and a copy described as unnumbered has no identifier to put it on. | In part |
| The size of a series (`wsbv:seriesSize`) | No property for the number of copies made or issued. `R70 has dimension` is for the content and physical form that a copy of the publication has. The general `P43 has dimension` on the publication, with a dimension told apart by its type, is the slot without the distinction. | In part |
| Why a copy is tied to a series, impression or state (`wsbv:SeriesAssignment`, `rdf:Statement`, `wsbv:assignmentBasis`) | `E17 Type Assignment`, which `P41 classified` the copy, `P42 assigned` the type and was `P14 carried out by` someone; for a printing, `E13 Attribute Assignment` naming `R28` as the property asserted (`P177`). The basis is the technique of the assignment (`P32`) or the thing it used (`P16`). | Declared |
| A signature on a copy | `E37 Mark`, whose scope names signatures and sets no limit to the time of production, shown by the item (`P65`); the signing as an `E11 Modification` of the item (`P31`) carried out by the signer (`P14`). The mark is the ideal form; the ink in this copy is a feature of it (`E25`, `P56`). | Declared |
| A former owner, and the basis of the claim (`wsbv:basis`) | `P51 has former or current owner`, or an `E8 Acquisition` with `P22`, `P23` and `P24`. The basis is an `E13 Attribute Assignment` and the thing it used (`P16`): a bookplate, a dealer's statement. | Declared |
| A dealer's description, and who says a thing (`wsbv:DealerDescription`, `wsbv:statedBy`) | An `E31 Document` that `P70 documents` the copy, or a text that `P67 refers to` it; an `E13 Attribute Assignment` is `P14 carried out by` whoever asserts it. | Declared |
| Housing as issued (`wsbv:asIssued`) | A jacket is part of the item (`P46`) and a case holds it (`P198`). CRM records a part that was not there from the beginning as an `E79 Part Addition` (`P110`, `P111`), and LRMoo's examples of an item's production include printing the cover and assembling the parts. So housing made with the copy and housing added later are two declared cases, though there is no yes or no on the copy. | Declared |
| The quoted passage behind a statement (`wsbv:sourceQuote`) | The passage as a part (`P106 is composed of`) of the note taken as a text (`E33`), used by the assignment (`P16`). LRMoo's `R15 has fragment` is the same relation for a fragment of an expression. | Declared |
| Where the passage begins (`wsbv:sourceOffset`) | No property for a position within a text. Only a dimension of the passage told apart by its type (`P43`, `P90`), or a note. | In part |
| A rule or a model as the reader (`prov:wasGeneratedBy`) | The dataset attributes each reading to an activity, not to an agent, and CRM has the same: an activity with its technique (`P32`, `P33`) and the thing it used (`P16`, whose scope names software tools). An `E39 Actor` is a person or a group of people, so a program cannot be the one who carried it out; the dataset does not say that it is. | Declared |
| A link to another dataset, with its method and signals (`wsbv:Match`) | The other dataset's address as an `E42 Identifier`, given by an `E15 Identifier Assignment` with its technique. The signals are a note, and an exact match is told from a close one only by a type. | In part |

## Question by question

The eighteen questions that need a local term, in the order of `web/src/questions.json`. A test
fails if a question that needs a local term is missing here, or one that does not is listed.

| | Question | With LRMoo and CIDOC CRM | Verdict |
| --- | --- | --- | --- |
| C1 | Which of my copies are signed by Burroughs, and where does my note say so? | Signature as a mark on the item, the signing as an activity by the signer, the passage as a part of the note. | Declared |
| C2 | Which numbered or lettered copies do I hold, and which series is each one of? | The number or letter is an identifier and its kind a type; the series is a publication of its own, which takes the copy off its edition, or a type; its size is a typed dimension. | In part |
| C5 | Which of my copies are of a named printing or show a named state? | The printing is a production event that produced the copy. The state is a type. | In part |
| B1 | What does the bibliography tell apart within an edition, and what is the point of each? | Three paths in place of one, and the point as a note. | In part |
| B2 | Where does the bibliography tell states or issues apart without saying which came first? | States and variants as types, which have no order to be absent. | In part |
| B4 | A census: which copies of a limitation series are located, and which letter does each bear? | Each letter is an identifier and each holder an owner; the series is a publication of its own or a type, and its size a typed dimension. | In part |
| B6 | Which editions were printed again, and in which years? | Each printing is a production event with a time-span. Whether a "reprint" is that or a new publication has to be decided first. | Declared |
| L1 | Who owned this copy before, and on what does each claim rest? | Ownership, and an assignment that names what it used. | Declared |
| L4 | Which copies carry an RBMS provenance term, and which passage supports it? | The term is a type on the item, given by a type assignment that used the passage. | Declared |
| L5 | Which copies are in the housing the publisher issued? | The housing is part of the item or holds it; housing made with the copy and housing added later are both declared. | Declared |
| D1 | Which copies are described in a bookseller's words, and whose? | A document about the copy, and who made it. | Declared |
| D2 | What tells the first state of this edition from the second? | Two types and a note on each; "first" and "second" only as their names. | In part |
| D3 | Which signed copies of a limited issue are there, with the size of the series? | The signature is declared; the size of the series is a typed dimension. | In part |
| D4 | Which facts about a copy rest on a dealer's statement, not on the collector's own observation? | Each fact is an assignment carried out by whoever states it. | Declared |
| X1 | For every derived fact about one copy: what kind, from which passage, read by what? | Kind, passage and the technique of the reading are declared; where the passage begins is a typed dimension. | In part |
| X2 | How was each link to Wikidata made, and which signals agreed? | An identifier assignment with its technique; the signals as a note. | In part |
| X4 | How many facts about copies were read by a rule, and how many by a language model? | Each fact is an assignment, counted by its technique or by the thing it used. | Declared |
| X5 | Does every derived fact quote a passage that is really in its source at the stated offset? | The passage is declared; its position in the source is a typed dimension. | In part |

| Verdict | Count | Questions |
| --- | --- | --- |
| Declared | 8 | C1, B6, L1, L4, L5, D1, D4, X4 |
| In part | 10 | C2, C5, B1, B2, B4, D2, D3, X1, X2, X5 |

## What follows

- **LRMoo with CIDOC CRM says who says a thing, and how; BIBFRAME with ARM does not.** Six of the
  eight declared answers are of that kind: who signed, who owned and on what evidence, which
  passage supports a term, whose description, whose statement, and how a fact was read.
  `E13 Attribute Assignment` and its subclasses do what `wsbv:statedBy`, `wsbv:basis` and the
  reified statements do here. A claim that the reused vocabularies cannot attribute a statement
  is a claim about BIBFRAME and ARM, not about LRMoo.
- **Between the edition and the copy it has an event, a second publication, and a type.** An
  impression is an event, which is a better account of a printing than a group of copies and is
  an argument for changing this model. A reprint published as such is a new publication. An issue
  is a new publication too, and since a copy exemplifies exactly one publication, describing an
  issue that way takes its copies off the edition; the two can be related only as a narrower and
  a broader product type. A state or a variant has no class. LRMoo's text deals with differences
  that arise by accident and puts them on the copy or copies concerned; it does not address a
  difference made on purpose during printing.
- **Seven of the ten "in part" answers are the questions about what tells copies apart**
  (C2, C5, B1, B2, B4, D2, D3). Each turns on a state, an issue, a limitation series, a point, an
  order or the size of a series. LRMoo can carry each as a type, a typed dimension or a note, as
  BIBFRAME can carry each as a note; the terms of the field are not in it. The other three are
  the position of a quoted passage (X1, X5) and the signals behind a link (X2).
- **LRMoo makes the cataloguer decide what this dataset leaves to the source.** A note that says
  "Reprinted" becomes either a further production event of the same publication or a
  reproduction event making a new one. Rule 5 of `ONTOLOGY.md` records the word and declines
  that judgement.
- **CIDOC CRM's account of types is the nearest thing to a state.** A type is created by someone
  from the specimens examined, and a specimen can be declared a characteristic example of it
  (`E83`, `P136`, `P137`). That is the natural-history pattern, and it fits a state established
  by a bibliographer from the copies seen. It would make issue, state and variant three types
  of type, told apart by a vocabulary that does not yet exist.
- **One thing has no property in either:** the position of a quoted passage in its source.

## What this does not establish

- **It is a reading of declarations, not a use of the model.** Nobody converted a record or ran
  a query. A path that reads well in a scope note may not work in practice, and the reverse.
- **The verdicts are judgements.** "In part" covers a wide range, from a number that is a typed
  identifier to a state that is only a type, and the line between a declared property that
  takes a term and a general device that takes a type is drawn here, not by either model.
- **No one who works with LRMoo has seen it.** Both readers were language models, and several
  of the applications below are inferences from a scope note, not something a declaration says.
- **Extensions were not read.** CRMdig has classes for software and digital events, and CRMinf
  for argument and belief.
- **RDA and the IFLA LRM itself were not read,** nor the published profiles that apply LRMoo to
  rare books, if there are any. About half of LRMoo's 53 declarations were not read beyond their
  names and a search for the field's words.

## Review

On 29 November 2026 a second agent was given the first version of this document and the two
declarations, and asked to refute each row, counting anything unclear as refuted. It read the
declarations one at a time from the published pages. It checked 39 rows and found 10 refuted or
unclear in some part. The declarations behind every point that changed a verdict were then read
again (`R7`'s quantification; `E79`, `P110`, `P111`, `P198`; `P32`, `P125`; the examples of
`E12`), and each was as the reviewer said.

Unlike a reading of a note, which is dropped when it is refuted, the rows here were rewritten.
The rewritten rows have not been reviewed in their turn.

Three verdicts changed:

| | Before | After | Why |
| --- | --- | --- | --- |
| L5, and housing as issued | In part | Declared | A part added later is an `E79 Part Addition`, and a case is held by `P198`; the first version looked only at the publication's features. |
| X4, and a rule or a model as the reader | In part | Declared | The dataset attributes a reading to an activity, not an agent, and an activity's technique and the thing it used are declared (`P32`, `P33`, `P16`, `P125`). |
| X5, and where a passage begins | Not declared | In part | A typed dimension or a note can carry it, which is this document's own definition of "in part". The third verdict was dropped: with `P3 has note` on every entity, nothing is without a place. |

Other corrections made from the review:

- **A copy exemplifies exactly one publication** (`R7` is many to one). The first version did
  not say so, and it is the strongest reason an issue is only "in part": to describe it as a
  publication takes its copies off the edition. The remark that B4 and C2 would become
  "Declared" on that reading was wrong and is gone.
- **"Nothing ties an issue to its edition" was too strong.** `R78` ties two publications of one
  text, and the two can be narrower and broader product types.
- **LRMoo's text is about accidental differences.** The first version said it sends any
  difference to the single copy. It says an item or some of the items, and only of accident,
  modification or damage.
- **CIDOC CRM has a state as an event,** in an example of `E12 Production`; the first version
  missed it.
- **`E83 Type Creation` fits only what is taken as a type.** For an impression or an issue the
  source is a document that documents it.
- **"Hors commerce" is not a kind of designation in `vocab.ttl`,** and an identifier cannot
  carry "unnumbered".
- **The size of a series has a slot,** the general `P43`, which the first version did not cite.
- **`P70` has a document as its domain;** a text refers to a copy by `P67`.
- **X1 returns the offset,** which is why it is "in part"; the first version gave the wrong
  reason.
