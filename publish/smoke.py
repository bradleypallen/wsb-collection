"""Check a running copy of the service from the outside. Standard library only.

  python publish/smoke.py http://127.0.0.1:8000
  python publish/smoke.py https://candidate---wsb-collection-xxxxx.a.run.app

Exits non-zero if any check fails, so a deployment can refuse to send traffic to a
revision that starts but does not serve the dataset. Every check is printed.
"""
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request

ITEM = "/data/Item/naked-lunch-1"
EDITION = "/data/Instance/abr50-a1a"           # Junkie, Ace Books, 1953: the first edition listed
BROWSER = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
COUNT = "SELECT (COUNT(?i) AS ?n) WHERE { ?i a bf:Item }"


def fetch(base, path, accept="*/*", data=None, content_type=None):
    headers = {"Accept": accept, "User-Agent": "wsb-collection-smoke/1"}
    if content_type:
        headers["Content-Type"] = content_type
    req = urllib.request.Request(base + path, data=data, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.headers.get("Content-Type", ""), r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type", ""), e.read()


def run(base):
    base = base.rstrip("/")
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(f"{'ok  ' if ok else 'FAIL'} {name}{' — ' + str(detail) if detail else ''}")

    status, ctype, body = fetch(base, ITEM, "text/turtle")
    check("an item URI returns Turtle", status == 200 and ctype.startswith("text/turtle") and b"Naked Lunch" in body,
          f"{status} {ctype}")

    status, ctype, body = fetch(base, ITEM, BROWSER)
    text = body.decode("utf-8", "replace")
    check("a browser gets a page for the same URI", status == 200 and ctype.startswith("text/html") and "Naked Lunch" in text,
          f"{status} {ctype}")
    check("that page is the web application", '<div id="root">' in text and "/assets/" in text,
          "the web application is not in the image" if "/assets/" not in text else "")

    status, ctype, body = fetch(base, "/search-index.json")
    index = json.loads(body) if status == 200 else []
    check("the item index loads", status == 200 and len(index) > 0, f"{status}, {len(index)} items")

    status, ctype, body = fetch(base, "/sparql?" + urllib.parse.urlencode({"query": COUNT}),
                                "application/sparql-results+json")
    count = int(json.loads(body)["results"]["bindings"][0]["n"]["value"]) if status == 200 else -1
    check("SPARQL counts the same items as the index", count == len(index) and count > 0, f"{count} vs {len(index)}")

    status, _, _ = fetch(base, "/sparql", data=urllib.parse.urlencode({"update": "DELETE WHERE { ?s ?p ?o }"}).encode(),
                         content_type="application/x-www-form-urlencoded")
    check("SPARQL Update is refused", status == 403, status)

    status, _, body = fetch(base, "/sparql?" + urllib.parse.urlencode({"query": COUNT}), "application/sparql-results+json")
    after = int(json.loads(body)["results"]["bindings"][0]["n"]["value"]) if status == 200 else -1
    check("the data is unchanged after the refused update", after == count, f"{after} vs {count}")

    for path, expect in (("/.well-known/void", b"sparqlEndpoint"), ("/dumps/all.nq", b"wsburroughs.link"),
                         ("/static/thumbnail/naked-lunch-1.jpg", b""), ("/favicon.ico", b""),
                         ("/static/apple-touch-icon.png", b"PNG")):
        status, ctype, body = fetch(base, path)
        check(f"{path} is served", status == 200 and expect in body and len(body) > 0, f"{status}, {len(body)} bytes")

    status, ctype, body = fetch(base, EDITION, "text/turtle")
    check("an edition of the bibliography returns Turtle with its citation",
          status == 200 and ctype.startswith("text/turtle") and b"bibliographicCitation" in body, f"{status} {ctype}")

    # Junkie was published by Ace Books, which the collection also records: one resource for both.
    check("that edition names its publisher as a resource the collection shares",
          b"Agent/ace-books" in body or b"wsba:ace-books" in body, "Agent/ace-books")

    # A state the bibliography's notes tell apart has an address, with the point in the note's words.
    status, ctype, body = fetch(base, "/data/State/abr50-a1c.1", "text/turtle")
    check("a state named in a note of the bibliography resolves with its point",
          status == 200 and "cover price".encode() in body, f"{status} {ctype}")

    # The bibliography itself has a record, which says where it is published; /abr50 is its rendering here.
    status, ctype, body = fetch(base, "/data/Instance/anything-but-routine-5.0", "text/turtle")
    check("the bibliography's own record says where it is published",
          status == 200 and ctype.startswith("text/turtle") and b"escholarship.org/uc/item/61h5s0mr" in body
          and b"electronicLocator" in body, f"{status} {ctype}")

    # /abr50 is under neither /data nor /vocab, so the application needs a page of its own for it.
    # Until release 0.20 it had none: the service answered and the browser was told "Not found".
    # Only the application's script can say whether it has the route, so the script is read.
    status, ctype, body = fetch(base, "/abr50", BROWSER)
    shell = body.decode("utf-8", "replace")
    check("a browser gets a page for the rendering of the bibliography",
          status == 200 and ctype.startswith("text/html") and "Anything But Routine" in shell, f"{status} {ctype}")
    script = re.search(r'<script[^>]+src="(/assets/[^"]+\.js)"', shell)
    if script:
        status, _, body = fetch(base, script.group(1))
        check("the web application has a route for that address",
              status == 200 and re.search(rb'path:\s*"/abr50"', body) is not None, f"{status} {script.group(1)}")
    else:
        check("the web application has a route for that address", False, "the page names no script")

    matched = sum(1 for record in index if record.get("abr50"))
    check("items are matched to the bibliography", matched > 0, f"{matched} of {len(index)}")

    status, _, body = fetch(base, "/dumps/abr50.ttl")
    check("/dumps/abr50.ttl is served", status == 200 and len(body) > 1_000_000, f"{status}, {len(body)} bytes")

    status, _, _ = fetch(base, "/data/Item/no-such-item", "text/turtle")
    check("an unknown URI is a 404", status == 404, status)
    return all(results)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.exit(0 if run(sys.argv[1]) else 1)
