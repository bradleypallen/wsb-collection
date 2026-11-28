import { describe, expect, it } from "vitest";
import type { IndexItem } from "./api";
import { bibliographyNumber } from "./rdf";
import { emptyFilters, facetCounts, filterItems, fold, fromParams, sortItems, toggle, toParams } from "./search";

function item(over: Partial<IndexItem>): IndexItem {
  return {
    id: "x", path: "/data/Item/x", title: "Untitled", date: null, year: null, note: null, instance: null,
    classification: [], thumbnail: null, publishers: [], places: [], contributors: [], signed_by: [],
    owners: [], features: [], copy_types: [], abr50: [], series: [], impression: [], state: [], ...over,
  };
}

const items = [
  item({ id: "a", title: "Naked Lunch", date: "1962", year: 1962, publishers: ["Grove Press"], places: ["New York"],
    features: ["signature"], signed_by: ["William S. Burroughs"], note: "First American. Signed by Burroughs." }),
  item({ id: "b", title: "The Naked Lunch", date: "1959", year: 1959, publishers: ["Olympia Press"], places: ["Paris"] }),
  item({ id: "c", title: "William Burroughs, Claude Pélieu, Bob Kaufman", date: "1967", year: 1967,
    features: ["signature", "limitation"], signed_by: ["Claude Pélieu"], note: "Mentions lunch once." }),
];

const withQuery = (q: string) => ({ ...emptyFilters(), q });

describe("query", () => {
  it("needs every word, matched at the start of a word", () => {
    expect(filterItems(items, withQuery("naked grove")).map((i) => i.id)).toEqual(["a"]);
    expect(filterItems(items, withQuery("aked")).length).toBe(0);
    expect(filterItems(items, withQuery("nak lun")).map((i) => i.id)).toEqual(["a", "b"]);
  });

  it("ignores case, accents and punctuation", () => {
    expect(fold("Pélieu, Claude")).toBe("pelieu claude");
    expect(filterItems(items, withQuery("PELIEU")).map((i) => i.id)).toEqual(["c"]);
  });

  it("searches notes, publishers and signers as well as titles", () => {
    expect(filterItems(items, withQuery("olympia")).map((i) => i.id)).toEqual(["b"]);
    expect(filterItems(items, withQuery("american")).map((i) => i.id)).toEqual(["a"]);
  });

  it("puts title matches ahead of matches elsewhere", () => {
    const hits = filterItems(items, withQuery("lunch"));
    expect(sortItems(hits, "date", "lunch").map((i) => i.id)).toEqual(["b", "a", "c"]);
  });
});

describe("facets", () => {
  it("combines values within a facet with OR and facets with AND", () => {
    let f = toggle(toggle(emptyFilters(), "decade", "1950s"), "decade", "1960s");
    expect(filterItems(items, f).map((i) => i.id)).toEqual(["a", "b", "c"]);
    f = toggle(f, "feature", "signature");
    expect(filterItems(items, f).map((i) => i.id)).toEqual(["a", "c"]);
  });

  it("counts a facet without its own selection, so siblings stay visible", () => {
    const f = toggle(emptyFilters(), "decade", "1950s");
    expect(facetCounts(items, f, "decade")).toEqual([
      { value: "1950s", count: 1, selected: true },
      { value: "1960s", count: 2, selected: false },
    ]);
    expect(facetCounts(items, f, "publisher")).toEqual([{ value: "Olympia Press", count: 1, selected: false }]);
  });

  it("keeps a selected value listed when nothing matches it any more", () => {
    const f = { ...toggle(emptyFilters(), "signed", "Claude Pélieu"), q: "grove" };
    expect(facetCounts(items, f, "signed")).toContainEqual({ value: "Claude Pélieu", count: 0, selected: true });
  });

  it("toggles a value off again", () => {
    const f = toggle(toggle(emptyFilters(), "place", "Paris"), "place", "Paris");
    expect(f.selected.place).toEqual([]);
  });
});

describe("sorting", () => {
  it("orders by date, newest first, or title", () => {
    expect(sortItems(items, "date").map((i) => i.id)).toEqual(["b", "a", "c"]);
    expect(sortItems(items, "date-desc").map((i) => i.id)).toEqual(["c", "a", "b"]);
    expect(sortItems(items, "title").map((i) => i.id)).toEqual(["a", "b", "c"]);
  });
});

describe("address bar", () => {
  it("round-trips a search", () => {
    const f = { ...toggle(toggle(emptyFilters(), "signed", "Brion Gysin"), "decade", "1970s"), q: "third mind", sort: "title" as const };
    expect(fromParams(toParams(f))).toEqual(f);
  });

  it("leaves defaults out and ignores an unknown sort", () => {
    expect(toParams(emptyFilters()).toString()).toBe("");
    expect(fromParams(new URLSearchParams("sort=sideways")).sort).toBe("date");
  });
});

describe("bibliography numbers", () => {
  it("finds a copy by the number its edition has in the current bibliography", () => {
    const held = [
      ...items,
      item({ id: "d", title: "Ghost of Chance", abr50: [{ path: "/data/Instance/abr50-a64b", number: "A64b", title: "Ghost of Chance" }] }),
    ];
    expect(filterItems(held, withQuery("a64b")).map((i) => i.id)).toEqual(["d"]);
  });

  it("reads the number out of an address", () => {
    expect(bibliographyNumber("https://wsburroughs.link/data/Instance/abr50-a64b")).toBe("A64b");
    expect(bibliographyNumber("/data/Instance/abr50-g89.2")).toBe("G89.2");
    expect(bibliographyNumber("/data/Work/abr50-b26-2")).toBe("B26-2");
    // What a note tells apart within an edition is addressed under it, and carries its number.
    expect(bibliographyNumber("/data/Series/abr50-a2j.numbered-500")).toBe("A2j");
    expect(bibliographyNumber("/data/State/abr50-a1c.1")).toBe("A1c");
    expect(bibliographyNumber("/data/Impression/abr50-g89.2.1970")).toBe("G89.2");
    expect(bibliographyNumber("/data/Instance/abr40-a66b")).toBe("A66b (4.0)");
    expect(bibliographyNumber("/data/Agent/grove-press")).toBe("");
  });
});
