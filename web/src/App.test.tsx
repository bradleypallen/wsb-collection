import { renderToString } from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { App, withoutHtml } from "./App";

// What the application shows at an address before anything is fetched: which page the router
// chose, and that the page renders at all. Effects do not run here, so no request is made.
const page = (path: string) =>
  renderToString(
    <MemoryRouter initialEntries={[path]}>
      <App />
    </MemoryRouter>,
  );
const NOT_FOUND = "Nothing is published at this address";

describe("the application's pages", () => {
  it("has a page for the rendering of the bibliography", () => {
    // Until 5 December 2026 /abr50 had no route, and every link to the bibliography said "Not found".
    const html = page("/abr50");
    expect(html).toContain("as linked data");
    expect(html).toContain("It is not the bibliography.");
    expect(html).not.toContain(NOT_FOUND);
  });

  it("sends a link to the bibliography to its own record, not to the rendering", () => {
    expect(page("/abr50")).toContain('href="/data/Instance/anything-but-routine-5.0"');
  });

  it("has a page for the bibliography's record, for a work, for a list and for About", () => {
    // Before anything is fetched a record's page says it is loading; that is a page, not "Not found".
    for (const path of ["/data/Instance/anything-but-routine-5.0", "/data/Work/abr50-i12", "/data/Instance", "/about"]) {
      const html = page(path);
      expect(html, path).toMatch(/<main|Loading/);
      expect(html, path).not.toContain(NOT_FOUND);
    }
  });

  it("says so at an address it has no page for", () => {
    expect(page("/no-such-page")).toContain(NOT_FOUND);
    expect(page("/abr50/more")).toContain(NOT_FOUND);
  });

  it("reads an address that ends .html as the address without it", () => {
    expect(withoutHtml("/abr50.html")).toBe("/abr50");
    expect(withoutHtml("/data/Instance/abr50-a1a.html")).toBe("/data/Instance/abr50-a1a");
    expect(withoutHtml("/data/Instance/abr50-g89.2.html")).toBe("/data/Instance/abr50-g89.2");
    expect(withoutHtml("/vocab/Impression.html")).toBe("/vocab/Impression");
    // An entry's own number can hold a full stop, and nothing else is taken for an extension.
    for (const path of ["/abr50", "/data/Instance/abr50-g89.2", "/data/Work", "/about.html", "/", "/data/.html"]) {
      expect(withoutHtml(path), path).toBeNull();
    }
    // The page at such an address is not rendered under the wrong name: the router is sent on.
    expect(page("/abr50.html")).not.toContain("<main");
  });
});
