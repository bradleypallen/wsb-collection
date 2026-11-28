"""Tests for the linked data service. Run from the repository root: pytest tests/test_publish.py"""
import json
from pathlib import Path

import pytest

pytest.importorskip("pyoxigraph")
pytest.importorskip("starlette")
pytest.importorskip("httpx")

from rdflib import Graph, URIRef  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from publish import store as st  # noqa: E402
from publish.app import create_app, negotiate  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ITEM = "/data/Item/naked-lunch-1"
BROWSER = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
COUNT_ITEMS = "SELECT (COUNT(?i) AS ?n) WHERE { ?i a bf:Item }"


@pytest.fixture(scope="module")
def client(out):
    """Serve the layers the pipeline wrote to the scratch directory; nothing in the repo is read
    except the thumbnails."""
    st.build(out)
    return TestClient(create_app(out, static_dir=REPO / "static"))


def turtle(response):
    return Graph().parse(data=response.text, format="turtle")


# ---- resources
def test_item_uri_resolves_to_rdf_with_its_note(client):
    r = client.get(ITEM, headers={"Accept": "text/turtle"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/turtle")
    assert r.headers["content-location"] == ITEM + ".ttl" and r.headers["vary"] == "Accept"
    g = turtle(r)
    assert (URIRef(st.BASE + ITEM), None, None) in g
    assert "Grove Press" in r.text                   # the note hangs off a blank node


def test_item_document_carries_its_evidence_and_the_way_back(client):
    r = client.get("/data/Item/a-descriptive-catalogue-of-the-2.ttl")
    assert "A presentation copy from Brion Gysin" in r.text          # a quoted source span
    assert "hasItem" in r.text                                       # the instance that holds it


def test_browser_gets_html_and_curl_gets_turtle(client):
    assert client.get(ITEM, headers={"Accept": BROWSER}).headers["content-type"].startswith("text/html")
    assert client.get(ITEM, headers={"Accept": "*/*"}).headers["content-type"].startswith("text/turtle")
    assert "Naked Lunch" in client.get(ITEM + ".html").text


@pytest.mark.parametrize("ext,media", [("nt", "application/n-triples"), ("jsonld", "application/ld+json"),
                                       ("rdf", "application/rdf+xml"), ("trig", "application/trig")])
def test_extensions_select_a_format(client, ext, media):
    r = client.get(f"{ITEM}.{ext}")
    assert r.status_code == 200 and r.headers["content-type"].startswith(media)


def test_trig_says_which_layer_each_statement_is_from(client):
    text = client.get("/data/Item/a-descriptive-catalogue-of-the-2.trig").text
    assert "wsbg:data {" in text and "wsbg:evidence {" in text


def test_unknown_resource_is_404(client):
    assert client.get("/data/Item/no-such-item").status_code == 404
    assert client.get("/nothing/here").status_code == 404


def test_class_uri_lists_its_members(client):
    g = turtle(client.get("/data/Item", headers={"Accept": "text/turtle"}))
    assert len(set(g.subjects())) == 320


def test_entity_and_vocabulary_uris_resolve(client):
    assert "Allen Ginsberg" in client.get("/data/Agent/allen-ginsberg.ttl").text
    assert "source quote" in client.get("/vocab/sourceQuote.ttl").text


def test_dataset_description_points_at_endpoint_and_dumps(client):
    for path in ("/.well-known/void", "/"):
        text = client.get(path, headers={"Accept": "text/turtle"}).text
        assert "sparqlEndpoint" in text and "dumps/all.nq" in text


# ---- SPARQL
def count(response):
    return int(response.json()["results"]["bindings"][0]["n"]["value"])


def test_select_by_get_form_post_and_direct_post(client):
    assert count(client.get("/sparql", params={"query": COUNT_ITEMS})) == 320
    assert count(client.post("/sparql", data={"query": COUNT_ITEMS})) == 320
    assert count(client.post("/sparql", content=COUNT_ITEMS,
                             headers={"Content-Type": "application/sparql-query"})) == 320


def test_result_formats_are_negotiated(client):
    r = client.get("/sparql", params={"query": COUNT_ITEMS}, headers={"Accept": "text/csv"})
    assert r.headers["content-type"].startswith("text/csv") and r.text.split() == ["n", "320"]
    r = client.get("/sparql", params={"query": "CONSTRUCT { ?s a bf:Item } WHERE { ?s a bf:Item } LIMIT 3"})
    assert r.headers["content-type"].startswith("text/turtle") and len(turtle(r)) == 3
    assert client.get("/sparql", params={"query": "ASK { ?s a bf:Item }"}).json()["boolean"] is True


def test_default_graph_is_the_union_and_layers_can_be_selected(client):
    q = "SELECT (COUNT(*) AS ?n) WHERE { %s ?s <https://wsburroughs.link/vocab/sourceQuote> ?q %s }"
    assert count(client.get("/sparql", params={"query": q % ("", "")})) > 0
    assert count(client.get("/sparql", params={"query": q % ("GRAPH wsbg:evidence {", "}")})) > 0
    assert count(client.get("/sparql", params={"query": q % ("GRAPH wsbg:data {", "}")})) == 0


def test_updates_are_refused_and_change_nothing(client):
    update = "DELETE WHERE { ?s ?p ?o }"
    before = count(client.get("/sparql", params={"query": COUNT_ITEMS}))
    assert client.post("/sparql", data={"update": update}).status_code == 403
    assert client.post("/sparql", content=update,
                       headers={"Content-Type": "application/sparql-update"}).status_code == 403
    assert client.get("/sparql", params={"query": update}).status_code == 400     # not a query
    assert count(client.get("/sparql", params={"query": COUNT_ITEMS})) == before


def test_federated_queries_are_refused(client):
    q = "SELECT * WHERE { SERVICE <http://example.org/sparql> { ?s ?p ?o } }"
    assert client.get("/sparql", params={"query": q}).status_code == 400


def test_malformed_query_is_a_client_error(client):
    assert client.get("/sparql", params={"query": "SELECT WHERE"}).status_code == 400


def test_cross_origin_requests_are_allowed(client):
    r = client.get("/sparql", params={"query": COUNT_ITEMS}, headers={"Origin": "https://example.org"})
    assert r.headers["access-control-allow-origin"] == "*"


# ---- static outputs
def test_build_writes_dumps_and_an_index_of_every_item(client, out):
    built = out / "build" / "publish"
    index = json.loads((built / "search-index.json").read_text(encoding="utf-8"))
    assert len(index) == 320 and all(r["title"] and r["path"].startswith("/data/Item/") for r in index)
    assert any(r["signed_by"] for r in index)
    assert len(Graph().parse(str(built / "dumps" / "evidence.ttl"), format="turtle")) > 0
    assert client.get("/dumps/all.nq").status_code == 200
    assert client.get("/search-index.json").json()[0]["id"].startswith(st.BASE)
    assert client.get("/graph/links", follow_redirects=False).headers["location"] == "/dumps/links.ttl"


def test_negotiate_prefers_the_highest_q_and_falls_back_to_the_default():
    offers = ["text/html", "text/turtle"]
    assert negotiate("text/turtle;q=0.5, text/html;q=0.9", offers, "text/turtle") == "text/html"
    assert negotiate(None, offers, "text/turtle") == "text/turtle"
    assert negotiate("application/pdf", offers, "text/turtle") == "text/turtle"
    assert negotiate("text/*", offers, "text/turtle") == "text/html"
