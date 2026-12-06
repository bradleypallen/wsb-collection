# How the resource was made: agentic workflows

The catalogue in `data.ttl` was written by hand by its owner, starting in 2020. Everything else
published at [wsburroughs.link](https://wsburroughs.link) was built between 27 and 30 November 2026 by
an AI coding agent working under the owner's direction: the enrichment pipeline, the rendering of
the bibliography, the linked data service, the web interface and the deployment. This document
describes how that work was organised, the pipeline it produced, and what each application of it
yielded.

The companion document, [ONTOLOGY.md](ONTOLOGY.md), describes the model the work produced.

## Who did what

| Role | Who | What it did |
| --- | --- | --- |
| **Owner** | Bradley P. Allen | Set each task. Decided questions of terminology and judgement. Examined a physical copy where the text could not settle a question. Authorised every commit, merge and deployment |
| **Lead agent** | Claude, running in Claude Code | Read the code and data, wrote the pipeline and its tests, prepared batches and instructions for other agents, applied their results, opened pull requests and ran deployments |
| **Reader agents** | Separate instances started by the lead agent | Given printed text and instructions and nothing else, read a batch and wrote one JSON object per record |
| **Reviewer agents** | Separate instances that had not made the proposals | Given a proposal and the printed text, tried to refute it |
| **Fetch agents** | Separate instances with web access | Looked up published definitions and vocabularies, quoting only what a fetched page said |
| **Code** | `enrich/`, `bibliography/scripts/`, tests | Verified every proposal against the text, validated the result, and decided what was published |

The commits the agent made carry a `Co-Authored-By: Claude Fable 5.2` trailer: 39 of the 67
commits of those four days, the other 28 being the merges of pull requests.

Two things were never delegated to a model: the decision to publish a statement, which belongs to
code that checks it against the text, and the choice of a term or a judgement about a book, which
belongs to the owner.

## The pattern

Every application below is an instance of one pattern.

```mermaid
flowchart LR
    src["Source text<br/>a note or a citation"] --> rule["Rule reader<br/>a few plain forms"]
    src --> model["Model reader<br/>what the rules do not read"]
    rule --> prop["Proposals<br/>JSON Lines: value,<br/>passage, offset"]
    model --> prop
    prop --> ver{"Verifier (code)<br/>is the passage in<br/>the text, at its offset,<br/>holding the value?"}
    ver -->|"no"| rej["Dropped<br/>logged with a reason"]
    ver -->|"yes"| rev{"Reviewer agent<br/>can it be refuted<br/>from the text?"}
    rev -->|"refuted or unclear"| rej
    rev -->|"stands"| acc["Accepted"]
    owner(["Owner<br/>terms, judgement,<br/>the physical copy"]) -.-> rule
    owner -.-> acc
    acc --> rdf["RDF layer<br/>every node quotes<br/>its source"]
    rdf --> gate{"Gate<br/>SHACL, offsets,<br/>tests, smoke check"}
    gate -->|"pass"| pub["Published"]
```

What makes the pattern safe to use on a bibliography, where a plausible wrong answer is worse than
no answer:

1. **A model's output is a proposal, never data.** It is a file of JSON Lines, committed to the
   repository (`extractions/llm.jsonl`, `bibliography/review/llm.jsonl`,
   `extractions/impressions_llm.jsonl`). The code cannot regenerate these files, and says so.
2. **Code keeps only what the text bears out.** A value is kept only if it is found in the source
   at a stated offset, and what is kept is the printed span, not the model's typing of it. Numbers
   and names in a reading must be in its passage.
3. **Rules read the plain forms; a model reads the rest; both pass the same check.** A rule that
   cannot read a note leaves it alone, and the note is logged as not read.
4. **A second reading is blind.** Readers checking the rules' work were given the citation and
   nothing the rules had made of it, so agreement confirms the rule and is not an echo of it.
5. **A reviewer is asked to refute, not to approve,** and is told that a reading it finds unclear
   counts as refuted. It is not shown how a proposal was made.
6. **A refuted reading is dropped, not repaired.** Repairing it would be a new, unreviewed reading.
7. **Everything dropped or not read is written down with a reason.** Recall gaps are therefore
   visible: each stage reports what it kept, what it dropped and what it did not read.
8. **A fault found by review is fixed in the rule,** where it is a fault of the rule, so the next
   build does not repeat it.
9. **A fixed sample is read by eye afterwards** to turn agreement between machine readers into an
   estimate of accuracy.
10. **What is the owner's to decide is put to the owner** as a closed question with real examples,
    before anything is published.

## The pipeline

The workflows left behind a pipeline that needs no model to run. A build reads the committed
proposal files and review decisions and reproduces every layer.

```mermaid
flowchart TB
    subgraph hand["Written by hand"]
        data["data.ttl<br/>the catalogue"]
        vocab["vocab.ttl, shapes.ttl"]
    end
    subgraph bib["bibliography/ : built once from the two PDFs, then reviewed"]
        pdf["Anything But Routine<br/>4.0 and 5.0 (PDF)"] --> parse["parse50.py, fields.py<br/>entries and fields, by rule"]
        parse --> cross["crosswalk.py, pass2.py, finalize.py<br/>4.0 numbers to 5.0 numbers"]
        cross --> build["build_ttl.py"]
        build --> review["review.py verify, apply"]
        review --> abr["abr50.ttl"]
        readers["reader agents<br/>llm.jsonl, llm_imprints.jsonl"] -.-> review
        reviewers["reviewer agents<br/>refuted.json, reviewed.jsonl"] -.-> review
    end
    subgraph enrich["python -m enrich all"]
        e1["entities<br/>one identifier per name"] --> e2["extract<br/>facts from item notes, by rule"]
        e2 --> e3["verify<br/>passage, offset, grounding"]
        e3 --> e4["evidence"]
        e4 --> e5["bibliography<br/>the same identifiers for 5.0"]
        e5 --> e6["series<br/>limitation series"]
        e6 --> e7["impressions<br/>printings, issues, states, variants"]
        e7 --> e8["links"]
        e8 --> e9["validate<br/>SHACL, offsets, references"]
    end
    data --> e1
    abr --> e5
    llm["model readings<br/>extractions/llm.jsonl<br/>impressions_llm.jsonl"] -.-> e3
    struck["reviewers' refutations<br/>refuted.json, series_refuted.json,<br/>impressions_refuted.json"] -.-> e3
    wd[("Wikidata")] -.-> rec["reconcile<br/>a separate online run"]
    rec -.->|"matches.csv, overrides.csv"| e8
    e9 --> publish["python -m publish build, serve<br/>one named graph per layer"]
    vocab --> publish
    publish --> site["wsburroughs.link<br/>SPARQL, pages, dumps, VoID"]
```

Dotted arrows are inputs that a model, a reviewer or an online service produced once and that are
now files in the repository. Solid arrows are what a build runs. [ENRICH.md](ENRICH.md) documents
each stage and [bibliography/README.md](bibliography/README.md) the building of the bibliography.

## Applications

Each row is one use of the pattern. The figures are taken from the reports the stages write
(`REPORT.md`, `bibliography/review/report.json`, the JSON report of `python -m enrich all`).

| # | Task | Read by | Checked by | Outcome |
| --- | --- | --- | --- | --- |
| 1 | Facts about each copy from the collector's notes (signature, inscription, limitation, ownership, housing, condition) | Rules, 293; a model, 96 | Verifier dropped 1. A reviewer read all 392 survivors and refuted 3 | 389 facts on 163 of 320 items |
| 2 | Links from people, publishers and places to Wikidata | Decision rules over candidates fetched once; no model | All 94 links of the first run read against Wikidata's own description: 3 wrong, removed | 431 links today, 213 exact and 218 close |
| 3 | The bibliography's entries and fields from the PDF | Rules | Re-run from the PDFs reproduces the files row for row | 1,600 entries, 2,081 editions |
| 4 | Which 5.0 number replaced each 4.0 number | Near-identical text, 1,442; further rules, 71; reading both citations, 54 | A test fails on any link the catalogue makes and the bibliography does not | Of 4.0's 1,567 editions, 1,560 placed, 7 not in 5.0, none unresolved |
| 5 | Titles of editions, and publication statements the rules could not split | A model, 1,571 records in thirteen batches | Verifier; three reviewers tried to refute all 387 changes and refuted 16 | 286 titles changed, 1,004 confirmed; in a sample of 40 read by eye, 37 right |
| 6 | Publication statements the rules did split | Ten readers not shown the rules' answer, 1,176 records | Verifier; a reviewer tried to refute all 25 changes and refuted none | 1,147 confirmed, 23 replaced, 2 removed; in a sample of 40, all right |
| 7 | Authors in the sections arranged by author | A rule, corrected after a reading showed the fault | The removals are listed and kept | 69 authors removed that a run of dashes had carried forward wrongly |
| 8 | One identifier for each publisher, place and author in the bibliography | Rules, with a list of strings struck out after one reading of all of them | All 348 proposed Wikidata links read: 8 wrong, and two faults in the place rule corrected | 5,193 unnamed nodes became 1,056 resources |
| 9 | Limitation series from the bibliography's notes | Rules, three forms | A reviewer struck out 2 | 128 series on 101 editions; 37 copies tied |
| 10 | Impressions, issues, states and variants from the same notes | Rules, 186; a model, 12 | A reviewer tried to refute 80 and struck out 1 | 198 on 100 editions; 5 copies tied |
| 11 | Who edited, translated, introduced, illustrated, narrated or directed an edition | Rules, 473 statements; the role follows from the phrase by a fixed table, and is read by no one | Two reviewers tried to refute all 473 and refuted 3 | 558 credits on 422 editions; 245 people who were not records before |
| 12 | The people at the head of an entry, where the rules read nobody | A model, 148 headings: the opening that names people and their role, or "none" | A check that the statement opens the heading and is followed by what its role prints dropped 1; a reviewer tried to refute all 47 and refuted none | 46 kept; 50 works given their authors, editors or compilers; 54 more people |
| 13 | Moving the description of copies from ARM 0.1 to ARM 1.0 | No reader: a mapping of every ARM term in use, drafted from the 1.0 ontology, its guidelines and the Library of Congress lists, with a recommendation for each ([ARM_MIGRATION.md](ARM_MIGRATION.md)) | The owner decided nine questions. The item index was compared before and after for all 320 copies and was identical; new shapes refuse a signature with no signer and an owner with no basis | 1,544 notes retyped, some 380 statements about signers, inscribers and owners remodelled as contributions, 13 dead RBMS addresses replaced |
| 14 | Which edition a copy is a copy of, for the 43 copies that named none | No reader: each copy's title, year and note were searched against the citations, headings and notes of version 5.0 | A check that the edition's citation or heading prints the copy's year; the owner decided the two where the imprint or the printing differs | 12 copies given their edition (`bibliography/copies_linked.csv`); 31 left with none, because the bibliography does not list them; two first editions taken off the list of those not held |

### An application in detail: what the notes tell apart within an edition

Row 10 shows every part of the pattern, and was done in one session.

1. **The owner set the task:** model states, distinguishing points, order and reprints.
2. **Survey.** The lead agent listed every note in the bibliography that names a printing, a
   reprint, a state, an issue or a variant, and every copy whose own note names one.
3. **Terms.** Fetch agents were sent to published sources for the definitions of edition,
   impression, issue, state, variant and point, and to BIBFRAME and ARM for any existing term. Each
   was told to quote only what a fetched page said and to say plainly what it could not read. Two
   came back partial, and the lead agent then read the sources directly.
4. **Four questions went to the owner** before any term was added: what to call a printing; which
   of the four should have addresses; whether the class should follow the note's word or a
   definition; and how far to go with reprints. Each question showed the options applied to real
   notes.
5. **A rule reader** was written for seven plain forms, with a check that a reading's number, date
   and point are in its passage. It read 186.
6. **Twelve irregular notes** were read by the lead agent into a proposal file and passed the same
   check.
7. **A reviewer agent** was given 80 readings with the notes they came from and the rule for
   classes, and asked to refute each. It struck out one, as unclear.
8. **The layer was built, validated and tested,** the pages were checked in a browser, and the
   work went through a pull request, a candidate deployment and a smoke check before it replaced
   the live site.

What it left on the record: 25 notes that name a printing, state or variant in a form nobody read,
34 notes about text reprinted from elsewhere set aside for a later step, and nine copies whose note
names a printing or issue that the bibliography gives nothing to tie to.

### An application that went wrong, and what it changed

Limitation series were first published under a covering class, "bibliographic unit", taken from a
design proposal drafted in another session. The pattern above had no step that would catch it:
the readings were grounded, the reviewer found nothing to refute, the tests passed. The owner
caught it by asking for a definition of "unit" with an attribution. There was none outside this
project.

The term was withdrawn the same day, the addresses redirected, and two things were added to the
workflow: a standing instruction that a term of the field must be citable, and the practice of
looking up and citing a source for each term before it enters the vocabulary. The next vocabulary
change (row 10) began with the sources and with four questions to the owner.

The general point is that grounding checks whether a statement is in the text. It does not check
whether the terms the statement is made in are the right ones. That check was the owner's.

## What the owner decided

| Date | Question | Decision |
| --- | --- | --- |
| 27 Nov 2026 | Two close Wikidata matches that were wrong on sight | Removed by override; the rule left as it was |
| 28 Nov 2026 | What to do with the records made under 4.0 numbers when copies are re-pointed to 5.0 | Keep them, and link each forward to its successor |
| 28 Nov 2026 | Which groups below an edition to give addresses first | Limitation series only |
| 28 Nov 2026 | How a copy is tied to a series | By a derived statement with a record of why; `bf:itemOf` untouched |
| 28 Nov 2026 | Whether a copy noted as a state of the 1964 *Junkie* is one | Examined the copy: it is the 1973 third Ace printing |
| 28 Nov 2026 | Whether to keep the covering term "unit" | No; name the levels themselves |
| 28 Nov 2026 | What to call a printing | Impression, labelled "Impression (printing)" |
| 28 Nov 2026 | Which of impression, issue, state and variant get addresses | All four |
| 28 Nov 2026 | Which level the data asserts | The word the source uses |
| 28 Nov 2026 | How far to go with reprints | Later printings of an entry now; text reprinted from elsewhere later |
| 29 Nov 2026 | Nine questions on moving to ARM 1.0: how to say a signature, the person an inscription is to, a former owner, the type of a jacket and of a note; whether to keep two local note classes and adopt 1.0's bookplate and annotation; whether a script may edit `data.ttl`; whether to replace the dead RBMS addresses | The recommendation in each case: an autograph on the copy with its signer; dedicatee; an event per claim in the custodial history; RBMS terms; the concept; keep; adopt; yes, once; yes |
| 29 Nov 2026 | Whether two copies are copies of an edition whose citation differs from the copy's note: *Amongst Nazis* (imprint) and *Mentored by a Madman* (a second printing of 2017) | Yes to both: H3 and G74a |
| 1 Dec 2026 | Five questions on stating the terms for impression, issue, state and variant against an edition and a copy only: whether an impression is a group of copies or an event; whether an issue is an instance; whether a copy can be tied to an issue; what the terms are called together; what scope is claimed | Working answers, each open to being reopened: a group of copies; no, so a limitation series is no longer typed `bf:Instance`; yes, `wsbv:inIssue`; nothing, they are named by what they describe; modern books |

## The engineering loop around it

Each change went through the same steps, and the agent took none of the last four without being
asked:

1. a branch, with tests written beside the code;
2. `pytest`, the lint gate and the web tests locally;
3. a commit and a pull request describing what was done and what was not;
4. CI on the pull request (Python tests and lint; Node tests and build), then a merge;
5. a deployment of the new revision with no visitors, checked from the outside by
   `publish/smoke.py`;
6. promotion to live traffic only if every check passed, and the same checks run again against
   the live site.

Twenty-eight pull requests went through this loop in the four days. The repository now has more than 220
Python tests and 13 web tests, among them one that runs every competency question in
[ONTOLOGY.md](ONTOLOGY.md) as a query.

Two files carry the agent's standing instructions between sessions: `CLAUDE.md`, which records how
the repository is built and the rules a change must keep, and a short note of the owner's
correction about coined terms. An instruction of the owner's to log every run for later analysis
is why each stage writes what it kept, what it dropped and why.

## What a reader and a reviewer were told

The instructions given to the other agents are part of the method, so their substance is recorded
here. Each was a self-contained file naming an input and an output path.

A **reader** of publication statements was told, in outline:

- what a publication statement looks like in these citations, and where it sits;
- to copy characters exactly as printed, as one continuous span, and never to translate, complete
  or correct;
- how to treat square brackets, "N.p.", two cities for one publisher, and a distributor after a
  semicolon;
- what is not a publication statement (a title with a colon in it, a series, a cross-reference);
- to check its own output with a short script before finishing: every line valid, every value a
  substring of its citation, each place before its publisher and the date after;
- to reply in two or three lines with counts and the records it was unsure of.

A **reviewer** of the readings in row 10 was told:

- that it did not make the readings and its job is to refute each from the note;
- the rule the readings follow (the class follows the word the note uses), so that it judges the
  reading against the rule and not against its own view of what the thing is;
- the grounds for refusal: the note does not say such a thing exists; the class does not follow the
  rule; the number or date is not the note's; the point belongs to a different one of the things
  the note tells apart, or runs on into other text;
- what is not a ground for refusal, listed explicitly, so that differences of style are not
  refuted;
- that a reading the note leaves genuinely unclear is to be marked wrong with the reason "unclear";
- to write one verdict per record, in input order, and to check that its output parses.

Two details of these instructions are worth keeping. An example in an early reviewer brief
turned out to prejudge one of the records under review, and was replaced. And readers were asked to
check their own output by script, so that a malformed line or a value not found in its citation was
corrected at the source and not rejected later.

## What this does not establish

- **Grounding is not truth.** The checks show that a statement is in the text and that two machine
  readers agree. They do not show that the text is right or that the reading is the intended one.
- **The reviewers are models,** of the same family as the readers. They are independent in what
  they were shown, not in kind.
- **The audit by the owner is not done.** A fixed sample of 30 facts about copies was drawn
  (`audit_sample.csv`) and has not yet been marked. The samples of 40 titles and 40 publication
  statements were read by the agent, not by the owner.
- **Close matches to Wikidata are unconfirmed.** Each was read once against Wikidata's label and
  description; none was compared with an outside source.
- **The physical description of each edition was split by rule and not reviewed.**
- **The model readings were made once.** A later run of the same models may read a record
  differently; the committed files are what the published data rests on.
- **Reprints are recorded as the source words them.** Whether a "reprint" is a new impression or a
  new edition, and whether a "state" is a state, was not judged.

## Reproducing it

Everything after the readings is deterministic and needs no model or network:

```
pip install -r requirements.txt -r requirements-enrich.txt -r requirements-publish.txt
python -m enrich all            # every derived layer, from the committed readings and decisions
pytest tests/                   # includes the competency questions
python -m publish serve         # the service, on http://127.0.0.1:8000
```

To repeat a reading, `bibliography/scripts/review.py input` and `imprint-input` write the batches a
reader is given, and `imprint-review` writes a reviewer's. New readings are appended to the
proposal files and go through `verify`; nothing a model writes goes into the Turtle directly.
