"""The competency questions are queries, and each must still have an answer.

They are kept in one file, web/src/questions.json. The Queries page lists them, ONTOLOGY.md
documents them, and this runs every one against the service. A design document that lists
questions the model can answer is only true while it can: a change to the model that makes one
unanswerable fails the build, and so does a document that has drifted from the file.
"""
import json
import re
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from publish import store as st
from publish.app import create_app

REPO = Path(__file__).resolve().parents[1]
CATALOGUE = json.loads((REPO / "web" / "src" / "questions.json").read_text(encoding="utf-8"))
QUESTIONS = CATALOGUE["questions"]
PRINTED = re.compile(r"^\*\*([A-Z]\d+)\.\*\* (.+?)\n\n```sparql\n(.+?)\n```", re.S | re.M)
# The test build is made without the committed Wikidata decisions (reconciliation/matches*.csv),
# so questions about those links are only checked to be well-formed here.
NEEDS_RECONCILIATION = {"L3", "X2"}


# Identifiers and graph names are data, not vocabulary; these prefixes are BIBFRAME, ARM and RDF itself.
# A role (wsbr:signer) is a record of the dataset, like an agent; armnote: and armrel: are ARM 1.0's own lists
# of note types and relators.
DATA_PREFIXES = {"wsba", "wsbi", "wsbit", "wsbw", "wsbc", "wsbg", "wsbr", "http", "https"}
BIBFRAME_AND_ARM = {"bf", "arm", "armnote", "armrel", "rdf", "rdfs", "xsd"}


def vocabulary_needed(query):
    """What a query uses beyond BIBFRAME and ARM: nothing, another standard vocabulary, or a local term."""
    used = {prefix for prefix, _ in re.findall(r"\b([a-z]+):([A-Za-z][A-Za-z0-9]*)", query)}
    used -= DATA_PREFIXES | BIBFRAME_AND_ARM
    return "Local" if "wsbv" in used else "Other standard" if used else "BIBFRAME and ARM"


@pytest.fixture(scope="module")
def client(out):
    st.build(out)
    return TestClient(create_app(out, static_dir=REPO / "static"))


def test_every_role_has_questions_and_every_question_a_role():
    ids = [q["id"] for q in QUESTIONS]
    assert len(ids) >= 30 and len(ids) == len(set(ids))
    roles = [r["name"] for r in CATALOGUE["roles"]]
    assert len(roles) == 6 and {q["role"] for q in QUESTIONS} == set(roles)
    for q in QUESTIONS:
        assert re.fullmatch(r"[A-Z]\d+", q["id"]) and q["question"].endswith("?"), q["id"]
        assert q["query"] == q["query"].strip()            # the page matches a query in the box against this


def test_the_document_says_what_the_file_says():
    text = (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    printed = {key: (question, query) for key, question, query in PRINTED.findall(text)}
    assert set(printed) == {q["id"] for q in QUESTIONS}
    for q in QUESTIONS:
        assert printed[q["id"]] == (q["question"], q["query"]), q["id"]
        # The table gives the same question, and its number runs it on the live site.
        assert f"| [{q['id']}](https://wsburroughs.link/sparql?cq={q['id']}) | {q['question']} |" in text, q["id"]
    for role in CATALOGUE["roles"]:
        assert f"### {role['name']}\n\n{role['about']}\n" in text, role["name"]


def test_the_document_says_which_vocabulary_each_question_needs():
    text = (REPO / "ONTOLOGY.md").read_text(encoding="utf-8")
    groups = {}
    for q in QUESTIONS:
        need = vocabulary_needed(q["query"])
        groups.setdefault(need, []).append(q["id"])
        row = re.search(rf"^\| \[{q['id']}\]\([^)]*\) \| .*$", text, re.M).group(0)
        assert f" | {need} | " in row, q["id"]
    # The summary names the same questions, in the order the file gives them.
    for need, lead in (("BIBFRAME and ARM", "BIBFRAME and ARM only"),
                       ("Other standard", "Another standard vocabulary, no local term"), ("Local", "A local term")):
        assert f"| {lead} | {len(groups[need])} | {', '.join(groups[need])} |" in text, need
    for role in CATALOGUE["roles"]:
        counts = [sum(1 for q in QUESTIONS if q["role"] == role["name"] and vocabulary_needed(q["query"]) == need)
                  for need in ("BIBFRAME and ARM", "Other standard", "Local")]
        assert f"| {role['name']} | {counts[0]} | {counts[1]} | {counts[2]} |" in text, role["name"]


@pytest.mark.parametrize("q", QUESTIONS, ids=[q["id"] for q in QUESTIONS])
def test_a_competency_question_has_an_answer(client, q):
    response = client.get("/sparql", params={"query": q["query"]}, headers={"Accept": "application/sparql-results+json"})
    assert response.status_code == 200, f"{q['id']}: {response.text[:300]}"
    rows = response.json()["results"]["bindings"]
    if q["id"] in NEEDS_RECONCILIATION:
        return
    assert rows, f"{q['id']} has no answer: {q['question']}"
    if q["id"] == "X5":                                    # the audit question must find nothing out of place
        assert rows[0]["mismatches"]["value"] == "0" and int(rows[0]["checked"]["value"]) > 300


def test_a_question_has_a_short_address_that_opens_the_page(client):
    # /sparql?cq=B1 carries no query, so a browser is given the page, which looks the question up.
    response = client.get("/sparql", params={"cq": "B1"}, headers={"Accept": "text/html"})
    assert response.status_code == 200 and "text/html" in response.headers["content-type"]
