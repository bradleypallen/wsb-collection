"""Tests for bibliography/scripts/contributors.py: statements of responsibility read from the
citations and notes of Anything But Routine 5.0, and what becomes of them downstream.

A credit puts a person's name on an edition under a role, so the reader is tested on the forms it
must read and, more to the point, on the ones it must leave alone; and the published file is
checked against the readings it was made from.
"""
import csv
import json
import sys
from pathlib import Path

from rdflib import BNode, Graph, Namespace, RDF, RDFS, URIRef

REPO = Path(__file__).resolve().parents[1]
BIB = REPO / "bibliography"
sys.path.insert(0, str(BIB / "scripts"))

import contributors  # noqa: E402

from enrich.common import BF, SKOS, load  # noqa: E402

DATA = "https://wsburroughs.link/data/"


def read(text):
    return [(r["roles"], [n["name"] for n in r["names"]]) for r in contributors.read_statements(text)[0]]


def not_read(text):
    return [r["reason"] for r in contributors.read_statements(text)[1]]


# ---- reading a statement
def test_a_plain_credit_gives_each_person_named_the_role_of_its_phrase():
    cite = "Naked Lunch: The Restored Text. Edited by James Grauerholz and Barry Miles. 1st ed. New York: Grove Press, [2003?]."
    assert read(cite) == [(["editor"], ["James Grauerholz", "Barry Miles"])]
    assert read("Translated by Maria Emília Ferros Moura.") == [(["translator"], ["Maria Emília Ferros Moura"])]
    assert read("Junkie. Foreword by Carl Solomon. (Ace Star, K202) New York: Ace Books, [1964].") \
        == [(["writer of foreword"], ["Carl Solomon"])]
    assert read("Naked Lunch. Read by Ray Porter. Ashland, Ore.: Blackstone Audio, 2016.") == [(["narrator"], ["Ray Porter"])]
    # A phrase may give two roles, and a citation two statements.
    assert read("Nova Express: The Restored Text. Edited and with an Introduction by Oliver Harris. New York: Grove Press, 2014.") \
        == [(["editor", "writer of introduction"], ["Oliver Harris"])]
    two = read("The Soft Machine. German translation by Carl Weissner. Illustrated by S. Clay Wilson. Bonn: Expanded Media, 1971.")
    assert two == [(["translator"], ["Carl Weissner"]), (["illustrator"], ["S. Clay Wilson"])]


def test_names_are_read_whole_with_their_initials_particles_and_accents():
    assert read("Introduction by J.G. Ballard. London: Flamingo, 1993.") == [(["writer of introduction"], ["J.G. Ballard"])]
    assert read("Preface by Oreste del Buono.") == [(["writer of preface"], ["Oreste del Buono"])]
    assert read("Edited and with prefaces by Geoffrey D. Smith & John M. Bennett. Columbus: Ohio State University Press, 2018.") \
        == [(["editor", "writer of preface"], ["Geoffrey D. Smith", "John M. Bennett"])]
    # A letter may be printed with a combining mark.
    assert read("Translated by Süha Sertabiboğlu.")[0][1] == ["Süha Sertabiboğlu"]
    assert read("Written, directed, and produced by Lars Movin and Steen Møller Rasmussen. Copenhagen, 2007.")[0] \
        == (["screenwriter", "director", "producer"], ["Lars Movin", "Steen Møller Rasmussen"])


def test_a_statement_that_says_what_was_translated_still_names_its_translator():
    assert read("French translation by Lucien Suel of “Time of the Assassins,” originally published in Crawdaddy.") \
        == [(["translator"], ["Lucien Suel"])]
    assert read("Edited by Michael Köhler, with contributions by Glen Burns, Timothy Leary, and Jürgen Ploog. Bonn, 1994.") \
        == [(["editor"], ["Michael Köhler"])]


def test_burroughs_alone_is_a_name_and_no_other_single_word_is():
    assert read("Preface by Burroughs. London: Calder, 1964.") == [(["writer of preface"], ["Burroughs"])]
    assert read("Text by Burroughs; photographs by Gatewood.") == [(["author"], ["Burroughs"])]
    assert "a name of one word" in not_read("Text by Burroughs; photographs by Gatewood.")
    # A shared surname is not completed by guessing.
    assert read("Translated by Katharina and Peter Behrens.") == []
    assert not_read("Translated by Katharina and Peter Behrens.") == ["a name of one word"]


def test_what_is_not_a_plain_credit_is_left_alone_and_says_why():
    for text, reason in (
            ("Narrated by multiple narrators.", "no name after 'by'"),
            ("Music by Patti Smith, Sonic Youth, and the Master Musicians of Jajouka led by Bachir Attar.",
             "the names run on into other words"),
            ("Translated by Mary Beach and “adapted” by Claude Pélieu.", "the names run on into other words"),
            ("Produced by Jim Pennington at Aloes Books in association with Paradigm Discs.", "the names run on into other words"),
            ("A review of The Mind Parasites by Colin Wilson, previously published in The Rat.", "a phrase with no role assigned"),
            ("Cover notes by James Grauerholz [1986]", "a phrase with no role assigned"),
            ("With The Dream of Tibet by Allen Ginsberg.", "a phrase with no role assigned")):
        assert read(text) == [], text
        assert not_read(text) == [reason], text
    # Nothing at all is made of a sentence that merely has "by" in it mid-way.
    assert read("This manuscript was later acquired by a private collector.") == []


def test_a_reading_must_stand_on_its_passage():
    text = "Naked Lunch: The Restored Text. Edited by James Grauerholz and Barry Miles. 1st ed."
    row = contributors.read_statements(text)[0][0]
    assert contributors.grounded(row, text) is None
    assert contributors.grounded(dict(row, offset=3), text) == "the statement is not in the text at its offset"
    assert contributors.grounded(dict(row, roles=["translator"]), text) == "the role is not the one the phrase gives"
    moved = dict(row, names=[dict(row["names"][0], offset=0)] + row["names"][1:])
    assert contributors.grounded(moved, text) == "a name is not in the text at its offset"
    # The role is never read by anyone: it follows from the phrase.
    assert contributors.roles_of("Edited") == ["editor"] and contributors.roles_of("Dutch translation") == ["translator"]
    assert contributors.roles_of("Cover notes") is None


def test_every_role_is_a_term_of_the_relator_list():
    with open(REPO / "reconciliation" / "roles.csv", encoding="utf-8", newline="") as f:
        roles = {r["label"]: r for r in csv.DictReader(f)}
    for role in contributors.ROLES:
        assert role in roles and len(roles[role]["relator"]) == 3, role
    # None is left as "not checked": each code was looked up at id.loc.gov or is in the ARM ontology.
    assert not [r["label"] for r in roles.values() if "not checked" in r["checked_against"]]


# ---- the readings, and the file made from them
def rows(name):
    return [json.loads(line) for line in (BIB / "review" / name).read_text(encoding="utf-8").splitlines() if line.strip()]


def test_the_committed_readings_are_what_the_reader_reads_now():
    kept, dropped, unused = contributors.read_all()
    assert [contributors.key(r) for r in kept] == [contributors.key(r) for r in rows("contributors.jsonl")]
    assert unused == [] and len(kept) > 450
    keys = [contributors.key(r) for r in kept]
    assert len(keys) == len(set(keys))                        # a refutation names exactly one reading
    refuted = json.loads((BIB / "review" / "contributors_refuted.json").read_text(encoding="utf-8"))
    assert len(refuted) == 3 and not set(refuted) & set(keys)
    assert sum(1 for r in dropped if r["reason"].startswith("struck out by a reviewer")) == 3
    # "Written by" is a film credit, and is read only among the films.
    assert all(r["id"].startswith("F") for r in kept if {"screenwriter", "filmmaker"} & set(r["roles"]))


def test_the_published_file_credits_exactly_the_people_read():
    bf, dct = Namespace("http://id.loc.gov/ontologies/bibframe/"), Namespace("http://purl.org/dc/terms/")
    g = Graph().parse(BIB / "abr50.ttl")
    expected = {}
    for r in rows("contributors.jsonl"):
        for n in r["names"]:
            for role in r["roles"]:
                expected.setdefault("abr50-" + r["id"].lower(), set()).add((n["name"], role))
    found = {}
    for edition in g.subjects(RDF.type, bf.Instance):
        if isinstance(edition, BNode):
            continue
        for c in g.objects(edition, bf.contribution):
            pair = (str(g.value(g.value(c, bf.agent), RDFS.label)), str(g.value(g.value(c, bf.role), RDFS.label)))
            found.setdefault(str(edition).rsplit("/", 1)[-1], set()).add(pair)
    assert found == expected and sum(map(len, found.values())) > 500
    # The citation that prints the credit is still there, word for word.
    a2p = URIRef(DATA + "Instance/abr50-a2p")
    assert "Edited by James Grauerholz and Barry Miles." in str(g.value(a2p, dct.bibliographicCitation))
    assert found["abr50-a2p"] == {("James Grauerholz", "editor"), ("Barry Miles", "editor")}
    # A reading a reviewer struck out is not in the file: the band, and the name the bibliography queries.
    assert not any(name in ("The Fugs", "Ravi Shankar") for name, _ in found.get("abr50-f4", set()))
    assert "abr50-d93" not in found


# ---- the people at the head of an entry
def test_a_reading_of_the_people_at_the_head_must_match_what_the_heading_prints():
    check = contributors.check_author
    head = "Maynard, Joe, and Barry Miles, comps. William S. Burroughs: A Bibliography, 1953–73."
    assert check({"statement": "Maynard, Joe, and Barry Miles", "role": "compiler"}, head) is None
    assert check({"statement": "Maynard, Joe, and Barry Miles", "role": "author"}, head) \
        == "what follows the names is not what the role prints"
    assert check({"statement": "Maynard, Joe", "role": "compiler"}, head) == "what follows the names is not what the role prints"
    assert check({"statement": "Maynard, Joseph", "role": "compiler"}, head) == "the statement is not the opening of the heading"
    assert check({"statement": "Hubbard, L. Ron", "role": "author"}, "Hubbard, L. Ron. “L. Ron Hubbard Breaks Silence”") is None
    # An initial's full stop is the one that ends the names.
    assert check({"statement": "Vale, V.", "role": "author"}, "Vale, V. Dinner at Pat’s: A Conversation") is None
    assert check({"statement": "Shoaf, Eric C.", "role": "editor"}, "Shoaf, Eric C., ed. William S. Burroughs: Time, Place, Word.") is None
    both = "Stevens, Matthew Levi and Emma Doeve, comps. and eds. Academy 23."
    assert check({"statement": "Stevens, Matthew Levi and Emma Doeve", "role": "editor and compiler"}, both) is None
    # A comma where a full stop should be leaves it doubtful where the names end.
    assert check({"statement": "Bockris, Victor", "role": "author"}, "Bockris, Victor, Conversations: William Burroughs") \
        == "what follows the names is not what the role prints"


def test_the_people_at_the_head_of_an_entry_are_on_its_work_as_printed():
    bf = Namespace("http://id.loc.gov/ontologies/bibframe/")
    g = Graph().parse(BIB / "abr50.ttl")
    kept = rows("authors.jsonl")
    with open(BIB / "abr50_entries.csv", encoding="utf-8", newline="") as f:
        heads = {r["id"]: r["heading"] for r in csv.DictReader(f)}
    assert len(kept) == 46 and all(contributors.check_author(r, heads[r["id"]]) is None for r in kept)
    assert [r["id"] for r in rows("authors_rejected.jsonl")] == ["H6"]
    read = [json.loads(line) for line in (BIB / "review" / "llm_authors.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(read) == 148 and sum(1 for r in read if "none" in r) == 101       # titles, bands, periodicals, firms

    def at_head(entry):
        work = URIRef(DATA + "Work/abr50-" + entry)
        return [(str(g.value(g.value(c, bf.agent), RDFS.label)), sorted(str(g.value(r, RDFS.label)) for r in g.objects(c, bf.role)))
                for c in g.objects(work, bf.contribution)]

    assert at_head("i6") == [("Maynard, Joe, and Barry Miles", ["compiler"])]
    assert at_head("g116") == [("Stevens, Matthew Levi and Emma Doeve", ["compiler", "editor"])]
    assert at_head("h6") == []
    for r in kept:
        assert at_head(r["id"].lower())[0][0] == r["statement"], r["id"]


def test_people_named_together_at_the_head_are_each_a_record(out):
    g = load(out / "build" / "abr50.linked.ttl")

    def at_head(entry):
        return {(str(a).rsplit("/", 1)[-1], str(r).rsplit("/", 1)[-1])
                for c in g.objects(URIRef(DATA + "Work/abr50-" + entry), BF.contribution)
                for a in g.objects(c, BF.agent) for r in g.objects(c, BF.role)}

    assert at_head("i6") == {("joe-maynard", "compiler"), ("barry-miles", "compiler")}
    assert at_head("e39") == {("william-s-burroughs", "author"), ("laurie-anderson", "author"), ("john-giorno", "author")}
    assert at_head("g116") == {("matthew-levi-stevens", "editor"), ("matthew-levi-stevens", "compiler"),
                               ("emma-doeve", "editor"), ("emma-doeve", "compiler")}
    # No statement of this kind is left as text: every one was read into names.
    with open(out / "reconciliation" / "abr50_skipped.csv", encoding="utf-8", newline="") as f:
        assert not [r for r in csv.DictReader(f) if r["kind"] == "person"]


# ---- downstream: records, roles and kinds
def test_a_contributor_is_the_same_record_the_collection_uses(out):
    g = load(out / "build" / "abr50.linked.ttl")

    def credited(edition):
        return {(str(g.value(c, BF.agent)).rsplit("/", 1)[-1], str(g.value(c, BF.role)).rsplit("/", 1)[-1])
                for c in g.objects(URIRef(DATA + "Instance/" + edition), BF.contribution)}

    assert credited("abr50-a2p") == {("james-grauerholz", "editor"), ("barry-miles", "editor")}
    # "Burroughs" in a credit is William S. Burroughs, not a second man of that name.
    assert ("william-s-burroughs", "writer-of-preface") in credited("abr50-a1e")
    # Initials printed with and without a space are one person.
    ballard = URIRef(DATA + "Agent/j-g-ballard")
    assert (ballard, RDF.type, BF.Person) in g
    assert {str(o) for o in g.objects(ballard, RDFS.label)} | {str(o) for o in g.objects(ballard, SKOS.altLabel)} \
        >= {"J.G. Ballard"}
    with open(out / "reconciliation" / "entities_abr50.csv", encoding="utf-8", newline="") as f:
        table = list(csv.DictReader(f))
    people = [r for r in table if r["kind"] == "person"]
    assert len(people) > 350 and any(r["label"] == "Maria Emília Ferros Moura" for r in people)
    # A role the collection never used is listed, so that it gets its link to the relator term.
    assert {r["label"] for r in table if r["kind"] == "role"} >= {"narrator", "director", "writer of foreword"}
    links = load(out / "links.ttl")
    assert (URIRef(DATA + "Role/narrator"), SKOS.exactMatch, URIRef("http://id.loc.gov/vocabulary/relators/nrt")) in links
    assert (URIRef(DATA + "Role/writer-of-supplementary-textual-content"), SKOS.exactMatch,
            URIRef("http://id.loc.gov/vocabulary/relators/wst")) in links


def test_an_agent_met_only_in_a_note_says_what_kind_it_is(out):
    g = load(out / "evidence.ttl")
    person, body = BF.Person, BF.Organization
    assert (URIRef(DATA + "Agent/lawrence-ferlinghetti"), RDF.type, person) in g
    assert (URIRef(DATA + "Agent/brewer-s-books"), RDF.type, body) in g
    assert (URIRef(DATA + "Agent/brewer-s-books"), RDF.type, person) not in g
    minted = set(g.subjects(URIRef("https://wsburroughs.link/vocab/mintedFrom"), None))
    assert len(minted) > 30 and all((a, RDF.type, person) in g or (a, RDF.type, body) in g for a in minted)
    # A publisher says nothing of its kind: the bibliography does not, and some are individuals.
    book = load(out / "build" / "abr50.linked.ttl")
    grove = URIRef(DATA + "Agent/grove-press")
    assert (grove, RDF.type, BF.Agent) in book and (grove, RDF.type, person) not in book and (grove, RDF.type, body) not in book
