import { Graph } from "./rdf";

/** Empty in production, where the app is served by the data service itself. */
export const API: string = import.meta.env.VITE_API_BASE ?? "";

/** An edition in the current bibliography (Anything But Routine 5.0) that an item's edition became. */
export interface BibEntry {
  path: string;
  number: string;
  title: string;
}

export interface IndexItem {
  id: string;
  path: string;
  title: string;
  date: string | null;
  year: number | null;
  note: string | null;
  instance: string | null;
  classification: string[];
  thumbnail: string | null;
  publishers: string[];
  places: string[];
  contributors: string[];
  signed_by: string[];
  owners: string[];
  features: string[];
  copy_types: string[];
  abr50: BibEntry[];
  // The limitation series the copy belongs to, where its note picks out exactly one.
  series: { path: string; label: string }[];
  // The printing the copy is of and the state it shows, where its note says so and the
  // bibliography's notes name exactly one that answers.
  impression: { path: string; label: string }[];
  state: { path: string; label: string }[];
}

let indexPromise: Promise<IndexItem[]> | undefined;

/** Every item in the collection, loaded once. Small enough to search in memory. */
export function loadIndex(): Promise<IndexItem[]> {
  indexPromise ??= fetch(`${API}/search-index.json`).then((r) => {
    if (!r.ok) throw new Error(`The item index could not be loaded (HTTP ${r.status}).`);
    return r.json() as Promise<IndexItem[]>;
  });
  indexPromise.catch(() => (indexPromise = undefined));
  return indexPromise;
}

const docs = new Map<string, Promise<Graph | null>>();

/** The linked data document for a resource path, or null when the service knows nothing about it. */
export function fetchDoc(path: string): Promise<Graph | null> {
  let doc = docs.get(path);
  if (!doc) {
    doc = fetch(`${API}${path}.jsonld`, { headers: { Accept: "application/ld+json" } }).then(async (r) => {
      if (r.status === 404) return null;
      if (!r.ok) throw new Error(`${path} could not be loaded (HTTP ${r.status}).`);
      return Graph.fromJsonLd(await r.json());
    });
    doc.catch(() => docs.delete(path));
    docs.set(path, doc);
  }
  return doc;
}

export interface Binding {
  type: "uri" | "literal" | "bnode";
  value: string;
  datatype?: string;
  "xml:lang"?: string;
}
export interface SelectResult {
  vars: string[];
  rows: Record<string, Binding | undefined>[];
}

/** Run a SELECT against the public endpoint. Common prefixes are predefined by the service. */
export async function select(query: string, signal?: AbortSignal): Promise<SelectResult> {
  const r = await fetch(`${API}/sparql`, {
    method: "POST",
    headers: { "Content-Type": "application/sparql-query", Accept: "application/sparql-results+json" },
    body: query,
    signal,
  });
  if (!r.ok) throw new Error((await r.text()).trim() || `The query failed (HTTP ${r.status}).`);
  const json = await r.json();
  if (typeof json.boolean === "boolean") {
    return { vars: ["result"], rows: [{ result: { type: "literal", value: String(json.boolean) } }] };
  }
  return { vars: json.head?.vars ?? [], rows: json.results?.bindings ?? [] };
}

/** Rows as plain strings, for queries whose shape the caller already knows. */
export async function rows(query: string, signal?: AbortSignal): Promise<Record<string, string | undefined>[]> {
  const result = await select(query, signal);
  return result.rows.map((row) => Object.fromEntries(Object.entries(row).map(([k, v]) => [k, v?.value])));
}

export function queryUrl(query: string, format: string): string {
  return `${API}/sparql?query=${encodeURIComponent(query)}&format=${encodeURIComponent(format)}`;
}
