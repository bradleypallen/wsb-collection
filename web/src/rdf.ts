// A small reader for the JSON-LD documents the service returns for a resource URI.
// They are flat, expanded JSON-LD: an array of node objects keyed by full predicate IRIs,
// where the same @id can appear more than once.

export const BASE = "https://wsburroughs.link";

export const NS = {
  rdf: "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
  rdfs: "http://www.w3.org/2000/01/rdf-schema#",
  xsd: "http://www.w3.org/2001/XMLSchema#",
  owl: "http://www.w3.org/2002/07/owl#",
  dc: "http://purl.org/dc/elements/1.1/",
  dcterms: "http://purl.org/dc/terms/",
  skos: "http://www.w3.org/2004/02/skos/core#",
  foaf: "http://xmlns.com/foaf/0.1/",
  void: "http://rdfs.org/ns/void#",
  prov: "http://www.w3.org/ns/prov#",
  bf: "http://id.loc.gov/ontologies/bibframe/",
  bflc: "http://id.loc.gov/ontologies/bflc/",
  rel: "http://id.loc.gov/vocabulary/relators/",
  arm: "https://w3id.org/arm/core/ontology/0.1/",
  arma: "https://w3id.org/arm/activity/ontology/0.1/",
  armc: "https://w3id.org/arm/custodial_history/ontology/0.1/",
  rbprov: "https://w3id.org/arm/core/vocabularies/rbms_provenance/",
  wd: "http://www.wikidata.org/entity/",
  wsbv: `${BASE}/vocab/`,
  wsbg: `${BASE}/graph/`,
  wsbit: `${BASE}/data/Item/`,
  wsbi: `${BASE}/data/Instance/`,
  wsbw: `${BASE}/data/Work/`,
  wsba: `${BASE}/data/Agent/`,
  wsbp: `${BASE}/data/Place/`,
  wsbr: `${BASE}/data/Role/`,
  wsbc: `${BASE}/data/Classification/`,
} as const;

const BY_LENGTH = Object.entries(NS).sort((a, b) => b[1].length - a[1].length);

export const RDF_TYPE = NS.rdf + "type";
const NAME_PREDICATES = [NS.rdfs + "label", NS.dc + "title", NS.skos + "prefLabel", NS.dcterms + "title"];

export type Term =
  | { kind: "iri"; value: string }
  | { kind: "bnode"; value: string }
  | { kind: "literal"; value: string; datatype?: string; lang?: string };

/** `bf:Item` for a known namespace, the IRI itself otherwise. */
export function compact(iri: string): string {
  for (const [prefix, ns] of BY_LENGTH) {
    if (iri.startsWith(ns) && !iri.slice(ns.length).includes("/")) return `${prefix}:${iri.slice(ns.length)}`;
  }
  return iri;
}

export function localName(iri: string): string {
  const cut = Math.max(iri.lastIndexOf("/"), iri.lastIndexOf("#"));
  return iri.slice(cut + 1);
}

/** "statedEditionSize" and "SignerActivity" as words. */
export function humanize(name: string): string {
  return name
    .replace(/_/g, " ")
    .replace(/([a-z0-9])([A-Z])/g, "$1 $2")
    .toLowerCase();
}

/** The path on this site for one of the dataset's own IRIs, or null for an outside one. */
export function pathOf(iri: string): string | null {
  return iri.startsWith(BASE + "/") ? iri.slice(BASE.length) : null;
}

export function iriOf(path: string): string {
  return BASE + path;
}

type JsonLdValue = { "@id"?: string; "@value"?: unknown; "@type"?: string; "@language"?: string };

export class Graph {
  private readonly bySubject = new Map<string, Map<string, Term[]>>();

  static fromJsonLd(doc: unknown): Graph {
    const g = new Graph();
    if (!Array.isArray(doc)) return g;
    for (const node of doc as Record<string, unknown>[]) {
      const s = node["@id"];
      if (typeof s !== "string") continue;
      for (const [p, values] of Object.entries(node)) {
        if (p === "@id") continue;
        if (p === "@type") {
          for (const t of [values].flat()) if (typeof t === "string") g.add(s, RDF_TYPE, { kind: "iri", value: t });
          continue;
        }
        for (const v of [values].flat() as JsonLdValue[]) {
          if (v == null || typeof v !== "object") continue;
          if (typeof v["@id"] === "string") {
            g.add(s, p, { kind: v["@id"].startsWith("_:") ? "bnode" : "iri", value: v["@id"] });
          } else if ("@value" in v) {
            g.add(s, p, { kind: "literal", value: String(v["@value"]), datatype: v["@type"], lang: v["@language"] });
          }
        }
      }
    }
    return g;
  }

  add(s: string, p: string, o: Term): void {
    let props = this.bySubject.get(s);
    if (!props) this.bySubject.set(s, (props = new Map()));
    let values = props.get(p);
    if (!values) props.set(p, (values = []));
    if (!values.some((v) => v.kind === o.kind && v.value === o.value)) values.push(o);
  }

  get size(): number {
    return this.bySubject.size;
  }

  has(s: string): boolean {
    return this.bySubject.has(s);
  }

  subjects(): string[] {
    return [...this.bySubject.keys()];
  }

  /** Predicates of a subject with their values, in a stable order. */
  props(s: string): [string, Term[]][] {
    return [...(this.bySubject.get(s) ?? [])].sort((a, b) => a[0].localeCompare(b[0]));
  }

  out(s: string, p: string): Term[] {
    return this.bySubject.get(s)?.get(p) ?? [];
  }

  first(s: string, p: string): Term | undefined {
    return this.out(s, p)[0];
  }

  text(s: string, p: string): string | undefined {
    return this.out(s, p).find((t) => t.kind === "literal")?.value;
  }

  refs(s: string, p: string): string[] {
    return this.out(s, p)
      .filter((t) => t.kind !== "literal")
      .map((t) => t.value);
  }

  types(s: string): string[] {
    return this.refs(s, RDF_TYPE);
  }

  isA(s: string, type: string): boolean {
    return this.types(s).includes(type);
  }

  /** A display name, if the document carries one. */
  label(s: string): string | undefined {
    for (const p of NAME_PREDICATES) {
      const v = this.text(s, p);
      if (v) return v;
    }
    return undefined;
  }

  /** Statements in the document that point at a resource. */
  inbound(o: string): { s: string; p: string }[] {
    const hits: { s: string; p: string }[] = [];
    for (const [s, props] of this.bySubject) {
      for (const [p, values] of props) {
        if (values.some((v) => v.kind !== "literal" && v.value === o)) hits.push({ s, p });
      }
    }
    return hits;
  }
}

/** "abr50-a26b" is entry A26b of version 5.0; anything else has no number to show. */
export function bibliographyNumber(path: string): string {
  // A limitation series, an impression, an issue, a state or a variant is addressed under its
  // edition: /data/Series/abr50-a2j.numbered-500 and /data/State/abr50-a1c.1 are in A2j and A1c.
  // An entry's own number can hold a full stop (G89.2), so only the last part is taken off, and only there.
  const m = path.replace(/(\/data\/(?:Series|Impression|Issue|State|Variant)\/[^/]+)\.[^/.]+$/, "$1").match(/\/abr(40|50)-([a-i])([0-9][^/]*)$/);
  if (!m) return "";
  return `${m[2].toUpperCase()}${m[3]}${m[1] === "40" ? " (4.0)" : ""}`;
}
