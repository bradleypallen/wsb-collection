# What LRMoo can say between the edition and the copy

`ONTOLOGY.md` shows that BIBFRAME and ARM have nothing between an edition and a copy, and that
eighteen of the thirty-three competency questions need a local term for that reason or for the
evidence behind a statement. The same question has to be put to LRMoo, the IFLA Library Reference
Model as an extension of CIDOC CRM, because it is the other model a description of this kind
could have been built on. This document reads LRMoo's declarations against the same eighteen
questions.

It began as a comparison on paper. The reading was then put to a test: what the eighteen
questions read was converted to the two models, and each question was written again and asked
of the converted data ("The reading as a test", below). The test changed one verdict and
corrected several rows.

## What was read, and how

- **LRMoo 1.1.1** (November 2025, the current official release), from its Classes and Properties
  Declarations: all 16 classes and 37 properties were listed, and the scope notes and examples
  were read for `F3 Manifestation`, `F5 Item`, `F30 Manifestation Creation`,
  `F32 Item Production Event`, `F33 Reproduction Event` and the properties `R7`, `R10`, `R15`,
  `R24`, `R27`, `R28`, `R29`, `R30`, `R69`, `R70`, `R71` and `R78`.
  <https://cidoc-crm.org/extensions/lrmoo/html/LRMoo_v1.1.1.html>
- **CIDOC CRM 7.1.3**, the version LRMoo 1.1.1 is declared against, from its Classes and
  Properties Declarations: the scope notes of the classes and properties named below, and no
  others. <https://cidoc-crm.org/html/cidoc_crm_v7.1.3.html> The four names that let a property
  carry a role (`PC14`, `P01`, `P02`, `P14.1`) are from its own RDFS for property classes.
- Both were read on 29 November 2026 by the agent, and a second agent then tried to refute each
  row. On 30 November the conversion was written, a third agent tried to refute its mapping
  term by term, and a fourth, given neither this document nor the earlier reviews, did the same
  for the conversion as reworked. "Review" at the end says what each found and what was changed.
  The introduction of the LRMoo document, its mapping to the IFLA LRM, and CRM's section on types
  were not read.
- **The IFLA Library Reference Model** (2017, revised December 2017), which LRMoo expresses: the
  scope notes of its manifestation and item (LRM-E4 and LRM-E5, pp. 25 to 27), read on
  30 November 2026 in a check of earlier work, together with section 3.2.3 of FRBR (1998), where
  the same passage first stood. The rest of the model was not read.
  <https://www.ifla.org/wp-content/uploads/2019/05/assets/cataloguing/frbr-lrm/ifla-lrm-august-2017_rev201712.pdf>
- What a scope note says is given here in paraphrase. Before the paper quotes a declaration, the
  wording should be taken from the source.
- A search of LRMoo's declarations for the field's words found no class or property for an
  impression, an issue, a state or a variant in the bibliographer's sense, none for a limited
  or numbered copy, and none for an inscription or a former owner. Those last come from CIDOC
  CRM.

Two verdicts are used:

- **Declared**: LRMoo or CIDOC CRM has a class or property whose scope covers it. The value may
  still be a term from an outside vocabulary, as a role or a genre term is.
- **In part**: some of what is asked for is declared, and the rest has no class or property of
  its own. It can only be carried by a general device: a type on something else (`E55 Type`
  through `P2 has type`), a dimension or a name told apart by its type, or a note
  (`P3 has note`). The model has the slot and not the distinction.

There is no third verdict, because nothing is strictly without a place: `P3 has note` may be
attached to anything.

A verdict is about what the published query asks, which is sometimes less than the question in
words (X2 names the signals behind a link and its query does not return them). It is a
judgement, and the test only limits it. A question whose rewritten query cannot
be written without `P2 has type` or `P3 has note` is not "Declared". The converse does not hold,
because the same device can be reached by other declared routes (`P177`, `P125` and `P32` are
all defined through `P2`), so each "Declared" below was also argued against by a reviewer.

## Level by level

| In this dataset | In LRMoo and CIDOC CRM | Verdict |
| --- | --- | --- |
| Edition (a lettered entry of the bibliography, `bf:Instance`) | `F3 Manifestation`: a publication defined by its content and by what the publisher adds to it, layout and cover design included. | Declared |
| Copy (`bf:Item`, `bf:itemOf`) | `F5 Item`, tied to its publication by `R7 exemplifies`. `R7` is many to one: a copy exemplifies exactly one publication. A copy with physical boundaries of its own is also an `E22 Human-Made Object`. | Declared |
| Impression (`wsbv:Impression`, `wsbv:inImpression`) | `F32 Item Production Event`: the production of a series of items. `R27 materialized` names the publication and `R28 produced` each copy; the date is the event's time-span (`P4`). One of LRMoo's own examples is a second print run, six years after the first, of one publication. It is an event that made the copies, not a group the copies belong to. | Declared |
| A reprint or reissue published as such | A new `F3 Manifestation` made by an `F33 Reproduction Event`, which `R30 reproduced publication` ties to the earlier one. LRMoo names reprints and reissues among its products. `R30` says that one publication reproduces another, not that its copies are copies of the earlier one. | Declared |
| Issue (`wsbv:Issue`), including a limitation series (`wsbv:LimitationSeries`) | A further `F3 Manifestation`: LRMoo's example is that a hardback and a paperback of the same text are two publications, and the IFLA model it expresses names the issue: a change made during production gives, strictly, a new manifestation, which may be called an issue or a state. Because a copy exemplifies exactly one publication, a copy of an issue is no longer a copy of the edition. That the issue is an issue *of* that edition can be said only by calling one publication a narrower product type than the other (`P127`), which LRMoo allows for industrial products; `R78 has alternate` ties two publications of one text as alternatives, and `R71 has part` is for a component. The date of an issue is that of its `F30 Manifestation Creation`. | In part |
| State (`wsbv:State`) and variant (`wsbv:Variant`) | No class. LRMoo expects copies of one publication to differ: the scope notes of `F5 Item` and `R70 has dimension` put a difference that arose by accident in one copy, or in some of the copies, on the item and not on the publication, and `R7` speaks of defects. A difference made on purpose in the course of printing, such as a corrected page or a changed price, is not addressed in LRMoo's declarations. The IFLA model does address it, and differently: there a change during production, deliberate or not, strictly makes a new manifestation, which may be called a state or an issue, though a minor variation need not be recognised as one. On that reading a state is a second publication, as an issue is, and its copies leave the edition in the same way; and the two texts disagree about an accident of production, which IFLA's makes a new manifestation and LRMoo's leaves with the copy. CIDOC CRM's own examples of `E12 Production` include the making of the seventh state of an etching, which is a state as the event that made it. A group of copies sharing a difference can otherwise be named as a type the copies have (`E55 Type`, `P2 has type`). | In part |
| "Of this edition" (`wsbv:subdivisionOf`, one relation for every level) | Three unlike paths: `R27` from a production event, a broader term (`P127`) from an issue taken as a publication, and the same from a state taken as a type. A reprint taken as a new publication would add a fourth (`R30`). | In part |
| The point (`wsbv:point`) | A note on the type, the publication or the event (`P3 has note`). | In part |
| The number a source gives (`wsbv:ordinal`) | Impressions are events and can be ordered in time (`P4`, and the temporal relations `P173` to `P176` and `P182` to `P185`). States taken as types have no order. In no case is the number itself there, except as a name (`E41 Appellation`) told apart by a type. It is not an identifier: `E42 Identifier` is for a code that identifies a thing permanently. | In part |
| The source that tells the copies apart (`wsbv:establishedBy`) | For a state or variant taken as a type, `E83 Type Creation`, which `P135 created type`, was `P14 carried out by` someone and `P136 was based on` the things used as evidence; CRM's own account of it is the naming of a taxon from specimens. For an impression or an issue, the bibliography as an `E31 Document` that `P70 documents` the event or the publication. | Declared |
| The number or letter of a copy (`wsbv:copyDesignation`) | An `E42 Identifier` of the item (`P1 is identified by`). `E15 Identifier Assignment` is the act that allocates an identifier, which was the publisher's; a reading of the note only asserts that the copy has it. That it is the number within a limitation is a type on the identifier, and so is whether it is a number, a letter or a roman numeral (`wsbv:designationType`). A copy described as unnumbered has no identifier to put it on. | In part |
| The size of a series (`wsbv:seriesSize`) | No property for the number of copies made or issued. `R70 has dimension` is for what each copy of the publication has. The general `P43 has dimension`, with a dimension told apart by its type, is the slot without the distinction, and a count of copies is not a dimension of any one thing. | In part |
| Why a copy is tied to a series, impression or state (`wsbv:SeriesAssignment`, `rdf:Statement`, `wsbv:assignmentBasis`) | The tie is declared: `E17 Type Assignment` for a state (`P41 classified`, `P42 assigned`), and an `E13 Attribute Assignment` naming the property asserted (`P177`) for a printing (`R28`) or a series (`R7`). The ground ("stated" in the copy's note, or inferred from its date) has no property: `P32` is for a technique and `P125` for a kind of object used. It is a type on the assignment. | In part |
| A signature on a copy | The copy bears (`P56`) a feature (`E25`) that shows (`P65`) a mark (`E37 Mark`, whose scope names signatures and which is the ideal form, one for each signer). The signing is the production (`E12`, `P108`) of that feature, carried out by the signer (`P14`) in the role of signer (`P14.1`). A signature cannot be told from an inscription by class, because an inscription (`E34`) is a mark too; the role tells them apart. | Declared |
| A former owner, and the basis of the claim (`wsbv:basis`) | `P51 has former or current owner`, or an `E8 Acquisition` with `P22`, `P23` and `P24`, asserted by an `E13 Attribute Assignment` that names `P51`. The basis has no property of its own: where it is a thing (a bookplate) the assignment could name the thing it used (`P16`), but most of the dataset's grounds are not things ("personal copy", "presentation copy"), and they are a type on the assignment. | In part |
| A dealer's description, and who says a thing (`wsbv:DealerDescription`, `wsbv:statedBy`) | An `E31 Document` that `P70 documents` the copy, created (`E65`, `P94`) by whoever wrote it (`P14`), and which the copy's own note incorporates (`P165`), as a quotation. A fact given on a dealer's word is an earlier `E13 Attribute Assignment` carried out by the dealer, which influenced (`P15`) the reading. | Declared |
| Housing as issued (`wsbv:asIssued`) | A case, a box or a frame is not inside the copy, so it is not a part of it (`P46` puts the part within the whole). LRMoo's unit of holdings is a physical object made up of the item and whatever is kept with it. What the publication specifies belongs to the item, and CRM records a part added later as an `E79 Part Addition`, so the two cases can be told apart where the history is known. That the publisher issued a housing has no property: to say it was produced with the copy is a different claim, and it is a type on the housing. | In part |
| The quoted passage behind a statement (`wsbv:sourceQuote`) | The passage as a part (`P106 is composed of`) of the note taken as a text (`E33`), used by the assignment (`P16`). LRMoo's `R15 has fragment` is the same relation for a fragment of an expression. | Declared |
| Where the passage begins (`wsbv:sourceOffset`) | No property for a position within a text. Only a dimension of the passage told apart by its type (`P43`, `P90`), or a note; and the position belongs to the passage in this note, not to the words, which recur in other notes. | In part |
| A rule or a model as the reader (`prov:wasGeneratedBy`) | The dataset attributes each reading to a run, which is an activity, and each reading is part of it (`P9 consists of`). A program cannot be the actor: `E39 Actor` is a person or a group of people. CRM says every activity is carried out by some actor, and the dataset does not say who ran these. The rules themselves would be an `E29 Design or Procedure` (`P33`). | Declared |
| A link to another dataset, with its method and signals (`wsbv:Match`) | An `E13 Attribute Assignment` that names the relation it asserts (`P177`, whose scope allows a property from outside CRM, here SKOS's exact or close match) between the entity and the other dataset's, with its technique (`P32`). The signals that agreed are a note. | In part |

## Question by question

The eighteen questions that need a local term, in the order of `web/src/questions.json`. A test
fails if a question that needs a local term is missing here, or one that does not is listed, or
a verdict differs from the one recorded beside the question's rewritten query.

| | Question | With LRMoo and CIDOC CRM | Verdict |
| --- | --- | --- | --- |
| C1 | Which of my copies are signed by Burroughs, and where does my note say so? | A feature of the copy, made by the signer in the role of signer; the passage as a part of the note. | Declared |
| C2 | Which numbered or lettered copies do I hold, and which series is each one of? | The number or letter is an identifier told apart by a type, and the size a dimension told apart by a type; the series is a publication the copy exemplifies in place of its edition. | In part |
| C5 | Which of my copies are of a named printing or show a named state? | The printing is a production event that produced the copy. The state is a type, and why the copy is tied to either is a type on the assignment. | In part |
| B1 | What does the bibliography tell apart within an edition, and what is the point of each? | Three paths in place of one, and the point as a note. | In part |
| B2 | Where does the bibliography tell states or issues apart without saying which came first? | States and variants as types, which have no order to be absent. | In part |
| B4 | A census: which copies of a limitation series are located, and which letter does each bear? | The series is a publication and each copy exemplifies it; each letter is an identifier told apart by a type, the size a typed dimension, and that the series is lettered a type. | In part |
| B6 | Which editions were printed again, and in which years? | Each printing is a production event with a time-span. Whether a "reprint" is that or a new publication has to be decided first. | Declared |
| L1 | Who owned this copy before, and on what does each claim rest? | Ownership and the assignment that asserts it are declared. What the claim rests on is a type on the assignment. | In part |
| L4 | Which copies carry an RBMS provenance term, and which passage supports it? | The term is a type on the item, given by a type assignment that used the passage. | Declared |
| L5 | Which copies are in the housing the publisher issued? | The housing and the copy make up a unit of holdings. That the publisher issued it, and what kind of housing it is, are types. | In part |
| D1 | Which copies are described in a bookseller's words, and whose? | A document about the copy that the copy's note incorporates, and who made it. | Declared |
| D2 | What tells the first state of this edition from the second? | Two types and a note on each; "first" and "second" only as their names. | In part |
| D3 | Which signed copies of a limited issue are there, with the size of the series? | The signature is declared; the number of the copy and the size of the series are told apart only by a type. | In part |
| D4 | Which facts about a copy rest on a dealer's statement, not on the collector's own observation? | The dealer's statement is an assignment of the dealer's own, which influenced the reading. | Declared |
| X1 | For every derived fact about one copy: what kind, from which passage, read by what? | Kind, passage and the run the reading is part of are declared; where the passage begins is a typed dimension. | In part |
| X2 | How was each link to Wikidata made, and which signals agreed? | The relation asserted and the technique are declared, and they are what the query returns. The signals, which it does not return, would be a note. | Declared |
| X4 | How many facts about copies were read by a rule, and how many by a language model? | Each reading is part of a run, and is counted by its run. | Declared |
| X5 | Does every derived fact quote a passage that is really in its source at the stated offset? | The passage is declared; its position in the source is a typed dimension. | In part |

| Verdict | Count | Questions |
| --- | --- | --- |
| Declared | 7 | C1, B6, L4, D1, D4, X2, X4 |
| In part | 11 | C2, C5, B1, B2, B4, L1, L5, D2, D3, X1, X5 |

## The reading as a test

`python -m publish.lrmoo` does what the reading only described. `publish/lrmoo.py` converts to
LRMoo and CIDOC CRM what the eighteen questions read, for every record of the dataset, and
`publish/lrmoo_questions.json` holds each question written again for the converted data, with
its verdict and what it needed. It is not a conversion of the catalogue: titles, imprints and
contributors to editions are left where they are.

Three things are checked, and `tests/test_lrmoo.py` runs them on every build:

- **Domain and range.** Every converted statement keeps to the domain and range its property
  declares, by the superclasses each class declares. The tables are at the top of the module and
  were taken from the published declarations. An assignment must also have what its class makes
  necessary: an attribute assignment names the property it asserts (`P177`), a copy exemplifies
  one publication and was produced by one event.
- **The same answers.** Asked of the converted data, all eighteen return what the published
  question returns from the dataset. A question that names one edition, one copy or one signer
  is also asked of every other (196 editions, 320 copies, 31 signers), so that it is not right
  only for its example.
- **The verdict.** A rewritten query that uses `P2 has type` or `P3 has note` cannot be recorded
  as "Declared".

What each "in part" answer needed:

| | Device | The local term that survives as a type |
| --- | --- | --- |
| C2 | `P2` | `wsbv:copyDesignation`, `wsbv:seriesSize` |
| C5 | `P2` | `wsbv:State`, `wsbv:assignmentBasis` |
| B1 | `P2`, `P3` | `wsbv:ordinal` |
| B2 | `P2`, `P3` | `wsbv:State`, `wsbv:Variant`, `wsbv:ordinal` |
| B4 | `P2` | `wsbv:copyDesignation`, `wsbv:designationScheme`, `wsbv:seriesSize` |
| L1 | `P2` | `wsbv:basis` |
| L5 | `P2` | `wsbv:asIssued` |
| D2 | `P2`, `P3` | `wsbv:State`, `wsbv:ordinal` |
| D3 | `P2` | `wsbv:copyDesignation`, `wsbv:seriesSize` |
| X1 | `P2` | `wsbv:sourceOffset` |
| X5 | `P2` | `wsbv:sourceOffset` |

A second state and the copy that shows it, as converted (prefixes shortened, unnamed nodes in
brackets):

```turtle
wsb:State/abr50-a1c.2 a crm:E55_Type ;
    rdfs:label "Junkie (A1c): 2nd state" ;
    crm:P2_has_type wsbv:State ;
    crm:P127_has_broader_term wsb:Instance/abr50-a1c ;
    crm:P1_is_identified_by [ a crm:E41_Appellation ; crm:P2_has_type wsbv:ordinal ;
                              crm:P190_has_symbolic_content "2" ] ;
    crm:P3_has_note "(Ace Star, 41841) and .60¢ cover price" .

wsb:Item/junkie-5 a lrmoo:F5_Item, crm:E22_Human-Made_Object ;
    lrmoo:R7_exemplifies wsb:Instance/abr50-a1c ;
    crm:P2_has_type wsb:State/abr50-a1c.2 .

wsb:Evidence/junkie-5/state-1 a crm:E17_Type_Assignment ;
    crm:P41_classified wsb:Item/junkie-5 ;
    crm:P42_assigned wsb:State/abr50-a1c.2 ;
    crm:P2_has_type [ a crm:E55_Type ; crm:P2_has_type wsbv:assignmentBasis ; rdfs:label "stated" ] ;
    crm:P16_used_specific_object [ a crm:E33_Linguistic_Object ;
        crm:P190_has_symbolic_content "second state" ;
        crm:P43_has_dimension [ a crm:E54_Dimension ; crm:P2_has_type wsbv:sourceOffset ;
                                crm:P90_has_value 47 ] ] .
```

Four local terms are in it, each as a type. The note the passage is part of and the run the reading is
part of are left out.

### What the test found

- **A copy of a limitation series comes off its edition, and here are the copies.** LRMoo makes
  an issue a publication and a copy exemplifies exactly one, so the 37 copies the dataset ties to
  a series exemplify the series and no longer the edition `bf:itemOf` names. The edition is still
  reached, through the broader term between the two publications, and a test checks that every
  copy reaches the edition it had. The dataset does the opposite: it leaves `bf:itemOf` on the
  edition and adds the series beside it.
- **LRMoo has two places for "Reprinted", and the converter had to take one.** 133 of the 166
  impressions rest on a passage that says reprinted or reissued. The dataset records each as an
  impression of the entry it stands under and says that the word does not settle it. The
  converter follows the class the dataset gives, so each became a production event of the same
  publication. By LRMoo's account of a reprint each could as well be a new publication, and both
  reviewers of the conversion read its declarations as leaning that way.
- **A printing with a new cover is a new publication in LRMoo.** A publication there includes the
  publisher's cover design. Fourteen of the impressions have a point that mentions the cover, and
  on that definition they are not printings of the same publication at all. The bibliographer's
  edition and LRMoo's manifestation do not divide at the same place.
- **What a claim rests on is not declared**, which is the verdict that changed (L1). The reading
  had put it under the kind of object an assignment used. Of the eight grounds the dataset
  records, five are not objects.
- **An assignment has to say what it asserts.** One evidence node of the dataset became a
  reading, the thing read, the passage and its position, and the property asserted. The 389 facts
  about copies came to more than 8,000 statements.
- **The published D1 counted one dealer twice,** because his name is labelled in two graphs. The
  comparison showed it, and the question now counts distinct descriptions.
- **Left out because the eighteen questions do not read them:** the person an inscription is
  for (17), the date and place of a signature, the kind of designation (54), whether a series was
  issued signed (55), the note a series or impression was read from and the source that
  establishes it, and 118 terms derived from another fact. The report lists each with its count.
- **31 copies name no edition,** which LRMoo does not allow: to exemplify a publication is
  necessary to a copy.

## What follows

- **LRMoo with CIDOC CRM says who says a thing; BIBFRAME with ARM does not.** Six of the seven
  declared answers are of that kind: who signed, which passage supports a term, whose
  description, whose statement, how a fact was read, and how a link was made. `E13 Attribute Assignment` and its
  subclasses do what `wsbv:statedBy` and the reified statements do here. What a claim rests on is
  another matter: core CIDOC CRM has no property for the ground of an assertion, and
  `wsbv:basis` and `wsbv:assignmentBasis` survive only as types.
- **Between the edition and the copy it has an event, a second publication, and a type.** An
  impression is an event, which is a better account of a printing than a group of copies and is
  an argument for changing this model. (The owner's working answer of 1 December 2026 keeps the
  group in the vocabulary and the event in the mapping: `ONTOLOGY.md`, "What these terms attach
  to".) A reprint published as such is a new publication. An issue
  is a new publication too, and the conversion shows what that costs: its copies exemplify it and
  not the edition, and the two are related only as a narrower and a broader product type. A
  state or a variant has no class. LRMoo's declarations deal with differences that arise by
  accident and put them on the copy or copies concerned. The IFLA model that LRMoo expresses
  says more: any change during production, deliberate or not, strictly makes a new
  manifestation, which may be called a state or an issue. So the standard's own answer for a
  state is the one it gives for an issue, a second publication, and it has been since FRBR in
  1998. The conversion here keeps a state as a type, which both reviewers of the conversion
  upheld from LRMoo's declarations; made a publication instead, a state would take its copies
  off the edition as a limitation series does.
- **The cataloguing rules put the same levels in notes.** By default the rare-books rules make
  one record for each issue, and record impressions, states and binding variants in local notes
  on it (DCRM(B), Appendix E). That is the practice the questions here cannot be asked of.
- **Seven of the eleven "in part" answers are the questions about what tells copies apart**
  (C2, C5, B1, B2, B4, D2, D3). Each turns on a state, a limitation, a point, an order or the
  size of a series. LRMoo can carry each as a type, a typed dimension, a typed name or a note, as
  BIBFRAME can carry each as a note; the terms of the field are not in it. The other four are the
  ground of an ownership claim (L1), housing as issued (L5) and the position of a quoted passage
  (X1, X5).
- **LRMoo makes the cataloguer decide what this dataset leaves to the source.** A note that says
  "Reprinted" becomes either a further production event of the same publication or a
  reproduction event making a new one. Rule 5 of `ONTOLOGY.md` records the word and declines
  that judgement.
- **CIDOC CRM's account of types is the nearest thing to a state.** A type is created by someone
  from the specimens examined, and a specimen can be declared a characteristic example of it
  (`E83`, `P136`, `P137`). That is the natural-history pattern, and it fits a state established
  by a bibliographer from the copies seen. It would make state and variant two types of type,
  told apart by a vocabulary that does not yet exist.
- **One thing has no property in either:** the position of a quoted passage in its source. The
  W3C's Web Annotation model has one, with a quoted passage beside it, and this dataset could
  have used it in place of two local terms.
- **The terms for what is within an edition are now stated against neither family.** Since
  1 December 2026 the nineteen terms for an impression, an issue, a state and a variant, and for
  a copy's place among them, are defined against an edition and a copy only. `ONTOLOGY.md`
  ("What these terms attach to") gives one table for BIBFRAME with ARM and one for what this
  conversion writes, and `tests/test_vocab.py` holds each row of the second to the converter. An
  issue is no longer a `bf:Instance` in the published data. Here it is still a publication. That
  mapping was accepted in the review of 30 November on two grounds, LRMoo's account of a
  publication and the dataset's own typing of an issue as an instance; the second is gone, and
  the mapping has not been reviewed since. The terms also ask that a copy of an issue stay a copy
  of its edition, which this conversion does not keep for the 37 copies tied to a series.

## What this does not establish

- **One conversion, by the party making the argument.** That the rewritten questions return the
  same rows shows that the converted data carries what the questions read. It does not show that
  someone who works with LRMoo would shape the data this way, and a query written for this
  conversion would not run on another's.
- **The verdicts are judgements.** "In part" covers a wide range, from a number that is a typed
  identifier to a state that is only a type, and the line between a declared property that
  takes a term and a general device that takes a type is drawn here, not by either model. Both
  reviewers of the conversion would draw it more strictly in places: each holds some of the
  seven with a reservation (see "Review").
- **No one who works with LRMoo has seen it.** All the readers were language models.
- **Extensions were not read.** CRMdig has classes for software and digital events, and CRMinf
  for argument and belief, which is where the ground of a claim would go.
- **RDA was not read, and of the IFLA LRM only two scope notes.** A search on 30 November 2026
  found no published profile that applies LRMoo to rare books, and no model with classes for an
  issue or a state; it did not reach the essays by Tanselle and Jonsson, or the copy censuses
  and union catalogues that have models of their own. About half of LRMoo's 53 declarations were not read beyond their
  names and a search for the field's words.
- **Not everything necessary is stated.** CIDOC CRM says every activity is carried out by an
  actor. The converted readings and runs name none, because the dataset does not.

## Review

Unlike a reading of a note, which is dropped when it is refuted, the rows here were rewritten
after each review.

### The reading (29 November 2026)

A second agent was given the first version of this document and the two declarations, and asked
to refute each row, counting anything unclear as refuted. It checked 39 rows and found 10 refuted
or unclear in some part. The declarations behind every point that changed a verdict were read
again, and each was as the reviewer said. Three verdicts changed:

| | Before | After | Why |
| --- | --- | --- | --- |
| L5, and housing as issued | In part | Declared | A part added later is an `E79 Part Addition`; the first version looked only at the publication's features. |
| X4, and a rule or a model as the reader | In part | Declared | The dataset attributes a reading to an activity, not an agent, and an activity's parts and technique are declared. |
| X5, and where a passage begins | Not declared | In part | A typed dimension or a note can carry it, which is this document's own definition of "in part". The third verdict was dropped. |

It also established that a copy exemplifies exactly one publication, that LRMoo's text is about
accidental differences only, that CIDOC CRM has a state as an event in an example of `E12`, that
`E83 Type Creation` fits only what is taken as a type, and that `P70` has a document as its
domain.

### The conversion (30 November 2026)

A third agent was given the first conversion, the rewritten queries and the declarations, and
asked to refute each of sixteen mappings, the rule for verdicts and each query. It was told what
a program had already checked. It refuted six mappings in whole or in a main part, and the
declarations behind each were read again before anything was changed.

Accepted, and changed:

- **An issue or a limitation series is a publication,** by LRMoo's own account of one and by the
  dataset's own typing. The first conversion had made it a type to keep the copy on its edition.
- **A signature cannot be told from an inscription by class.** The first conversion asked for a
  mark that is not an inscription. The signer's role is the declared way.
- **A bounded copy is also a physical object,** so it bears its features (`P56`). The first
  conversion had avoided that property.
- **What a claim rests on is not a kind of object used** (`P125` is defined as an object used and
  its type). L1 changed from "Declared" to "In part".
- **An attribute assignment must name the property it asserts,** and condition, identifier and
  type have assignment classes of their own. Most of the first conversion's readings named none.
- **A close match is not an identifier of the entity.** A link is now an assignment that names
  the relation it asserts.
- **A number a source gives is a name, not an identifier.**
- **The rule for verdicts proved nothing in one direction.** It is now only a limit.
- **Two queries were right only for the edition or copy they named.** Each is now asked of every
  one.

Kept at the time against the reviewer, and changed after the next review: L5 as "Declared"
(the reviewer: issued by the publisher and produced with the copy are different claims) and D1
as written (the reviewer: nothing in the query tells a bookseller's description from any other
document about a copy with a named maker). The reviewer would also qualify D4 (nothing tells a
dealer's word from anyone else's) and L4 (a type assignment is the long form of a type), and
counted two questions declared without reservation: B6 and X4.

### The conversion as reworked (30 November 2026)

A fourth agent was given the reworked conversion, the rewritten queries and the declarations,
and not this document or the earlier reviews. It judged seventeen mappings and each verdict. It
found that twelve mappings hold, several with a reservation, and refuted five in whole or in
part. The declarations behind each were read again.

Accepted, and changed:

- **Housing is not a part of the copy, and "as issued" has no property.** A box or a frame is
  not inside the book, and LRMoo's note on `F5 Item` gives the unit of holdings for that case.
  Two reviewers in turn rejected production with the copy as a way of saying that the publisher
  issued a housing. L5 changed from "Declared" to "In part".
- **A reading does not allocate a copy's number.** It is an attribute assignment that names
  `P1`, not an `E15 Identifier Assignment`, which the previous review had suggested.
- **The note incorporates a dealer's description** (`P165`), which is what tells it from any
  other document about the copy. D1 stays "Declared", now for that reason.
- **A link made through a Wikidata item names the item** as what the assignment went by (`P15`),
  and not as a technique.
- **X2 is "Declared".** Its query returns the relation and the technique, both declared. Two
  reviewers pointed out that it was counted "in part" for something the query does not ask.
- **Two queries were tightened:** C2 no longer takes any narrower publication for a limitation
  series, and X1 gives the property asserted as the kind of a fact.

Not changed, with the reviewer's objection:

| | Kept | The reviewer's objection |
| --- | --- | --- |
| Impressions read from "Reprinted", and B6 | A production event of the same publication | LRMoo names reprints and reissues as products of a reproduction event, which makes a new publication. Four in five impressions here rest on that word. Kept because the converter follows the class the dataset gives; the objection is the finding. |
| The four dated reissues | A publication under its edition, dated by its creation | A reissue is the product of a reproduction event (`F33`), tied to the earlier publication by `R30`. `F33` is a kind of the creation used, so what is said is true and less specific. |
| An issue under its edition | A broader term between two publications as product types | Neither `F3` nor `R7` gives a hierarchy of publications, and whether `P127` may relate two of them is unclear. Kept because there is no other declared tie; it is why the level is "in part". |
| "Of 100" on a copy | A typed dimension of the copy | The size of a series is not a dimension of the copy. Kept because it is not a dimension of anything else either, and the dataset records it on the copy's own statement. |
| Why a copy is tied to a state | A type on the assignment | "Stated" and "dated" are methods and could be a technique (`P32`), as the method of a link is. The previous reviewer held the opposite. C5 is "in part" either way. |
| Who made the readings | Not stated | Every activity is carried out by an actor, and the software or the rules could be named as what the reading used. The dataset names only the run. |

The reviewer held C1 and L4 fair, and B6, D4 and X4 fair with a reservation: B6 because most of
its rows are "reprints"; D4 because `P15` is as general as a type; X4 because a rule and a model
are told apart only by which run it was.

The conversion after these changes has not been reviewed again.

### Earlier work (30 November 2026)

A search for earlier work, made for a proposal that followed from this document, corrected it on
one point. The first review had established that LRMoo's text is about accidental differences
only, and every version since said that a difference made on purpose during printing is not
addressed. That is true of LRMoo's declarations. It is not true of the IFLA model they express,
whose note on the manifestation says that a change during production, deliberate or not,
strictly makes a new manifestation, which may be called a state or an issue. The passage was
read in the model's own text and in FRBR, where it first stood. The rows on issue and on state,
and "What follows", now say so. No verdict changed: a state is "in part" whether it is a type
or a second publication that takes its copies off the edition.

What else the search found, with its sources, is in the proposal and not here: the rare-books
cataloguing rules, a working paper of 2003 on editions, issues and states, the CIDOC CRM group's
guidance on the states of prints, and the Web Annotation model.
