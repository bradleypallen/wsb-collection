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
