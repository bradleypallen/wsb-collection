"""Tests for the linked data service. Run from the repository root: pytest tests/test_publish.py"""
import csv
import json
import re
import struct
import time
from pathlib import Path

import pytest

pytest.importorskip("pyoxigraph")
pytest.importorskip("starlette")
pytest.importorskip("httpx")

from rdflib import Graph, URIRef  # noqa: E402
from starlette.testclient import TestClient  # noqa: E402

from publish import favicon, store as st  # noqa: E402
from publish.app import create_app, negotiate  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
ITEM = "/data/Item/naked-lunch-1"
BROWSER = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
# Version 5.0 of the bibliography itself: the one edition in its layer that it does not list.
RECORD_50 = "/data/Instance/anything-but-routine-5.0"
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
    assert "itemOf" in r.text and "abr50-" in r.text                # the edition it is a copy of


def test_browser_gets_html_and_curl_gets_turtle(client):
    assert client.get(ITEM, headers={"Accept": BROWSER}).headers["content-type"].startswith("text/html")
    assert client.get(ITEM, headers={"Accept": "*/*"}).headers["content-type"].startswith("text/turtle")
    assert "Naked Lunch" in client.get(ITEM + ".html").text


def test_the_site_has_an_icon_and_every_page_links_it(client):
    """Browsers ask for /favicon.ico by name, so it has an address of its own, and both sources of HTML link it:
    the plain rendering, and web/index.html, the shell of the built application."""
    r = client.get("/favicon.ico")
    assert r.status_code == 200 and r.headers["content-type"] == "image/x-icon"
    assert struct.unpack("<HHH", r.content[:6]) == (0, 1, 3)                     # an icon file holding three images
    assert sorted(r.content[6 + 16 * i] for i in range(3)) == [16, 32, 48]       # the width of each
    touch = client.get("/static/apple-touch-icon.png")
    assert touch.status_code == 200 and touch.content[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", touch.content[16:24]) == (180, 180)
    plain = client.get(ITEM + ".html").text
    shell = (REPO / "web" / "index.html").read_text(encoding="utf-8")
    for href in ('href="/favicon.ico"', 'href="/static/apple-touch-icon.png"'):
        assert href in plain and href in shell
    assert (REPO / favicon.SOURCE).exists()                                      # what publish/favicon.py cuts it from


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


def test_every_link_the_application_writes_goes_to_a_page(app_client):
    """A link inside the application to an address it has no route for shows "Not found", whatever
    the service would answer there. Every "Anything But Routine 5.0" link did, until 5 December 2026:
    they went to /abr50, the address of the rendering, which is under neither /data nor /vocab.

    What this holds: each literal link has a route that is not the "Not found" one, and the service
    answers that address for a browser. It cannot say the page renders; web/src/App.test.tsx does."""
    src = REPO / "web" / "src"
    app = (src / "App.tsx").read_text(encoding="utf-8")
    declared = re.findall(r'<Route path="([^"]+)" element=\{<(\w+)', app)     # in the order the router tries them
    routes = [path for path, _ in declared if path != "*"]
    assert routes and dict(declared)["/abr50"] == "Bibliography" and dict(declared)["*"] == "NotFound"
    assert "NotFound" not in [page for path, page in declared if path != "*"]
    assert re.search(r"^export function Bibliography\(", (src / "pages" / "Bibliography.tsx").read_text(encoding="utf-8"), re.M)

    def has_page(path):
        return any(re.fullmatch(re.sub(r":\w+", "[^/]+", re.escape(r).replace(r"\*", ".*").replace(r"\:", ":")), path)
                   for r in routes)

    written = set()
    for file in sorted(src.rglob("*.tsx")):
        if not file.name.endswith(".test.tsx"):
            written |= set(re.findall(r'\bto="(/[^"]*)"', file.read_text(encoding="utf-8")))
    assert {"/abr50", RECORD_50} <= written and len(written) > 5
    assert [t for t in sorted(written) if not has_page(t.split("?")[0])] == []
    assert not has_page("/no-such-page") and not has_page("/abr50/more")
    # A route under /data or /vocab takes any address, so the route alone does not show there is
    # anything at the end of the link: the service must have it too.
    assert [t for t in sorted(written) if app_client.get(t, headers={"Accept": BROWSER}).status_code != 200] == []
    # The service answers the same address for a browser with the application, and for a program with data.
    r = app_client.get("/abr50", headers={"Accept": BROWSER})
    assert r.status_code == 200 and "/assets/app.js" in r.text and "Anything But Routine" in r.text
    assert "anything-but-routine-5.0" in app_client.get("/abr50", headers={"Accept": "text/turtle"}).text
    # The same holds of the bibliography's own record, where every "Anything But Routine 5.0" link now goes.
    r = app_client.get(RECORD_50, headers={"Accept": BROWSER})
    assert r.status_code == 200 and "/assets/app.js" in r.text and "Anything but Routine" in r.text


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


def copies_under(client, record):
    """The items whose edition is the one that replaced this 4.0 record."""
    rows = client.get("/sparql", params={"query": "SELECT ?item WHERE { ?item bf:itemOf/dcterms:replaces wsbi:%s }" % record},
                      headers={"Accept": "application/sparql-results+json"}).json()["results"]["bindings"]
    return {r["item"]["value"] for r in rows}


def test_german_alis_smile_copies_belong_to_their_own_edition(client):
    assert copies_under(client, "abr40-a23b") == {st.BASE + "/data/Item/ali-s-smile-2", st.BASE + "/data/Item/ali-s-smile-3"}
    assert copies_under(client, "abr40-a22b") == {st.BASE + "/data/Item/the-last-words-of-dutch-schult-3"}
    # The 4.0 record no longer claims the copies itself: they belong to the edition that replaced it.
    assert "hasItem" not in client.get("/data/Instance/abr40-a23b.ttl").text


def test_layer_dumps_are_served_as_turtle(client):
    assert client.get("/dumps/evidence.ttl").headers["content-type"].startswith("text/turtle")
    assert client.get("/dumps/all.nq").headers["content-type"].startswith("application/n-quads")
    assert client.get("/dumps/all.trig").headers["content-type"].startswith("application/trig")


# ---- the bibliography layer (Anything But Routine 5.0)
DCT = "http://purl.org/dc/terms/"
A64B = st.BASE + "/data/Instance/abr50-a64b"         # Ghost of Chance, High Risk Books, 1995; A66b in 4.0


def ask(client, query):
    r = client.get("/sparql", params={"query": query}, headers={"Accept": "application/sparql-results+json"})
    assert r.status_code == 200, r.text
    return [{k: v["value"] for k, v in row.items()} for row in r.json()["results"]["bindings"]]


def test_every_bibliography_entry_has_an_address_and_its_citation(client):
    g = turtle(client.get("/data/Instance/abr50-a64b.ttl"))
    assert "High Risk Books, 1995" in str(g.value(URIRef(A64B), URIRef(DCT + "bibliographicCitation")))
    assert "The Wild Boys" in client.get("/data/Work/abr50-a26.ttl").text
    n = ask(client, """SELECT (COUNT(DISTINCT ?w) AS ?works) (COUNT(DISTINCT ?i) AS ?editions) (COUNT(DISTINCT ?c) AS ?cited)
        WHERE { GRAPH wsbg:abr50 {
          { ?w a bf:Work . FILTER(isIRI(?w)) }
          UNION { ?i a bf:Instance . OPTIONAL { ?i dcterms:bibliographicCitation ?x . BIND(?i AS ?c) } } } }""")[0]
    # No edition the bibliography lists is without its entry as printed. The one more is the record of
    # the bibliography itself, version 5.0, which no entry prints.
    assert (int(n["works"]), int(n["editions"]), int(n["cited"])) == (1600, 2082, 2081)
    bare = ask(client, """SELECT ?i WHERE { GRAPH wsbg:abr50 {
        ?i a bf:Instance FILTER NOT EXISTS { ?i dcterms:bibliographicCitation ?x } } }""")
    assert [b["i"] for b in bare] == [st.BASE + RECORD_50]


def test_version_4_numbers_still_resolve_and_name_their_successor(client):
    old = URIRef(st.BASE + "/data/Instance/abr40-a66b")
    assert (URIRef(A64B), URIRef(DCT + "replaces"), old) in turtle(client.get("/data/Instance/abr40-a66b.ttl"))
    # A 4.0 number data.ttl never described is known only as something a 5.0 edition replaces.
    bare = ask(client, """SELECT ?old WHERE { GRAPH wsbg:abr50 { ?new a bf:Instance ; dcterms:replaces ?old }
        FILTER NOT EXISTS { GRAPH wsbg:data { ?old ?p ?o } } } ORDER BY ?old LIMIT 1""")[0]["old"]
    r = client.get(bare[len(st.BASE):] + ".ttl")
    assert r.status_code == 200 and "replaces" in r.text


def test_items_are_matched_to_the_current_bibliography(client, out):
    built = out / "build" / "publish"
    records = json.loads((built / "search-index.json").read_text(encoding="utf-8"))
    index = {r["path"].rsplit("/", 1)[-1]: r for r in records}
    assert [(e["path"], e["number"]) for e in index["ghost-of-chance-2"]["abr50"]] == [("/data/Instance/abr50-a64b", "A64b")]
    assert [e["number"] for e in index["the-nova-convention-1"]["abr50"]] == ["G89.2"]      # a numbered part
    assert [e["number"] for e in index["the-retreat-diaries-1"]["abr50"]] == ["A34"]         # A35 in 4.0
    # Every item recorded against an edition is matched, and the build says so for later runs.
    assert all(bool(r["abr50"]) == bool(r["instance"]) for r in index.values())
    report = json.loads((built / "build_report.json").read_text(encoding="utf-8"))["bibliography"]
    assert report["held_editions_unmatched"] == [] and report["held_editions_matched"] == report["held_editions"]


def test_a_copy_is_listed_under_its_edition_and_under_the_record_that_edition_replaced(client):
    copy = [st.BASE + "/data/Item/ghost-of-chance-2"]
    for record in (A64B, st.BASE + "/data/Instance/abr40-a66b"):
        found = ask(client, "SELECT ?item WHERE { ?item bf:itemOf/dcterms:replaces? <%s> }" % record)
        assert [r["item"] for r in found] == copy, record
    # data.ttl names the 5.0 edition, and its 4.0 record says which edition replaced it.
    g = turtle(client.get("/data/Item/ghost-of-chance-2.ttl"))
    assert g.value(URIRef(copy[0]), URIRef(st.PREFIXES["bf"] + "itemOf")) == URIRef(A64B)
    old = turtle(client.get("/data/Instance/abr40-a66b.ttl"))
    assert old.value(URIRef(st.BASE + "/data/Instance/abr40-a66b"), URIRef(DCT + "isReplacedBy")) == URIRef(A64B)


def test_an_items_edition_is_described_by_the_earlier_record_where_there_is_one(client, out):
    records = json.loads((out / "build" / "publish" / "search-index.json").read_text(encoding="utf-8"))
    index = {r["path"].rsplit("/", 1)[-1]: r for r in records}
    # The 4.0 record names the illustrator and editor; the 5.0 entry has only the author.
    assert {"George Condo", "James Grauerholz"} <= set(index["ghost-of-chance-2"]["contributors"])
    assert index["ghost-of-chance-2"]["publishers"] == ["Serpent’s Tail/High Risk Books"]
    # A copy whose 4.0 record was only an identifier is described by its 5.0 entry.
    assert index["takis-1"]["publishers"] == ["Galleria Schwarz"] and index["takis-1"]["places"] == ["Milan"]
    # Every copy recorded against an edition now has that edition's section.
    assert all(r["classification"] for r in records if r["instance"])
    assert all("/Instance/abr50-" in r["instance"] for r in records if r["instance"])


def test_the_two_files_agree_on_which_edition_replaced_which(client, out):
    report = json.loads((out / "build" / "publish" / "build_report.json").read_text(encoding="utf-8"))["bibliography"]
    assert report["successor_links_the_bibliography_does_not_make"] == []
    # An edition a copy names has a 4.0 record in the collection, unless the copy was linked to the
    # bibliography after it was catalogued: those are listed, with the reason, in copies_linked.csv.
    without = set(report["held_editions_with_no_earlier_record_in_the_collection"])
    assert report["held_editions_with_an_earlier_record_in_the_collection"] + len(without) == report["held_editions"]
    with open(REPO / "bibliography" / "copies_linked.csv", encoding="utf-8", newline="") as f:
        assert without and without <= {row["edition"] for row in csv.DictReader(f)}


def test_bibliography_layer_is_described_and_dumped(client):
    void = client.get("/.well-known/void").text
    assert "graph/abr50" in void or "wsbg:abr50" in void
    assert "anything-but-routine-5.0" in client.get("/abr50.ttl").text               # what it was made from


def test_the_bibliography_itself_has_a_record_that_says_where_it_is_published(client):
    """The rendering at /abr50 is not the bibliography. Version 5.0 has a record of its own, an edition
    of the work the bibliography enters itself under (I12), and each version is linked to its address."""
    locator, record, rendering = URIRef(st.PREFIXES["bf"] + "electronicLocator"), URIRef(st.BASE + RECORD_50), URIRef(st.BASE + "/abr50")
    g = turtle(client.get(RECORD_50 + ".ttl"))
    assert set(g.objects(record, locator)) == {URIRef("https://escholarship.org/uc/item/61h5s0mr")}
    assert g.value(record, URIRef(st.PREFIXES["bf"] + "instanceOf")) == URIRef(st.BASE + "/data/Work/abr50-i12")
    assert str(g.value(record, URIRef(DCT + "rights"))) == "© 2023 Brian E. C. Schottlaender CC BY-NC-SA 4.0 International License"
    assert g.value(record, URIRef(DCT + "bibliographicCitation")) is None         # nothing prints an entry for it
    # The rendering names it as its source, both ways the description says so.
    assert (rendering, URIRef(DCT + "source"), record) in g and (rendering, URIRef(st.PREFIXES["prov"] + "wasDerivedFrom"), record) in g
    # The four earlier versions are entries, and each is linked to the address its citation prints.
    posted = ask(client, """SELECT ?i ?at ?cite WHERE { GRAPH wsbg:abr50 {
        ?i bf:electronicLocator ?at ; dcterms:bibliographicCitation ?cite } } ORDER BY ?i""")
    assert [b["i"].rsplit("/", 1)[1] for b in posted] == ["abr50-i12a", "abr50-i12b", "abr50-i12c", "abr50-i12d"]
    assert all(b["cite"].endswith("Posted at: " + b["at"]) for b in posted)
    # What a note of the bibliography tells apart is established by the bibliography, not by the rendering.
    by = ask(client, "SELECT ?by (COUNT(?s) AS ?n) WHERE { ?s wsbv:establishedBy ?by } GROUP BY ?by")
    assert [(b["by"], int(b["n"])) for b in by] == [(str(record), 326)]
    # Its author is the person the rendering names as holding the rights.
    who = ask(client, """SELECT ?a WHERE { GRAPH wsbg:abr50 {
        wsbi:anything-but-routine-5.0 bf:instanceOf/bf:contribution/bf:agent ?a . <%s> dcterms:rightsHolder ?a } }""" % rendering)
    assert [b["a"] for b in who] == [st.BASE + "/data/Agent/brian-e-c-schottlaender"]
    assert client.get("/dumps/abr50.ttl").headers["content-type"].startswith("text/turtle")
    assert client.get("/graph/abr50", follow_redirects=False).headers["location"] == "/dumps/abr50.ttl"


def test_home_page_counts_the_bibliography_apart_from_the_collection(app_client):
    text = app_client.get("/", headers={"Accept": BROWSER}).text
    assert "289 of them matched" in text
    assert '<a href="/data/Work">1,600 entries</a>' in text and '<a href="/data/Instance">2,081 editions</a>' in text
    # The records made under 4.0 numbers are counted on their own; how many changes with data.ttl.
    assert re.search(r"85 works and 33\d editions described earlier under their version 4\.0 numbers", text)


def test_a_publisher_is_one_resource_for_the_collection_and_the_bibliography(client):
    n = ask(client, """SELECT (COUNT(DISTINCT ?e) AS ?editions) (COUNT(DISTINCT ?item) AS ?items) WHERE {
        { GRAPH wsbg:abr50 { ?e a bf:Instance ; bf:provisionActivity/bf:agent wsba:grove-press } }
        UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces?/bf:provisionActivity/bf:agent wsba:grove-press } }""")[0]
    assert int(n["editions"]) == 38 and int(n["items"]) > 10        # 37, and A26a: "Grove Press; distributed by…"
    # Both layers describe it, with the one name.
    assert [r["l"] for r in ask(client, "SELECT DISTINCT ?l WHERE { wsba:grove-press rdfs:label ?l }")] == ["Grove Press"]
    # A publisher only the bibliography names has an address too. Sub Rosa has a copy, reached
    # through the 5.0 edition; Moloko Print has none.
    r = client.get("/data/Agent/sub-rosa.ttl")
    assert r.status_code == 200 and "Sub Rosa" in r.text
    assert client.get("/data/Agent/moloko-print.ttl").status_code == 200
    held = "SELECT ?i WHERE { ?i a bf:Item ; bf:itemOf/dcterms:replaces?/bf:provisionActivity/bf:agent wsba:%s }"
    assert len(ask(client, held % "sub-rosa")) == 1 and ask(client, held % "moloko-print") == []


def test_a_string_that_is_not_a_name_has_no_address(client):
    assert client.get("/data/Place/rat.ttl").status_code == 404           # a periodical's title, on an issue
    assert client.get("/data/Place/carolina.ttl").status_code == 404      # the rules' cut of "Columbia, S. Carolina"
    assert client.get("/data/Agent/amsterdam.ttl").status_code == 404     # struck out by a reviewer
    assert '"Amsterdam"' in client.get("/data/Instance/abr50-d84b.ttl").text    # still on the edition, as text


def test_the_home_page_counts_the_names_of_each_apart(app_client):
    text = app_client.get("/", headers={"Accept": BROWSER}).text
    assert re.search(r'<a href="/data/Agent">20\d agents</a>: people, publishers', text)
    assert re.search(r"[34]\d\d authors, editors, translators and other contributors, 6\d\d publishers and 2\d\d places", text)
    assert re.search(r"5\d\d credits read from its citations and notes", text)


def test_a_limitation_series_has_an_address_and_lists_its_copies(client, out):
    series = st.BASE + "/data/Series/abr50-i14a.lettered-26"
    g = turtle(client.get("/data/Series/abr50-i14a.lettered-26.ttl"))
    wsbv = st.PREFIXES["wsbv"]
    assert int(g.value(URIRef(series), URIRef(wsbv + "seriesSize"))) == 26
    assert g.value(URIRef(series), URIRef(wsbv + "subdivisionOf")) == URIRef(st.BASE + "/data/Instance/abr50-i14a")
    assert "26 lettered and signed copies" in str(g.value(URIRef(series), URIRef(wsbv + "sourceQuote")))
    # The census question: which copies of the series are located, and which letter each bears.
    rows = ask(client, """SELECT ?item ?letter WHERE {
        ?item wsbv:inSeries <%s> ; bf:note ?n . ?n arm:hasType armnote:limitationNote ; wsbv:copyDesignation ?letter }""" % series)
    assert [(r["item"].rsplit("/", 1)[-1], r["letter"]) for r in rows] == [("collecting-william-s-burrough-1", "Z")]
    # The copy's own document carries the record of why it is tied to the series.
    doc = client.get("/data/Item/collecting-william-s-burrough-1.ttl").text
    assert "SeriesAssignment" in doc and "letter Z of 26" in doc
    records = json.loads((out / "build" / "publish" / "search-index.json").read_text(encoding="utf-8"))
    index = {r["path"].rsplit("/", 1)[-1]: r for r in records}
    assert index["collecting-william-s-burrough-1"]["series"][0]["path"] == "/data/Series/abr50-i14a.lettered-26"
    assert index["ghost-of-chance-1"]["series"] == []
    # The edition's own page names its series.
    assert "abr50-i14a.numbered-174" in client.get("/data/Instance/abr50-i14a.ttl").text


def test_a_state_and_a_later_printing_have_addresses_and_list_their_copies(client, out):
    wsbv, bf = st.PREFIXES["wsbv"], st.PREFIXES["bf"]
    state = URIRef(st.BASE + "/data/State/abr50-a1c.1")
    g = turtle(client.get("/data/State/abr50-a1c.1.ttl"))
    assert URIRef(wsbv + "State") in set(g.objects(state, URIRef(st.PREFIXES["rdf"] + "type")))
    assert str(g.value(state, URIRef(wsbv + "point"))) == ".50¢ cover price"
    assert g.value(state, URIRef(wsbv + "subdivisionOf")) == URIRef(st.BASE + "/data/Instance/abr50-a1c")
    assert (URIRef(st.BASE + "/data/Item/junkie-4"), URIRef(wsbv + "inState"), state) in g      # the way back
    printing = turtle(client.get("/data/Impression/abr50-a1c.1973.ttl"))
    assert str(printing.value(URIRef(st.BASE + "/data/Impression/abr50-a1c.1973"), URIRef(bf + "originDate"))) == "1973"
    # Which copies of an edition are in which state, and what tells the states apart.
    rows = ask(client, """SELECT ?item ?n ?point WHERE {
        ?item wsbv:inState ?s . ?s wsbv:subdivisionOf <%s/data/Instance/abr50-a1c> ; wsbv:ordinal ?n ; wsbv:point ?point
        } ORDER BY ?n""" % st.BASE)
    assert [(r["item"].rsplit("/", 1)[-1], r["n"]) for r in rows] == [("junkie-4", "1"), ("junkie-5", "2")]
    # The copy's own document carries the record of why, and bf:itemOf still names the edition alone.
    doc = turtle(client.get("/data/Item/junkie-6.ttl"))
    why = URIRef(st.BASE + "/data/Evidence/junkie-6/impression-1")
    assert str(doc.value(why, URIRef(wsbv + "sourceQuote"))) == "third printing"
    assert list(doc.objects(URIRef(st.BASE + "/data/Item/junkie-6"), URIRef(bf + "itemOf"))) \
        == [URIRef(st.BASE + "/data/Instance/abr50-a1c")]
    records = json.loads((out / "build" / "publish" / "search-index.json").read_text(encoding="utf-8"))
    index = {r["path"].rsplit("/", 1)[-1]: r for r in records}
    assert index["junkie-6"]["impression"][0]["path"] == "/data/Impression/abr50-a1c.1973"
    assert index["junkie-4"]["state"][0]["label"] == "Junkie (A1c): 1st state" and index["junkie-3"]["state"] == []
    # The edition's page names what its notes tell apart, and each class has a list.
    edition = client.get("/data/Instance/abr50-a1c.ttl").text
    assert "abr50-a1c.1970" in edition and "abr50-a1c.2" in edition
    for cls in ("Impression", "Issue", "State", "Variant"):
        assert client.get(f"/data/{cls}.ttl").status_code == 200, cls
    # The vocabulary says where each term comes from.
    term = turtle(client.get("/vocab/State.ttl"))
    assert "Tanselle" in str(term.value(URIRef(wsbv + "State"), URIRef(st.PREFIXES["skos"] + "scopeNote")))


def test_a_large_response_is_compressed_for_a_client_that_accepts_it(client):
    index = client.get("/search-index.json", headers={"Accept-Encoding": "gzip"})
    assert index.headers.get("content-encoding") == "gzip" and len(index.json()) == 320
    assert "accept-encoding" in index.headers.get("vary", "").lower()
    # A client that does not ask gets it plain, and a small response is not worth compressing.
    assert "content-encoding" not in client.get("/search-index.json", headers={"Accept-Encoding": "identity"}).headers
    small = client.get("/data/Item/no-such-item.ttl", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in small.headers


def test_the_queries_behind_the_lists_start_from_the_items(client):
    """The two queries a list page and a resource page wait on are written in the web application.
    Each must say inside every branch that ?item is an item: stated once after the UNION, the store
    works out every connection first, which took seconds for agents and for Burroughs."""
    lists = (REPO / "web" / "src" / "pages" / "ClassList.tsx").read_text(encoding="utf-8")
    pages = (REPO / "web" / "src" / "pages" / "Resource.tsx").read_text(encoding="utf-8")
    counts = re.search(r"const countsQuery = \(cls: string\) => `(.*?)`;", lists, re.S).group(1)
    related = re.search(r"const relatedQuery = \(iri: string\) => `(.*?)`;", pages, re.S).group(1)
    for name, query in (("countsQuery", counts), ("relatedQuery", related)):
        assert not re.search(r"\}\s*\?item a bf:Item \.\s*(FILTER|\})", query), f"{name} filters the items after the UNION"
    for cls, least in (("Agent", 150), ("Place", 40), ("Work", 200), ("Instance", 300)):
        started = time.perf_counter()
        rows = ask(client, counts.replace("${BASE}", st.BASE).replace("${cls}", cls))
        assert len(rows) >= least and time.perf_counter() - started < 0.5, cls
    started = time.perf_counter()
    rows = ask(client, related.replace("${BASE}", st.BASE).replace("${iri}", st.BASE + "/data/Agent/william-s-burroughs"))
    assert len(rows) > 300 and time.perf_counter() - started < 0.5
    assert {r["rel"] for r in rows} >= {"author", "signer"}


def test_the_editions_a_page_counts_are_the_ones_the_bibliography_lists(client):
    """A person's page and the list of agents count the editions of the bibliography that name them.
    Version 5.0 of the bibliography is an instance in that layer and not an edition it lists: until
    5 December 2026 its author was shown six editions "listed in Anything But Routine 5.0", one
    of them the bibliography itself."""
    lists = (REPO / "web" / "src" / "pages" / "ClassList.tsx").read_text(encoding="utf-8")
    pages = (REPO / "web" / "src" / "pages" / "Resource.tsx").read_text(encoding="utf-8")
    counted = re.search(r"const editionsQuery = \(cls: string\) => `(.*?)`;", lists, re.S).group(1)
    listed = re.search(r"const editionsQuery = \(iri: string\) => `(.*?)`;", pages, re.S).group(1)
    author = st.BASE + "/data/Agent/brian-e-c-schottlaender"
    rows = ask(client, listed.replace("${iri}", author))
    editions = sorted(r["edition"].rsplit("/", 1)[1] for r in rows)
    assert editions == ["abr50-i12a", "abr50-i12b", "abr50-i12c", "abr50-i12d", "abr50-i13"]
    assert {r["rel"] for r in rows} == {"author"}
    started = time.perf_counter()
    counts = {r["s"]: int(r["editions"]) for r in ask(client, counted.replace("${BASE}", st.BASE).replace("${cls}", "Agent"))}
    assert time.perf_counter() - started < 1.5
    assert counts[author] == len(editions)
    # The two pages agree for the name with the most editions as well, and that one is still quick.
    burroughs = st.BASE + "/data/Agent/william-s-burroughs"
    started = time.perf_counter()
    rows = ask(client, listed.replace("${iri}", burroughs))
    assert time.perf_counter() - started < 1.0
    assert len({r["edition"] for r in rows}) == counts[burroughs] > 1500
    assert not any(r["edition"].endswith("anything-but-routine-5.0") for r in rows)


def test_the_home_page_counts_what_the_notes_tell_apart(app_client):
    text = app_client.get("/", headers={"Accept": BROWSER}).text
    assert re.search(r'<a href="/data/Impression">1\d\d later printings</a>, <a href="/data/Issue">\d+ issues</a>, '
                     r'<a href="/data/State">\d+ states</a> and <a href="/data/Variant">\d+ variants</a>', text)


def test_addresses_published_under_the_word_unit_still_answer(client):
    """Release 0.5 called these units. The word went; whoever kept an address is sent on."""
    moved = {
        "/data/Unit/abr50-i14a.lettered-26": "/data/Series/abr50-i14a.lettered-26",
        "/data/Unit/abr50-i14a.lettered-26.ttl": "/data/Series/abr50-i14a.lettered-26.ttl",
        "/data/Unit": "/data/Series",
        "/data/Evidence/collecting-william-s-burrough-1/unit-1": "/data/Evidence/collecting-william-s-burrough-1/series-1",
        "/vocab/belongsToUnit": "/vocab/inSeries",
        "/vocab/UnitAssignment.ttl": "/vocab/SeriesAssignment.ttl",
        "/dumps/units.ttl": "/dumps/series.ttl",
    }
    for old, new in moved.items():
        r = client.get(old, follow_redirects=False)
        assert (r.status_code, r.headers.get("location")) == (301, new), old
        assert client.get(new).status_code == 200, new
    assert client.get("/graph/units", follow_redirects=False).headers["location"] == "/dumps/series.ttl"
    # Terms that were dropped, not renamed, are gone, and nothing in the data uses the word.
    assert client.get("/vocab/BibliographicUnit.ttl").status_code == 404
    assert client.get("/vocab/unitLevel.ttl").status_code == 404
    assert ask(client, """SELECT ?s WHERE { ?s ?p ?o . FILTER(isIRI(?s) && (CONTAINS(STR(?s), "/data/Unit/")
        || CONTAINS(STR(?p), "Unit") || CONTAINS(STR(?s), "/vocab/BibliographicUnit"))) } LIMIT 1""") == []


def test_a_record_merged_into_another_still_answers_at_its_old_address(client):
    for old, new in (("/data/Agent/alan-ginsberg", "/data/Agent/allen-ginsberg"),
                     ("/data/Agent/alan-ginsberg.ttl", "/data/Agent/allen-ginsberg.ttl")):
        response = client.get(old, follow_redirects=False)
        assert response.status_code == 301 and response.headers["location"] == new, old
    g = turtle(client.get("/data/Agent/alan-ginsberg", headers={"Accept": "text/turtle"}))
    allen = URIRef(st.BASE + "/data/Agent/allen-ginsberg")
    assert "Alan Ginsberg" in {str(o) for o in g.objects(allen, URIRef(st.PREFIXES["skos"] + "altLabel"))}
    assert ask(client, "SELECT ?s WHERE { ?s rdfs:label \"Alan Ginsberg\" }") == []


def test_an_editor_or_translator_is_found_on_the_editions_that_credit_them(client):
    edited = ask(client, """SELECT ?e WHERE { GRAPH wsbg:abr50 {
        ?e a bf:Instance ; bf:contribution ?c . ?c bf:agent wsba:oliver-harris ; bf:role/rdfs:label "editor" } }""")
    assert len(edited) > 10
    # The role is a record with its Library of Congress term, and the person a record with a kind.
    role = turtle(client.get("/data/Role/translator.ttl"))
    assert (URIRef(st.BASE + "/data/Role/translator"), URIRef(st.PREFIXES["skos"] + "exactMatch"),
            URIRef("http://id.loc.gov/vocabulary/relators/trl")) in role
    kinds = ask(client, "SELECT ?t WHERE { wsba:lawrence-ferlinghetti a ?t }")
    assert st.PREFIXES["bf"] + "Person" in {r["t"] for r in kinds}


def test_the_home_page_counts_the_series(app_client):
    text = app_client.get("/", headers={"Accept": BROWSER}).text
    assert re.search(r'<a href="/data/Series">1\d\d limitation series</a> read from its notes, 3\d copies', text)


def test_the_dataset_description_says_what_the_dataset_now_is(client):
    g = turtle(client.get("/.well-known/void"))
    void, dataset = "http://rdfs.org/ns/void#", URIRef(st.BASE + "/")
    value = lambda s, p: g.value(s, URIRef(void + p))  # noqa: E731
    assert "Anything But Routine" in str(g.value(dataset, URIRef(DCT + "description")))
    assert URIRef("https://escholarship.org/uc/item/61h5s0mr") in set(g.objects(dataset, URIRef(DCT + "source")))
    # Every example and root resource it names resolves, and the address pattern fits them.
    pattern = re.compile(str(value(dataset, "uriRegexPattern")))
    examples = list(g.objects(dataset, URIRef(void + "exampleResource"))) + [value(dataset, "rootResource")]
    assert len(examples) >= 7
    for example in examples:
        assert pattern.match(str(example)), example
        assert client.get(str(example)[len(st.BASE):] + ".ttl").status_code == 200, example
    # The numbers are counted from the data, and the parts it names are described in the same document.
    layers = [x for x in g.objects(dataset, URIRef(void + "subset")) if str(x).startswith(st.GRAPHS)]
    assert int(value(dataset, "triples")) == sum(int(value(layer, "triples")) for layer in layers)
    counts = {str(value(part, "class")).rsplit("/", 1)[-1]: int(value(part, "entities"))
              for part in g.objects(dataset, URIRef(void + "classPartition"))}
    assert counts["Item"] == 320 and counts["LimitationSeries"] > 100 and counts["Agent"] > 800
    assert counts["Impression"] > 150 and counts["State"] >= 6 and counts["Variant"] > 10
    assert counts["Issue"] == counts["LimitationSeries"] + 9          # a limitation series is an issue
    linksets = list(g.subjects(URIRef(st.PREFIXES["rdf"] + "type"), URIRef(void + "Linkset")))
    assert linksets and all(value(ls, "linkPredicate") and int(value(ls, "triples")) > 0 for ls in linksets)
    assert URIRef(st.PREFIXES["wsbv"]) in set(g.objects(dataset, URIRef(void + "vocabulary")))
    # The bibliography's own description says what has been reviewed.
    book = str(g.value(URIRef(st.BASE + "/abr50"), URIRef(DCT + "description")))
    assert "publication statements were then read" in book and "have not been reviewed" not in book


def test_the_description_names_who_made_the_bibliography_and_who_holds_the_rights_in_it(client):
    """Both PDFs close with Schottlaender's copyright notice. The rendering is his alone; the dataset is his and the owner's."""
    g = turtle(client.get("/.well-known/void"))
    agent = lambda slug: URIRef(st.BASE + "/data/Agent/" + slug)  # noqa: E731
    him, owner = agent("brian-e-c-schottlaender"), agent("bradley-p-allen")
    creator, holder = URIRef(DCT + "creator"), URIRef(DCT + "rightsHolder")
    dataset, book = URIRef(st.BASE + "/"), URIRef(st.BASE + "/abr50")
    assert set(g.objects(book, creator)) == {him} == set(g.objects(book, holder))
    assert set(g.objects(dataset, creator)) == {him, owner} == set(g.objects(dataset, holder))
    # The notice that closes each PDF is kept as printed, after the name of the version it closes.
    rights = lambda s: sorted(str(x) for x in g.objects(s, URIRef(DCT + "rights")))  # noqa: E731
    v4 = "Anything But Routine v. 4.0: © 2016 Brian E. C. Schottlaender"
    v5 = "Anything But Routine 5.0: © 2023 Brian E. C. Schottlaender CC BY-NC-SA 4.0 International License"
    assert rights(book) == [v5] and rights(dataset) == [v5, v4]
    # As the files write it: a named blank node each, which the pipeline makes the person's record.
    for path in ("data.ttl", "bibliography/abr50.ttl"):
        assert (REPO / path).read_text(encoding="utf-8").count('rdfs:label "Brian E. C. Schottlaender" ]') == 2, path


def test_the_vocabulary_is_under_another_licence_than_the_data_and_says_so(client):
    """The dataset is CC BY-NC-SA; vocab.ttl and shapes.ttl are MIT, at the owner's decision of 2 December 2026."""
    g = turtle(client.get("/.well-known/void"))
    licence, subset = URIRef(DCT + "license"), URIRef("http://rdfs.org/ns/void#subset")
    dataset, layer, mit = URIRef(st.BASE + "/"), URIRef(st.GRAPHS + "vocab"), URIRef(st.LAYER_LICENSES["vocab"])
    assert "by-nc-sa" in str(g.value(dataset, licence)) and "MIT" in str(mit)
    assert [x for x in g.objects(dataset, subset) if g.value(x, licence)] == [layer] and g.value(layer, licence) == mit
    own = Graph().parse(REPO / "vocab.ttl", format="turtle")
    assert set(own.objects(URIRef(st.PREFIXES["wsbv"]), licence)) == {mit}       # the file says it of itself
    assert "Licence: MIT" in (REPO / "shapes.ttl").read_text(encoding="utf-8").splitlines()[0]
    readme = (REPO / "README.md").read_text(encoding="utf-8")
    assert "`vocab.ttl` and the shapes in `shapes.ttl`, is made available under an [MIT License]" in readme


def test_page_title_is_the_name_not_a_blank_node(app_client):
    text = app_client.get("/data/Instance/abr50-a64b", headers={"Accept": BROWSER}).text
    assert "<title>Ghost of Chance · wsburroughs.link</title>" in text
