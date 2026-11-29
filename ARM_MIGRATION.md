# Moving from ARM 0.1 to ARM 1.0: the mapping and the decisions

**Status: decided and carried out on 29 November 2026.** The owner accepted all nine
recommendations. What follows is the proposal as it was put, so "today" in it means the data
before the move; [What was done](#what-was-done) at the end says what came of it and where the
result differs from the proposal.

The dataset describes rare-materials detail with the Art and Rare Materials (ARM) extension to
BIBFRAME, version 0.1. Version 1.0 replaced it in March 2021 and 0.1 is marked deprecated. This
document sets out every ARM term the dataset uses, what 1.0 offers in its place, and a
recommendation for each. Nine decisions are the owner's; they are numbered and gathered at the end.

Sources, all read on 29 November 2026:

- the 1.0 ontology, <https://w3id.org/arm/ontology/1.0/> (105 terms);
- its vocabularies for note types and relators, under <https://w3id.org/arm/vocabularies/1.0/>;
- the *ARM 1.0 Implementation Guidelines* (PDF in the ARM repository), cited below as "Guidelines";
- the ARM changelog;
- the Library of Congress relator list and its RBMS Controlled Vocabulary (`id.loc.gov`), each term
  looked up by label.

## Why this is a remodelling and not a rename

| Change in 1.0 | What the Guidelines say | Effect here |
| --- | --- | --- |
| One namespace in place of three | The core, activity and custodial-history files of 0.1 were merged or dropped | `arm:`, `arma:` and `armc:` become one `arm:` |
| The activity model is gone | It was deprecated in favour of BIBFRAME's contribution model, which pairs an agent with a role | Every signer, inscriber, addressee and owner (about 380 statements) is remodelled |
| Note classes are gone | Subclasses of `bf:Note` were replaced by `arm:hasType` with a note-types vocabulary. `bf:noteType` was deliberately not used | 1,607 notes change shape, 529 of them in the hand-written `data.ttl` |
| Custodial events are generic | `arm:ItemHistory`, with `arm:CustodialHistory` as a subclass, groups `arm:Event`s typed by `arm:hasType` | Ownership and transfer records are remodelled |
| Enclosure subtypes are gone | An enclosure is to be typed, through `arm:hasType`, from a taxonomy such as AAT | Dust jackets and slipcases need a type from another vocabulary |
| RBMS terms are no longer hosted by ARM | 1.0 ships no RBMS files | The 13 RBMS addresses the dataset uses **return 404 today** |

The last row is a fault in the live data whatever is decided about ARM.

## What the dataset uses today

| Term (0.1) | Uses | Where |
| --- | --- | --- |
| `arm:DescriptiveNote` | 1,544 | `data.ttl` 529 (320 collector's notes, 209 binding notes); the bibliography 1,015 binding notes |
| `arm:Binding` | 1,224 | `data.ttl` 209; the bibliography 1,015 |
| `arma:SignerActivity`, with `arma:hasActivity` | 140 | evidence |
| `arm:PhysicalCondition`, `arm:hasPhysicalCondition` | 61 | evidence |
| `arm:LimitationNote` | 61 | evidence |
| `arm:Inscription`, `arm:markedBy` | 23 | evidence |
| `arma:InscriberActivity` | 20 | evidence |
| `arma:AddresseeActivity` | 17 | evidence |
| `arm:DustJacket` | 24 | evidence |
| `armc:Ownership`, `armc:OwnerActivity` | 18 | evidence |
| `armc:CustodialHistory`, `armc:hasCustodialHistory` | 16 | evidence |
| `arm:Enclosure` | 9 | evidence |
| `arm:SlipCase` | 8 | evidence |
| `arm:Frame` 3, `arm:Mount` 1, `arm:Label` 1, `arm:Marking` 1 | 6 | evidence |
| `armc:Transfer`, `armc:DealerActivity`, `armc:TransfererActivity`, `arma:ArtistActivity` | 1 or 2 each | evidence |
| RBMS terms at ARM's 0.1 addresses | 126 uses of 13 terms | evidence, on `bf:genreForm` |

## The mapping

### A. Terms that keep their name

`arm:Binding`, `arm:Enclosure`, `arm:Frame`, `arm:Mount`, `arm:Inscription`, `arm:Marking`,
`arm:PhysicalCondition`, `arm:hasPhysicalCondition`, `arm:markedBy` and `arm:CustodialHistory` all
exist in 1.0 under `https://w3id.org/arm/ontology/1.0/`.

**Recommendation:** change the namespace and nothing else. Two definitions were widened in 1.0 in
ways that fit this data better than 0.1 did: `arm:Marking` now covers a mark applied after an
object was made as well as during, and `arm:Enclosure` is any covering or container.

One term needs a second look. `arm:Label` is used once, for a bookplate ("From the Library of
Angela Carter"). 1.0 has a class for exactly that, `arm:Bookplate` (see D).

### B. Notes

| Today | In 1.0 | Recommendation |
| --- | --- | --- |
| `a bf:Note, arm:DescriptiveNote` | `a bf:Note ; arm:hasType <…/note_types/descriptiveNote>` | As 1.0 has it |
| `a bf:Note, arm:LimitationNote` | `a bf:Note ; arm:hasType <…/note_types/limitationNote>` | As 1.0 has it. The local properties on it (`wsbv:copyDesignation`, `wsbv:seriesSize` and the rest) stay; `wsbv:copyDesignation` loses its stated domain |
| `wsbv:LaidInNote`, `wsbv:DealerDescription` (local subclasses of `bf:Note`) | No term | Keep as they are for now (decision 6) |

The Guidelines' own example writes the type as a literal, "Limitation Statement". The vocabulary
1.0 publishes has a concept for it, and a concept can be queried reliably where a literal cannot,
which is the Guidelines' stated reason for not using `bf:noteType`. **Recommendation:** the concept
(decision 5).

The gap the local vocabulary records still stands: a limitation note is a string in 1.0 as in 0.1,
so "which copy is this" still needs `wsbv:copyDesignation`.

### C. Housing

| Today | In 1.0 | Recommendation |
| --- | --- | --- |
| `arm:DustJacket` (24) | Removed | `arm:Enclosure ; arm:hasType <http://id.loc.gov/vocabulary/rbmscv/cv00514>` ("Dust jackets") |
| `arm:SlipCase` (8) | Removed | `arm:Enclosure ; arm:hasType <http://id.loc.gov/vocabulary/rbmscv/cv00737>` ("Slipcases") |
| `arm:Enclosure` (9: chemises, envelopes, boxes) | Kept | Unchanged; typed only where the note's word has a term |
| `arm:Frame`, `arm:Mount` | Kept | Unchanged |

The Guidelines list three vocabularies for enclosure types: RBMS Binding Terms, AAT, and Ligatus.
**Recommendation:** the RBMS terms as the Library of Congress now publishes them, because the
dataset already uses RBMS terms for kinds of copy and they are the rare-book cataloguer's own
(decision 4).

### D. People acting on a copy

This is the largest change. In 0.1 an item `arma:hasActivity` a `SignerActivity` with an agent. In
1.0 an agent is tied to a resource by a `bf:Contribution` whose `bf:role` is a relator term.

| Today | Recommendation | Relator |
| --- | --- | --- |
| `arma:SignerActivity` on the item (140) | An `arm:Autograph` that the item is `arm:markedBy`, carrying a contribution | `relators:sgn`, signer |
| `arma:InscriberActivity` on an `arm:Inscription` (20) | A contribution on the inscription | `relators:ins`, inscriber |
| `arma:AddresseeActivity` on an `arm:Inscription` (17) | A contribution on the inscription | `relators:dte`, dedicatee (decision 2) |
| `arma:ArtistActivity` on a mark (1) | A contribution on the mark | `relators:art`, artist |
| `arm:Marking` with `wsbv:markKind` (6) | The 1.0 class where one fits: `arm:Bookplate` for a bookplate, `arm:Annotation` for a notation or correction, `arm:Autograph` for an ownership signature, `arm:Marking` for a drawing | decision 7 |

**Signatures (decision 1).** There are two ways to say "signed by Burroughs" in 1.0:

1. a contribution directly on the item with the role signer; or
2. an `arm:Autograph`, a mark on the copy, with the signer as its contributor.

**Recommendation: the second.** A signature in this data has a place on the copy ("on the title
page"), sometimes a date, and always a quoted passage. Those belong to the signature, not to the
person's relation to the book. 1.0 defines an autograph as a person's name written on a resource in
their own hand, and no longer limits it to signatures made at production, which was the reason
0.1's class could not be used. The Guidelines' marking example is of this shape. The evidence
record keeps its address; only its class and the way it names the signer change:

```turtle
# today
wsbit:junkie-2  arma:hasActivity  <…/Evidence/junkie-2/signature-1> .
<…/Evidence/junkie-2/signature-1>  a arma:SignerActivity ;
    bf:agent wsba:william-s-burroughs ;
    wsbv:sourceQuote "Signed by Burroughs, dated \"Nov. 6, 1985\"" .

# proposed
wsbit:junkie-2  arm:markedBy  <…/Evidence/junkie-2/signature-1> .
<…/Evidence/junkie-2/signature-1>  a arm:Autograph ;
    bf:contribution [ a bf:Contribution ;
        bf:agent wsba:william-s-burroughs ;
        bf:role <http://id.loc.gov/vocabulary/relators/sgn> ] ;
    wsbv:sourceQuote "Signed by Burroughs, dated \"Nov. 6, 1985\"" .
```

The Library of Congress defines a signer as someone whose signature appears with no presentation
or other statement of provenance, which is the distinction this data already draws between a
signature and an inscription.

**The person an inscription is to (decision 2).** No relator fits cleanly. "Addressee"
(`relators:rcp`) is defined for correspondence. ARM's own "recipient" is the receiver of a resource
by bequest or gift. "Dedicatee" (`relators:dte`) is the one a resource is dedicated to, and the
Library of Congress defines an inscriber as the writer of a statement of dedication or gift.
**Recommendation:** dedicatee, as the counterpart of inscriber.

### E. Provenance

| Today | In 1.0 | Recommendation |
| --- | --- | --- |
| `armc:hasCustodialHistory` | Removed | `arm:hasItemHistory` |
| `armc:CustodialHistory` | Kept, as a subclass of `arm:ItemHistory` | Namespace only |
| `armc:Ownership` with an `armc:OwnerActivity` (18) | Removed | An `arm:Event` that is part of the custodial history, with a contribution in the role `relators:fmo`, former owner. `wsbv:basis` stays on the event (decision 3) |
| `armc:Transfer` with `DealerActivity` and `TransfererActivity` (1) | Removed | An `arm:Event` with contributions in ARM 1.0's own relator terms `dealer` and `transferer` |

The Guidelines' custodial example is of this shape: events gathered under an item history, each
with contributions. They type events with `arm:hasType` and an AAT term (sale, gift). The notes
here rarely say how a copy changed hands, so **recommendation:** leave an ownership event untyped
and let `wsbv:basis` say what the claim rests on, as now.

The local gap changes. The vocabulary records that 0.1's `armc:Ownership` has no place for the kind
of evidence behind a claim. In 1.0 there is no ownership class at all, and `wsbv:basis` is still needed.

### F. Condition

`arm:PhysicalCondition` and `arm:hasPhysicalCondition` are unchanged apart from the namespace.

### G. RBMS terms for kinds of copy

The dataset marks copies with RBMS terms on `bf:genreForm`, at addresses under
`https://w3id.org/arm/core/vocabularies/`. **Those addresses no longer resolve.** The Library of
Congress publishes the RBMS Controlled Vocabulary, and every term used has an entry there:

| Used for | Uses | Dead address | Library of Congress term |
| --- | --- | --- | --- |
| Signed by the author | 55 | `rbprov36` | `rbmscv/cv00176` Authors' autographs |
| Signed | 43 | `rbprov37` | `rbmscv/cv00177` Autographs |
| Inscribed by the author | 8 | `rbprov38` | `rbmscv/cv00179` Authors' inscriptions |
| Inscribed | 11 | `rbprov40` | `rbmscv/cv00180` Inscriptions |
| Bookplate | 1 | `rbprov19` | `rbmscv/cv00138` Bookplates |
| Association copy | 1 | `rbprov21` | `rbmscv/cv00148` Association copies |
| Author's copy | 1 | `rbprov22` | `rbmscv/cv00149` Authors' copies |
| Presentation copy | 2 | `rbprov42` | `rbmscv/cv01761` Presentation copies |
| Proof | 1 | `rbpri124` | `rbmscv/cv00774` Proofs |
| Uncorrected proof | 1 | `rbpri245` | `rbmscv/cv02001` Uncorrected proofs |
| Advance copy | 1 | `rbpub22` | `rbmscv/cv00052` Advance copies |
| Review copy | 1 | `rbpub25` | `rbmscv/cv01421` Review copies |
| Made-up copy | 1 | `rbpub178` | `rbmscv/cv01337` Made-up copies |

**Recommendation:** replace all thirteen. This could be done first and on its own, since it repairs
dead links and does not depend on any other decision here (decision 9).

## What else would change

- **`data.ttl`.** The 529 descriptive notes and 209 bindings are in the hand-written file. The
  bindings need only the prefix line changed. Each note changes from `a bf:Note, arm:DescriptiveNote`
  to `a bf:Note ; arm:hasType …`. That is a mechanical edit a one-off script can make and report,
  as `repoint.py` did, but it is an edit to the file no program otherwise writes (decision 8).
- **The bibliography.** 1,015 binding notes change the same way, in `build_ttl.py`'s output shape.
- **The local vocabulary.** Two recorded "gaps" are closed or changed by 1.0: the autograph
  restriction is gone, and ownership has no class to lack a slot. `wsbv:markKind` is partly
  replaced by 1.0's own classes.
- **Queries.** 9 of the 31 competency questions use ARM terms and would be rewritten, as would the
  page queries, the SHACL shapes and `enrich/evidence.py`.
- **Documents.** ONTOLOGY.md's reuse decisions, its table of vocabularies and its known tensions.
- **What does not change.** Every address under `wsburroughs.link/data/` stays, including each
  evidence record's. Only classes and properties change.

Anyone querying the endpoint with 0.1 terms would get nothing after the change. **Recommendation:**
make the change in one release and say so in its notes, without publishing both versions side by
side: two models of the same fact would double every count.

## Decisions for the owner

All nine were decided as recommended, on 29 November 2026.

| # | Question | Recommendation |
| --- | --- | --- |
| 1 | A signature: an `arm:Autograph` on the copy with the signer as contributor, or a contribution straight on the item? | The autograph |
| 2 | The person an inscription is to: dedicatee, ARM's recipient, or the Library of Congress's addressee? | Dedicatee |
| 3 | Former owners: an event per claim within the custodial history, or contributions straight on the history? | An event per claim, untyped, keeping `wsbv:basis` |
| 4 | Types for dust jackets and slipcases: RBMS terms at the Library of Congress, or AAT? | RBMS |
| 5 | A note's type: the concept from ARM's vocabulary, or a literal as the Guidelines' example shows? | The concept |
| 6 | The two local note classes (laid-in material, a dealer's description): keep as classes, or make them typed notes with local concepts? | Keep for now |
| 7 | Marks: adopt 1.0's `Bookplate` and `Annotation` where the note's word fits? | Yes |
| 8 | May a one-off script edit `data.ttl` for the notes and the prefix? | Needed for any of this |
| 9 | Repair the thirteen dead RBMS addresses now, ahead of the rest? | Yes |

## What I am not sure of

- **Whether 1.0 is settled.** The Guidelines say each of the three sponsoring bodies will decide on
  adoption for itself, and that no commitment to development beyond 1.0 had been made as of March
  2021. I have not found a later statement either way.
- **Event types.** The Guidelines type custodial events with AAT terms. I have recommended leaving
  ownership events untyped and have not looked up AAT identifiers, so none is given here.
- **The dedicatee reading.** It is the nearest term, not an exact one.
- **Ligatus and AAT** for enclosures were not examined; the RBMS terms were.

## What was done

Carried out on 29 November 2026, as one change.

| Part | How | Result |
| --- | --- | --- |
| `data.ttl` and `bibliography/abr50.ttl` | `bibliography/scripts/arm10.py`, a one-off that edits the two files as text and reports to `bibliography/arm10_report.json` | The prefix; 529 and 1,015 descriptive notes retyped; the two 0.1 ontologies taken off the list of vocabularies the dataset says it uses. No other statement changed, and a second run changes nothing |
| The evidence layer | `enrich/evidence.py` rewritten for the 1.0 shapes; the layer is regenerated, so nothing was converted in place | 142 autographs, 19 inscriptions, 2 annotations, a bookplate and a drawing, each a mark on its copy; 198 contributions in eight roles; 19 events in 16 custodial histories; 61 limitation notes; 24 dust jackets and 8 slipcases typed with RBMS terms; 127 RBMS terms on copies |
| Roles | Seven rows added to `reconciliation/roles.csv` | signer, inscriber, dedicatee, annotator and former owner tied to Library of Congress relators; transferer and dealer to ARM's |
| Constraints | `shapes.ttl` | A contribution has one role and an agent or a name as written; a signature is on one copy and names its signer; a former owner has a basis and is in one copy's history |
| Queries | Nine competency questions, the item index, the pages for an item, an agent and the lists | The item index is the same before and after for all 320 copies |
| Tests | `tests/test_arm10.py` | No file of the dataset may name ARM 0.1 again |

Where the result differs from the proposal:

- **The role on a contribution is the dataset's own role record,** `…/data/Role/signer`, tied to
  `relators:sgn` by `skos:exactMatch` in the links layer. The example under decision 1 put the
  relator's address on the contribution. Authors and editors were already recorded this way, and
  one way is better than two.
- **A contribution has an address** under its evidence record (`…/Evidence/junkie-2/signature-1/signer`)
  and is not an unnamed node, so the page for a copy can show it.
- **Two autographs name nobody.** They are owners' signatures the note does not attribute
  ("Owner's signature"). Each says so in `wsbv:markKind`, and the shape allows only that case.
- **Four marks that 0.1 typed as inscriptions are no longer inscriptions:** two owners' signatures
  (now autographs) and two annotations. A query for inscriptions returns 19 where it returned 23.
- **A term's record on a copy keeps its address** (`…/term-rbprov36`) although the term it names
  is now `rbmscv/cv00176`. The address is an identifier, and changing it would break links for
  nothing.
- **The count of RBMS terms is 127,** not the 126 given above.

Not done, as proposed: events of ownership are untyped; the two local note classes are kept; the
0.1 terms are not published beside the 1.0 ones, so a query written with them now returns nothing.
The old Datasette site's `context.json` and `metadata.json` still name a `DescriptiveNote` table
that the converted `data.ttl` no longer produces; that site is kept only as a way back to an
earlier commit.
