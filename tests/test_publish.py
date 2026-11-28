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
    assert r.headers["content-location"] == ITEM + ".ttl"
    # Newer Starlette releases add "Origin" for the CORS middleware; what matters is that Accept is there.
    assert "Accept" in [v.strip() for v in r.headers["vary"].split(",")]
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


# ---- the web application's shell
SHELL = ('<!doctype html><html><head><title>placeholder</title></head>'
         '<body><div id="root"></div><script type="module" src="/assets/app.js"></script></body></html>')


@pytest.fixture(scope="module")
def app_client(out, tmp_path_factory):
    """The service with a built web application present (a stand-in index.html)."""
    web = tmp_path_factory.mktemp("web")
    (web / "assets").mkdir()
    (web / "index.html").write_text(SHELL, encoding="utf-8")
    (web / "assets" / "app.js").write_text("// app", encoding="utf-8")
    return TestClient(create_app(out, static_dir=REPO / "static", web_dir=web))


def test_browser_gets_the_application_with_the_resource_inside(app_client):
    r = app_client.get(ITEM, headers={"Accept": BROWSER})
    assert r.status_code == 200 and "/assets/app.js" in r.text
    assert "<title>Naked Lunch · wsburroughs.link</title>" in r.text
    assert "Grove Press" in r.text                                   # readable before any script runs
    island = r.text.split('<script type="application/ld+json">')[1].split("</script>")[0]
    assert any(n["@id"] == st.BASE + ITEM for n in json.loads(island))


def test_application_does_not_change_what_programs_get(app_client):
    assert app_client.get(ITEM, headers={"Accept": "text/turtle"}).headers["content-type"].startswith("text/turtle")
    assert app_client.get(ITEM + ".jsonld").headers["content-type"].startswith("application/ld+json")
    assert app_client.get("/sparql", params={"query": COUNT_ITEMS}).json()["results"]["bindings"]
    assert app_client.get("/assets/app.js").text == "// app"


def test_application_routes_and_missing_resources(app_client):
    for path in ("/", "/about", "/sparql"):
        r = app_client.get(path, headers={"Accept": BROWSER})
        assert r.status_code == 200 and "/assets/app.js" in r.text
    r = app_client.get("/data/Item/no-such-item", headers={"Accept": BROWSER})
    assert r.status_code == 404 and "/assets/app.js" in r.text       # the app explains, with its navigation
    assert app_client.get("/data/Item/no-such-item", headers={"Accept": "text/turtle"}).status_code == 404


def test_json_ld_island_cannot_close_its_script_element(app_client):
    r = app_client.get("/data/Item/a-descriptive-catalogue-of-the-2", headers={"Accept": BROWSER})
    island = r.text.split('<script type="application/ld+json">')[1].split("</script>")[0]
    assert "</" not in island and json.loads(island)


def test_documents_name_the_resources_they_mention(client):
    g = turtle(client.get("/data/Instance/abr40-a2b.ttl"))
    labels = {str(o) for o in g.objects(URIRef(st.BASE + "/data/Agent/grove-press"), None)}
    assert "Grove Press" in labels


def test_agent_document_says_how_its_links_were_made(client):
    text = client.get("/data/Role/author.ttl").text
    assert "exactMatch" in text and "static role table" in text


def test_index_records_evidence_facets_for_filtering(client, out):
    index = json.loads((out / "build" / "publish" / "search-index.json").read_text(encoding="utf-8"))
    record = next(r for r in index if r["id"].endswith("/a-descriptive-catalogue-of-the-2"))
    assert {"signature", "inscription", "ownership"} <= set(record["features"])
    assert record["copy_types"] == ["presentation copy"] and record["year"] == 1973
    assert "Richard Aaron" in record["owners"]


def test_old_summary_report_address_redirects_to_the_item_list(client):
    for path in ("/item-summary-report", "/item-summary-report/"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 302 and r.headers["location"] == "/"


def test_identifier_namespace_root_leads_to_the_dataset(client):
    for path in ("/data", "/data/"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/"
    assert "sparqlEndpoint" in client.get("/data", headers={"Accept": "text/turtle"}).text


def test_home_page_counts_entities_not_blank_nodes(app_client):
    """Readable without scripts, and counting the collapsed entities (206 agents, 18 roles),
    not the 1,044 agent and 495 role nodes of data.ttl."""
    text = app_client.get("/", headers={"Accept": BROWSER}).text
    assert '<a href="/data/Item">320 items</a>' in text
    assert '<a href="/data/Role">18 roles</a>' in text
    assert "1,044" not in text and "495" not in text
    assert 'href="/dumps/all.nq"' in text and 'href="/.well-known/void"' in text


def test_german_alis_smile_copies_belong_to_their_own_edition(client):
    g = turtle(client.get("/data/Instance/abr40-a23b.ttl"))
    items = {str(o) for o in g.objects(URIRef(st.BASE + "/data/Instance/abr40-a23b"), URIRef(st.PREFIXES["bf"] + "hasItem"))}
    assert items == {st.BASE + "/data/Item/ali-s-smile-2", st.BASE + "/data/Item/ali-s-smile-3"}
    dutch = turtle(client.get("/data/Instance/abr40-a22b.ttl"))
    kept = {str(o) for o in dutch.objects(URIRef(st.BASE + "/data/Instance/abr40-a22b"), URIRef(st.PREFIXES["bf"] + "hasItem"))}
    assert kept == {st.BASE + "/data/Item/the-last-words-of-dutch-schult-3"}


def test_layer_dumps_are_served_as_turtle(client):
    assert client.get("/dumps/evidence.ttl").headers["content-type"].startswith("text/turtle")
    assert client.get("/dumps/all.nq").headers["content-type"].startswith("application/n-quads")
    assert client.get("/dumps/all.trig").headers["content-type"].startswith("application/trig")
