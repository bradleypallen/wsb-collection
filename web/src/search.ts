// Search and faceting over the item index. Pure functions: no React, no network.
import type { IndexItem } from "./api";

export const FACETS = ["decade", "feature", "copy", "signed", "owner", "publisher", "place", "contributor"] as const;
export type Facet = (typeof FACETS)[number];

export const FACET_TITLES: Record<Facet, string> = {
  decade: "Decade",
  feature: "Recorded about the copy",
  copy: "Kind of copy",
  signed: "Signed by",
  owner: "Former owner",
  publisher: "Publisher",
  place: "Place of publication",
  contributor: "Contributor",
};

/** Evidence facets, in the words a reader would use. */
export const FEATURE_LABELS: Record<string, string> = {
  signature: "Signed",
  inscription: "Inscribed",
  limitation: "Limitation statement",
  copy_type: "Kind of copy named",
  ownership: "Former owner named",
  acquisition: "Acquisition recorded",
  annotation: "Marked or annotated",
  laid_in: "Laid-in material",
  housing: "Housing or jacket",
  condition: "Condition noted",
  dealer_description: "Dealer description",
};

export const SORTS = { date: "Oldest first", "date-desc": "Newest first", title: "Title" } as const;
export type Sort = keyof typeof SORTS;

export interface Filters {
  q: string;
  sort: Sort;
  selected: Record<Facet, string[]>;
}

export function emptyFilters(): Filters {
  return { q: "", sort: "date", selected: Object.fromEntries(FACETS.map((f) => [f, []])) as unknown as Filters["selected"] };
}

export function facetValues(item: IndexItem, facet: Facet): string[] {
  switch (facet) {
    case "decade":
      return item.year == null ? [] : [`${Math.floor(item.year / 10) * 10}s`];
    case "feature":
      return item.features;
    case "copy":
      return item.copy_types;
    case "signed":
      return item.signed_by;
    case "owner":
      return item.owners;
    case "publisher":
      return item.publishers;
    case "place":
      return item.places;
    case "contributor":
      return item.contributors;
  }
}

/** Lower case, without diacritics or punctuation, so "Pelieu" finds "Pélieu". */
export function fold(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
}

export function tokens(q: string): string[] {
  return fold(q).split(" ").filter(Boolean);
}

const haystacks = new WeakMap<IndexItem, { title: string; all: string }>();

function haystack(item: IndexItem) {
  let h = haystacks.get(item);
  if (!h) {
    const title = ` ${fold(item.title)} `;
    const rest = [item.note ?? "", item.date ?? "", ...item.publishers, ...item.places, ...item.contributors,
      ...item.signed_by, ...item.owners, ...item.copy_types, ...item.abr50.map((e) => e.number)];
    h = { title, all: `${title}${fold(rest.join(" "))} ` };
    haystacks.set(item, h);
  }
  return h;
}

/** Every word of the query must appear, as the start of a word, somewhere in the record. */
export function matchesQuery(item: IndexItem, words: string[]): boolean {
  const { all } = haystack(item);
  return words.every((w) => all.includes(` ${w}`));
}

function titleHits(item: IndexItem, words: string[]): number {
  const { title } = haystack(item);
  return words.filter((w) => title.includes(` ${w}`)).length;
}

/** Items passing the query and every facet except, optionally, one (for that facet's own counts). */
export function filterItems(items: IndexItem[], filters: Filters, except?: Facet): IndexItem[] {
  const words = tokens(filters.q);
  const active = FACETS.filter((f) => f !== except && filters.selected[f].length > 0);
  return items.filter((item) => {
    if (words.length && !matchesQuery(item, words)) return false;
    // Within a facet any selected value will do; across facets all must hold.
    return active.every((f) => {
      const values = facetValues(item, f);
      return filters.selected[f].some((v) => values.includes(v));
    });
  });
}

export function sortItems(items: IndexItem[], sort: Sort, q = ""): IndexItem[] {
  const words = tokens(q);
  const byDate = (a: IndexItem, b: IndexItem) => (a.date ?? "9999").localeCompare(b.date ?? "9999") || a.id.localeCompare(b.id);
  const byTitle = (a: IndexItem, b: IndexItem) => fold(a.title).localeCompare(fold(b.title)) || byDate(a, b);
  const order = sort === "title" ? byTitle : sort === "date-desc" ? (a: IndexItem, b: IndexItem) => byDate(b, a) : byDate;
  // With a query, records that match in the title come first; the chosen order breaks ties.
  return [...items].sort((a, b) => (words.length ? titleHits(b, words) - titleHits(a, words) : 0) || order(a, b));
}

export interface FacetCount {
  value: string;
  count: number;
  selected: boolean;
}

/** Values of one facet among the items that pass everything else, so a choice never hides its siblings. */
export function facetCounts(items: IndexItem[], filters: Filters, facet: Facet): FacetCount[] {
  const counts = new Map<string, number>();
  for (const item of filterItems(items, filters, facet)) {
    for (const v of facetValues(item, facet)) counts.set(v, (counts.get(v) ?? 0) + 1);
  }
  for (const v of filters.selected[facet]) if (!counts.has(v)) counts.set(v, 0);
  const rows = [...counts].map(([value, count]) => ({ value, count, selected: filters.selected[facet].includes(value) }));
  if (facet === "decade") return rows.sort((a, b) => a.value.localeCompare(b.value));
  return rows.sort((a, b) => b.count - a.count || a.value.localeCompare(b.value));
}

export function facetLabel(facet: Facet, value: string): string {
  return facet === "feature" ? (FEATURE_LABELS[value] ?? value) : value;
}

// ---- the address bar holds the whole search, so a result list can be linked to
export function fromParams(params: URLSearchParams): Filters {
  const filters = emptyFilters();
  filters.q = params.get("q") ?? "";
  const sort = params.get("sort");
  if (sort && sort in SORTS) filters.sort = sort as Sort;
  for (const f of FACETS) filters.selected[f] = params.getAll(f);
  return filters;
}

export function toParams(filters: Filters): URLSearchParams {
  const params = new URLSearchParams();
  if (filters.q.trim()) params.set("q", filters.q);
  if (filters.sort !== "date") params.set("sort", filters.sort);
  for (const f of FACETS) for (const v of filters.selected[f]) params.append(f, v);
  return params;
}

export function toggle(filters: Filters, facet: Facet, value: string): Filters {
  const current = filters.selected[facet];
  const next = current.includes(value) ? current.filter((v) => v !== value) : [...current, value];
  return { ...filters, selected: { ...filters.selected, [facet]: next } };
}

export function activeCount(filters: Filters): number {
  return FACETS.reduce((n, f) => n + filters.selected[f].length, 0);
}
