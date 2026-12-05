"""HTTP service for the published dataset. Read-only by construction.

  /sparql                    SPARQL 1.1 Protocol, queries only (GET, POST form, POST query body)
  /data/{Class}/{id}         a resource, as HTML or RDF by content negotiation or extension
  /data/{Class}              the resources of one class
  /vocab/, /vocab/{term}     the local vocabulary
  /  and /.well-known/void   the dataset description (endpoint, dumps, layers)
  /data                      the identifier namespace itself: redirected to the dataset
  /dumps/...                 one Turtle file per layer, and everything as N-Quads and TriG
  /search-index.json         one record per item, for a browse interface
  /static/...                thumbnails
  /item-summary-report       the old Datasette report's address, redirected to the item list

The store is loaded into memory from the layer files at start-up. There is no update
path: the store object is never written after loading, updates are refused before
they are parsed, and SERVICE clauses are refused so the endpoint cannot be used to
make requests elsewhere.
"""
import asyncio
import hashlib
import html
import json
import logging
import mimetypes
import re
import sys
import time
import urllib.parse
from pathlib import Path

import pyoxigraph as ox
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.middleware import Middleware
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.gzip import GZipMiddleware
from starlette.responses import FileResponse, PlainTextResponse, RedirectResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

from . import store as st

QUERY_TIMEOUT = 20              # seconds before a query is answered with 503
MAX_QUERY_CHARS = 20_000

RDF_TYPES = {                   # media type -> (format, extension)
    "text/turtle": (ox.RdfFormat.TURTLE, "ttl"),
    "application/n-triples": (ox.RdfFormat.N_TRIPLES, "nt"),
    "application/ld+json": (ox.RdfFormat.JSON_LD, "jsonld"),
    "application/rdf+xml": (ox.RdfFormat.RDF_XML, "rdf"),
    "application/trig": (ox.RdfFormat.TRIG, "trig"),
    "application/n-quads": (ox.RdfFormat.N_QUADS, "nq"),
}
EXTENSIONS = {ext: mt for mt, (_, ext) in RDF_TYPES.items()}
EXTENSIONS["html"] = "text/html"
TRIPLE_TYPES = ["text/turtle", "application/n-triples", "application/ld+json", "application/rdf+xml"]
SOLUTION_TYPES = {
    "application/sparql-results+json": ox.QueryResultsFormat.JSON,
    "application/sparql-results+xml": ox.QueryResultsFormat.XML,
    "text/csv": ox.QueryResultsFormat.CSV,
    "text/tab-separated-values": ox.QueryResultsFormat.TSV,
    "application/json": ox.QueryResultsFormat.JSON,
}
BOOLEAN_TYPES = {k: v for k, v in SOLUTION_TYPES.items() if "sparql-results" in k or k == "application/json"}

# The per-layer dumps are static files, typed by extension. Linux images do not know
# .ttl, so without this Cloud Run served them as application/octet-stream.
for _media, (_, _ext) in RDF_TYPES.items():
    mimetypes.add_type(_media, "." + _ext)

SERVICE = re.compile(r"\bSERVICE\b", re.I)
log = logging.getLogger("publish.access")


# ------------------------------------------------------------------- content negotiation
def negotiate(accept, offers, default):
    """Pick the offered media type the Accept header ranks highest. offers is ordered:
    earlier ones win ties. A missing header, or one that only says */*, gets the default."""
    best, best_q = None, 0.0
    for part in (accept or "").split(","):
        bits = [b.strip() for b in part.split(";")]
        if not bits[0]:
            continue
        q = 1.0
        for b in bits[1:]:
            if b.startswith("q="):
                try:
                    q = float(b[2:])
                except ValueError:
                    q = 0.0
        want = bits[0].lower()
        for offer in offers:
            match = want == offer or (want.endswith("/*") and offer.startswith(want[:-1]))
            if match and q > best_q:
                best, best_q = offer, q
        if want == "*/*" and q > best_q:
            best, best_q = default, q
    return best or default


# ------------------------------------------------------------------- HTML (placeholder)
def compact(iri):
    best = max((v for v in st.PREFIXES.values() if iri.startswith(v)), key=len, default=None)
    if best:
        prefix = next(k for k, v in st.PREFIXES.items() if v == best)
        return f"{prefix}:{iri[len(best):]}"
    return iri


def href(iri):
    """Links to this dataset's own resources stay on whatever host is serving them."""
    return iri[len(st.BASE):] or "/" if iri.startswith(st.BASE) else iri


def term_html(term, by_subject, depth):
    if isinstance(term, ox.NamedNode):
        return f'<a href="{html.escape(href(term.value))}">{html.escape(compact(term.value))}</a>'
    if isinstance(term, ox.Literal):
        return html.escape(term.value)
    return subject_html(term, by_subject, depth + 1) if depth < 4 else "…"


def subject_html(subject, by_subject, depth=0):
    rows = []
    for p, objects in sorted(by_subject.get(subject, {}).items(), key=lambda kv: kv[0].value):
        cells = "<br>".join(term_html(o, by_subject, depth) for o in objects)
        rows.append(f"<tr><th>{html.escape(compact(p.value))}</th><td>{cells}</td></tr>")
    return f"<table>{''.join(rows)}</table>"


# The site's icon (publish/favicon.py makes the two files). web/index.html carries the same two lines.
ICON_LINKS = ('<link rel="icon" href="/favicon.ico" sizes="48x48">'
              '<link rel="apple-touch-icon" href="/static/apple-touch-icon.png">')


def page(title, body, alternates=""):
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{html.escape(title)}</title>{ICON_LINKS}{alternates}
<style>body{{font:15px/1.45 system-ui,sans-serif;margin:2rem auto;max-width:60rem;padding:0 1rem}}
table{{border-collapse:collapse;margin:.2rem 0}}th,td{{border:1px solid #ddd;padding:.3rem .5rem;text-align:left;vertical-align:top}}
th{{font-weight:500;white-space:nowrap;background:#f6f6f6}}img{{max-height:14rem;float:right;margin-left:1rem}}
code,textarea{{font:13px ui-monospace,monospace}}textarea{{width:100%}}nav a{{margin-right:1rem}}</style></head><body>
<nav><a href="/">wsburroughs.link</a><a href="/data/Item">Items</a><a href="/data/Work">Works</a><a href="/data/Agent">Agents</a>
<a href="/sparql">Queries</a></nav>{body}</body></html>"""


def _resource(node, quads, path, static_dir):
    by_subject = {}
    for q in quads:
        by_subject.setdefault(q.subject, {}).setdefault(q.predicate, [])
        if q.object not in by_subject[q.subject][q.predicate]:
            by_subject[q.subject][q.predicate].append(q.object)
    own = by_subject.get(node, {})
    # Literals only: bf:title also ends in "/title", and its value is a blank node, not a name.
    names = [o.value for p, os in sorted(own.items(), key=lambda kv: not kv[0].value.endswith("#label"))
             if p.value.endswith(("/title", "#label")) for o in os if isinstance(o, ox.Literal)]
    title = names[0] if names else node.value.rsplit("/", 1)[-1] or compact(node.value)
    slug = node.value.rsplit("/", 1)[-1]
    thumb = ""
    if "/data/Item/" in node.value and (Path(static_dir) / "thumbnail" / f"{slug}.jpg").exists():
        thumb = f'<img src="/static/thumbnail/{html.escape(slug)}.jpg" alt="">'
    others = [s for s in by_subject if s != node and isinstance(s, ox.NamedNode)
              and not all(p in st.NAME_PREDICATES for p in by_subject[s])]
    sections = "".join(
        f'<h3><a href="{html.escape(href(s.value))}">{html.escape(compact(s.value))}</a></h3>'
        + subject_html(s, by_subject) for s in sorted(others, key=lambda s: s.value))
    formats = " ".join(f'<a href="{html.escape(path)}.{ext}">{ext}</a>' for ext in EXTENSIONS if ext != "html")
    alternates = "".join(f'<link rel="alternate" type="{mt}" href="{html.escape(path)}.{ext}">'
                         for mt, (_, ext) in RDF_TYPES.items())
    body = (f"{thumb}<h1>{html.escape(title)}</h1><p><code>{html.escape(node.value)}</code><br>As data: {formats}</p>"
            f"{subject_html(node, by_subject)}"
            + (f"<h2>Related statements</h2>{sections}" if sections else ""))
    return title, body, alternates


# Limitation series were published for a few hours (release 0.5) as "units": /data/Unit/…, with
# terms named after that word. The word was dropped because it is not a bibliographer's term;
# the old addresses still answer, by pointing at the new ones. Terms that were removed and
# not renamed (BibliographicUnit, unitLevel) have no successor and are simply gone.
MOVED_TERMS = {"/vocab/belongsToUnit": "/vocab/inSeries", "/vocab/UnitAssignment": "/vocab/SeriesAssignment",
               "/vocab/toUnit": "/vocab/toSeries"}
MOVED_LAYERS = {"units": "series"}
# A record that turned out to be another under a misprinted name. The bibliography heads one
# entry "Burroughs, William S. and Alan Ginsberg"; from release 0.5 to 0.7.1 that was a second
# person. The name is now an alternative label of the one record, and the old address leads there.
MOVED_RESOURCES = {"/data/Agent/alan-ginsberg": "/data/Agent/allen-ginsberg"}


def moved(path):
    """The address a path was renamed to, or None."""
    if path == "/data/Unit" or path.startswith("/data/Unit/"):
        return "/data/Series" + path[len("/data/Unit"):]
    if path.startswith("/data/Evidence/") and re.fullmatch(r"/data/Evidence/[^/]+/unit-\d+", path):
        return path.replace("/unit-", "/series-")
    return MOVED_TERMS.get(path) or MOVED_RESOURCES.get(path)


def resource_parts(node, quads, path, static_dir):
    title, body, _ = _resource(node, quads, path, static_dir)
    return title, body


def resource_html(node, quads, path, static_dir):
    title, body, alternates = _resource(node, quads, path, static_dir)
    return page(title, body, alternates)


SPARQL_FORM = """<h1>SPARQL endpoint</h1>
<p>Queries only. The default graph is the union of all layers; use <code>GRAPH</code> to pick one
(<code>wsbg:data</code>, <code>wsbg:links</code>, <code>wsbg:evidence</code>, <code>wsbg:series</code>,
<code>wsbg:impressions</code>, <code>wsbg:vocab</code>, <code>wsbg:abr50</code>, <code>wsbg:meta</code>).</p>
<form method="get" action="/sparql"><textarea name="query" rows="14">PREFIX bf: &lt;http://id.loc.gov/ontologies/bibframe/&gt;
PREFIX arm: &lt;https://w3id.org/arm/ontology/1.0/&gt;
PREFIX rdfs: &lt;http://www.w3.org/2000/01/rdf-schema#&gt;
SELECT ?signer (COUNT(DISTINCT ?item) AS ?copies) WHERE {
  ?item arm:markedBy ?m .
  ?m a arm:Autograph ; bf:contribution/bf:agent/rdfs:label ?signer .
} GROUP BY ?signer ORDER BY DESC(?copies) LIMIT 20</textarea>
<p><button>Run</button> <label><input type="radio" name="format" value="text/csv" checked> CSV</label>
<label><input type="radio" name="format" value="application/sparql-results+json"> JSON</label></p></form>"""


# ------------------------------------------------------------------- the application
def shell_page(shell, title, fallback, jsonld=None, status=200, headers=None):
    """The built web application's index.html, made useful before its script runs: the
    page title, a plain rendering of the resource inside the root element (replaced when
    the application mounts) and the resource's data as a JSON-LD island."""
    doc = re.sub(r"<title>.*?</title>", lambda m: f"<title>{html.escape(title)}</title>", shell, count=1, flags=re.S)
    if jsonld:
        island = jsonld.decode("utf-8").replace("</", "<\\/")
        doc = doc.replace("</head>", f'<script type="application/ld+json">{island}</script></head>', 1)
    doc = doc.replace('<div id="root"></div>', f'<div id="root"><div class="fallback">{fallback}</div></div>', 1)
    return Response(doc, status_code=status, media_type="text/html", headers=headers)


def create_app(root=".", static_dir=None, built_dir=None, log_path=None, web_dir=None):
    root = Path(root)
    static_dir = Path(static_dir) if static_dir else root / "static"
    built_dir = Path(built_dir) if built_dir else root / "build" / "publish"
    web_dir = Path(web_dir) if web_dir else root / "web" / "dist"
    store = st.load(root)
    shell_file = web_dir / "index.html"
    cached = {"mtime": None, "text": None}

    def current_shell():
        """The built application's index.html, or None if it has not been built. Re-read when
        it changes, so a rebuild (which renames the script and stylesheet) needs no restart."""
        try:
            mtime = shell_file.stat().st_mtime
        except OSError:
            return None
        if mtime != cached["mtime"]:
            cached.update(mtime=mtime, text=shell_file.read_text(encoding="utf-8"))
        return cached["text"]

    if log_path:                                    # one JSON line per request, for later analysis
        if str(log_path) == "-":                    # a container's log collector reads standard output
            handler = logging.StreamHandler(sys.stdout)
        else:
            Path(log_path).parent.mkdir(parents=True, exist_ok=True)
            handler = logging.FileHandler(log_path, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(message)s"))
        log.addHandler(handler)
        log.setLevel(logging.INFO)

    # What is published, counted once: the store never changes after loading. A reader without
    # scripts (a crawler, a text fetcher) sees this on the home page instead of an empty shell.
    # The collection and the bibliography are counted apart: both describe works and editions,
    # and one number for the two would say nothing about either.
    def count(pattern):
        return int(st.select(store, f"SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE {{ {pattern} }}")[0]["n"])

    book = f"GRAPH wsbg:{st.BIBLIOGRAPHY}"
    counts = {
        "items": count("GRAPH wsbg:data { ?s a bf:Item }"),
        "matched": count(f"GRAPH wsbg:data {{ ?s a bf:Item ; bf:itemOf ?e }} {book} {{ ?e a bf:Instance }}"),
        "entries": count(f"{book} {{ ?s a bf:Work . FILTER(isIRI(?s)) }}"),
        # An edition the bibliography lists carries its citation as printed. The record of the
        # bibliography itself (version 5.0) is in the same graph and is not one of its entries.
        "editions": count(f"{book} {{ ?s a bf:Instance ; dcterms:bibliographicCitation ?cited }}"),
        "old_works": count("GRAPH wsbg:data { ?s a bf:Work }"),
        "old_editions": count("GRAPH wsbg:data { ?s a bf:Instance }"),
        # The collection's own names are in its two graphs; the bibliography adds several times as many.
        "agents": count("{ GRAPH wsbg:data { ?s a bf:Agent } } UNION { GRAPH wsbg:evidence { ?s a bf:Agent } } FILTER(isIRI(?s))"),
        "places": count("GRAPH wsbg:data { ?s a bf:Place . FILTER(isIRI(?s)) }"),
        "book_people": count(f"{book} {{ ?s a bf:Person . FILTER(isIRI(?s)) }}"),
        "book_publishers": count(f"{book} {{ ?s a bf:Agent . FILTER(isIRI(?s)) FILTER NOT EXISTS {{ ?s a bf:Person }} }}"),
        "book_places": count(f"{book} {{ ?s a bf:Place . FILTER(isIRI(?s)) }}"),
        "series": count("GRAPH wsbg:series { ?s a wsbv:LimitationSeries }"),
        "in_series": count("GRAPH wsbg:series { ?s wsbv:inSeries ?u }"),
        "impressions": count("GRAPH wsbg:impressions { ?s a wsbv:Impression }"),
        "issues": count("GRAPH wsbg:impressions { ?s a wsbv:Issue }"),
        "states": count("GRAPH wsbg:impressions { ?s a wsbv:State }"),
        "variants": count("GRAPH wsbg:impressions { ?s a wsbv:Variant }"),
        "tied": count("GRAPH wsbg:impressions { ?s ?p ?o . FILTER(?p IN (wsbv:inImpression, wsbv:inState)) }"),
        # The roles the collection's own records use; the bibliography's credits add more.
        "roles": count("GRAPH wsbg:data { ?s a bf:Role . FILTER(isIRI(?s)) }"),
        "book_credits": count(f"{book} {{ ?e a bf:Instance ; bf:contribution ?s }}"),
    }
    summary_html = (
        "<p>A catalogue of a collection of works by and about William S. Burroughs, published as linked data, "
        "together with every entry of Brian E. C. Schottlaender's bibliography <i>Anything But Routine</i>, "
        "version 5.0.</p>"
        f'<h2>The collection</h2><ul><li><a href="/data/Item">{counts["items"]:,} items</a>, '
        f'{counts["matched"]:,} of them matched to an edition in the bibliography</li>'
        f'<li><a href="/data/Agent">{counts["agents"]:,} agents</a>: people, publishers, booksellers and former owners</li>'
        f'<li><a href="/data/Place">{counts["places"]:,} places of publication</a></li>'
        f'<li><a href="/data/Role">{counts["roles"]:,} roles</a></li></ul>'
        f'<h2>The bibliography</h2><ul><li><a href="/data/Work">{counts["entries"]:,} entries</a> and '
        f'<a href="/data/Instance">{counts["editions"]:,} editions</a> in '
        f'<a href="/data/Instance/anything-but-routine-5.0"><i>Anything But Routine</i> 5.0</a>, each with its citation as printed '
        f'(<a href="/abr50">how the rendering was made</a>)</li>'
        f'<li>{counts["book_people"]:,} authors, editors, translators and other contributors, '
        f'{counts["book_publishers"]:,} publishers and {counts["book_places"]:,} places named in them, '
        "as the same records the collection uses where it has one</li>"
        f'<li>{counts["book_credits"]:,} credits read from its citations and notes: who edited, translated, '
        "introduced, illustrated, narrated or directed an edition</li>"
        f'<li><a href="/data/Series">{counts["series"]:,} limitation series</a> read from its notes, '
        f'{counts["in_series"]:,} copies in the collection tied to one</li>'
        f'<li><a href="/data/Impression">{counts["impressions"]:,} later printings</a>, '
        f'<a href="/data/Issue">{counts["issues"]:,} issues</a>, <a href="/data/State">{counts["states"]:,} states</a> '
        f'and <a href="/data/Variant">{counts["variants"]:,} variants</a> that its notes tell apart, '
        f'{counts["tied"]:,} copies in the collection tied to one</li>'
        f'<li>{counts["old_works"]:,} works and {counts["old_editions"]:,} editions described earlier under their '
        "version 4.0 numbers, each linked to the entry that replaces it</li></ul>"
        '<p><a href="/sparql">SPARQL endpoint</a> · <a href="/dumps/all.nq">Download everything (N-Quads)</a> · '
        '<a href="/.well-known/void">Dataset description (VoID)</a></p>')

    def rdf_response(quads, media_type, status=200, headers=None):
        fmt, _ = RDF_TYPES[media_type]
        return Response(st.serialize(quads, fmt), status_code=status,
                        media_type=media_type, headers=headers)

    # ---- SPARQL
    def run_query(query, accept, default_graphs, named_graphs):
        kwargs = {"prefixes": st.PREFIXES}
        if default_graphs:
            kwargs["default_graph"] = [ox.NamedNode(g) for g in default_graphs]
        else:
            kwargs["use_default_graph_as_union"] = True
        if named_graphs:
            kwargs["named_graphs"] = [ox.NamedNode(g) for g in named_graphs]
        result = store.query(query, **kwargs)
        if isinstance(result, ox.QueryTriples):
            media = negotiate(accept, TRIPLE_TYPES, "text/turtle")
            return result.serialize(format=RDF_TYPES[media][0]), media
        table = BOOLEAN_TYPES if isinstance(result, ox.QueryBoolean) else SOLUTION_TYPES
        media = negotiate(accept, list(table), "application/sparql-results+json")
        return result.serialize(format=table[media]), media

    async def sparql(request):
        params = request.query_params
        query, refused = params.get("query"), "update" in params
        graphs = (params.getlist("default-graph-uri"), params.getlist("named-graph-uri"))
        if request.method == "POST":
            ctype = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if ctype == "application/sparql-update":
                refused = True
            elif ctype == "application/sparql-query":
                query = (await request.body()).decode("utf-8", "replace")
            else:                                    # application/x-www-form-urlencoded
                form = urllib.parse.parse_qs((await request.body()).decode("utf-8", "replace"))
                query, refused = form.get("query", [query])[0], refused or "update" in form
                graphs = (graphs[0] + form.get("default-graph-uri", []),
                          graphs[1] + form.get("named-graph-uri", []))
        if refused:
            return PlainTextResponse("This endpoint is read-only: SPARQL Update is not available.\n", 403)
        accept = params.get("format") or request.headers.get("accept")
        if not query:
            if negotiate(accept, ["text/html", "text/turtle"], "text/turtle") == "text/html":
                shell = current_shell()
                if shell:
                    return shell_page(shell, "Queries · wsburroughs.link", SPARQL_FORM)
                return Response(page("SPARQL endpoint", SPARQL_FORM), media_type="text/html")
            return rdf_response(st.void_description(store), "text/turtle")
        request.state.query = query
        if len(query) > MAX_QUERY_CHARS:
            return PlainTextResponse(f"Query longer than {MAX_QUERY_CHARS} characters.\n", 413)
        if SERVICE.search(query):
            return PlainTextResponse("Federated queries (SERVICE) are not available on this endpoint.\n", 400)
        try:
            body, media = await asyncio.wait_for(
                run_in_threadpool(run_query, query, accept, *graphs), QUERY_TIMEOUT)
        except asyncio.TimeoutError:
            return PlainTextResponse(f"Query did not finish in {QUERY_TIMEOUT} seconds.\n", 503)
        except SyntaxError as e:
            return PlainTextResponse(f"Malformed query: {e}\n", 400)
        except (ValueError, OSError, RuntimeError) as e:
            return PlainTextResponse(f"Query failed: {e}\n", 500)
        return Response(body, media_type=media)

    # ---- resources
    def offer(path, ext, accept, quads, node):
        """Serve a described resource in the negotiated or requested representation."""
        media = EXTENSIONS[ext] if ext else negotiate(accept, ["text/html"] + list(RDF_TYPES), "text/turtle")
        location = f"{path}.{'html' if media == 'text/html' else RDF_TYPES[media][1]}"
        headers = {"Vary": "Accept", "Content-Location": location}
        if media == "text/html":
            shell = current_shell()
            if shell:
                title, body = resource_parts(node, quads, path, static_dir)
                return shell_page(shell, f"{title} · wsburroughs.link", body,
                                  st.serialize(quads, ox.RdfFormat.JSON_LD), headers=headers)
            return Response(resource_html(node, quads, path, static_dir), media_type="text/html", headers=headers)
        return rdf_response(quads, media, headers=headers)

    async def resource(request):
        path = "/" + request.path_params["path"]
        ext = None
        stem, dot, suffix = path.rpartition(".")
        if dot and suffix in EXTENSIONS and "/" not in suffix:
            path, ext = stem, suffix
        new = moved(path)
        if new:                                      # an address that was public under another name
            return RedirectResponse(new + ("." + ext if ext else ""), 301)
        accept = request.headers.get("accept")
        node = ox.NamedNode(st.BASE + path)
        quads = st.describe(store, node, labels=True)
        if not quads and path.count("/") == 2 and path.startswith("/data/"):      # /data/{Class}
            quads = st.members(store, st.BASE + path + "/")
        if not quads:
            wants_html = not ext and negotiate(accept, ["text/html", "text/turtle"], "text/turtle") == "text/html"
            shell = current_shell() if wants_html else None
            if shell:                                # let the application say so, with its navigation
                return shell_page(shell, "Not found · wsburroughs.link",
                                  f"<p>Nothing is known about {html.escape(node.value)}.</p>", status=404)
            return PlainTextResponse(f"Nothing is known about <{node.value}>.\n", 404)
        return offer(path, ext, accept, quads, node)

    async def home(request):
        accept = request.headers.get("accept")
        quads = st.void_description(store)
        if negotiate(accept, ["text/html"] + list(RDF_TYPES), "text/html") != "text/html":
            return offer("/index", None, accept, quads, st.DATASET)
        shell = current_shell()
        if shell:
            return shell_page(shell, "The William S. Burroughs Collection of Bradley P. Allen", summary_html)
        sizes = "".join(f"<tr><th><a href='/dumps/{n}.ttl'>{n}</a></th><td>{c:,} triples</td>"
                        f"<td>{html.escape(st.LAYER_TITLES[n])}</td></tr>" for n, c in st.sizes(store).items())
        body = (f"<h1>The William S. Burroughs Collection of Bradley P. Allen</h1>"
                f"<p>Prototype linked data service. Every <code>{st.BASE}/data/…</code> identifier resolves here "
                f"to HTML or RDF.</p><h2>Layers</h2><table>{sizes}</table>"
                f"<p>Everything: <a href='/dumps/all.nq'>N-Quads</a>, <a href='/dumps/all.trig'>TriG</a>. "
                f"Dataset description: <a href='/.well-known/void'>VoID</a>. "
                f"Item index for interfaces: <a href='/search-index.json'>search-index.json</a>.</p>")
        return Response(page("wsburroughs.link", body), media_type="text/html")

    async def app_page(request):                    # routes that exist only in the web application
        shell = current_shell()
        if not shell:
            return PlainTextResponse("The web application is not built: run `npm run build` in web/.\n", 404)
        return shell_page(shell, "The William S. Burroughs Collection of Bradley P. Allen", "")

    async def old_report(request):                  # the Datasette site's one custom page
        return RedirectResponse("/", 302)

    async def namespace_root(request):
        """/data is where every identifier lives but names nothing itself (and was the old
        site's database page). Send it to the dataset, which describes what is under it."""
        return RedirectResponse("/", 303)

    async def void(request):
        return rdf_response(st.void_description(store), "text/turtle")

    async def graph_dump(request):
        name = MOVED_LAYERS.get(request.path_params["name"], request.path_params["name"])
        if name not in st.LAYERS:
            return PlainTextResponse("No such graph.\n", 404)
        return RedirectResponse(f"/dumps/{name}.ttl", 303)

    async def old_dump(request):                    # /dumps/units.ttl, as release 0.5 named it
        return RedirectResponse("/dumps/series.ttl", 301)

    async def index_file(request):
        path = built_dir / "search-index.json"
        if not path.exists():
            return PlainTextResponse("Not built yet: run `python -m publish build`.\n", 404)
        return FileResponse(path, media_type="application/json")

    async def favicon(request):
        # Browsers ask for this address by name, whatever the page. Typed here: Linux images do not know .ico.
        path = static_dir / "favicon.ico"
        if not path.exists():
            return PlainTextResponse("No icon.\n", 404)
        return FileResponse(path, media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})

    routes = [
        Route("/", home),
        Route("/favicon.ico", favicon),
        Route("/sparql", sparql, methods=["GET", "POST"]),
        Route("/.well-known/void", void),
        Route("/search-index.json", index_file),
        Route("/graph/{name}", graph_dump),
        Mount("/static", StaticFiles(directory=static_dir, check_dir=False)),
        Route("/dumps/units.ttl", old_dump),
        Mount("/dumps", StaticFiles(directory=built_dir / "dumps", check_dir=False)),
        Mount("/assets", StaticFiles(directory=web_dir / "assets", check_dir=False)),
        Route("/about", app_page),
        Route("/item-summary-report", old_report),
        Route("/item-summary-report/", old_report),
        Route("/data", namespace_root),
        Route("/data/", namespace_root),
        Route("/{path:path}", resource),
    ]
    app = Starlette(routes=routes, middleware=[
        Middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST", "OPTIONS"],
                   allow_headers=["*"], expose_headers=["Content-Location"]),
        Middleware(AccessLog),
        # Lists, the item index and query results are text of a few hundred kilobytes each: the
        # agents list moved 1.3 MB uncompressed. Anything under 4 kB (a thumbnail) is left alone.
        Middleware(GZipMiddleware, minimum_size=4096),
    ])
    app.state.store = store
    return app


class AccessLog:
    """Log one JSON object per request: what was asked, what came back, how long it took."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started, info = time.time(), {"status": 0, "bytes": 0}
        scope.setdefault("state", {})

        async def wrapped(message):
            if message["type"] == "http.response.start":
                info["status"] = message["status"]
            elif message["type"] == "http.response.body":
                info["bytes"] += len(message.get("body", b""))
            await send(message)

        try:
            await self.app(scope, receive, wrapped)
        finally:
            headers = {k.decode("latin-1"): v.decode("latin-1") for k, v in scope.get("headers", [])}
            entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
                     "method": scope["method"], "path": scope["path"], "accept": headers.get("accept", ""),
                     "status": info["status"], "bytes": info["bytes"],
                     "ms": round((time.time() - started) * 1000, 1)}
            query = scope["state"].get("query")
            if query:
                entry["query_sha1"] = hashlib.sha1(query.encode()).hexdigest()[:12]
                entry["query"] = query[:2000]
            log.info(json.dumps(entry, ensure_ascii=False))
