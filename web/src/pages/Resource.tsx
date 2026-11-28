import { useMemo } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchDoc, loadIndex, rows, type IndexItem } from "../api";
import { Await, DataLinks, ItemRow, Ref, Value } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE, Graph, NS, RDF_TYPE, compact, humanize, localName, type Term } from "../rdf";

const WSBV = NS.wsbv;
const EXACT = NS.skos + "exactMatch";
const CLOSE = NS.skos + "closeMatch";
const NAMES = new Set([NS.rdfs + "label", NS.dc + "title"]);

// Every way an item can be connected to another resource, with a word for the connection.
// One query serves agents, places, works, editions, sections and rare-book terms.
const relatedQuery = (iri: string) => `
SELECT DISTINCT ?item ?rel WHERE {
  {
    ?item bf:itemOf ?i . { ?i bf:contribution ?c } UNION { ?i bf:instanceOf/bf:contribution ?c }
    ?c bf:agent <${iri}> . OPTIONAL { ?c bf:role/rdfs:label ?role }
    BIND(COALESCE(?role, "contributor") AS ?rel)
  }
  UNION { ?item bf:itemOf/bf:provisionActivity/bf:agent <${iri}> . BIND("publisher" AS ?rel) }
  UNION { ?item bf:itemOf/bf:provisionActivity/bf:place <${iri}> . BIND("place of publication" AS ?rel) }
  UNION { ?item bf:itemOf <${iri}> . BIND("copy of this edition" AS ?rel) }
  UNION { ?item bf:itemOf/bf:instanceOf <${iri}> . BIND("copy of this work" AS ?rel) }
  UNION { ?item bf:itemOf/bf:classification/rdfs:subClassOf* <${iri}> . BIND("in this section" AS ?rel) }
  UNION { ?item bf:genreForm <${iri}> . BIND("described with this term" AS ?rel) }
  UNION { ?item bf:heldBy <${iri}> . BIND("holder" AS ?rel) }
  UNION {
    GRAPH wsbg:evidence { ?a bf:agent|prov:wasAttributedTo|wsbv:statedBy <${iri}> ; a ?t }
    FILTER(STRSTARTS(STR(?a), "${BASE}/data/Evidence/"))
    BIND(IRI(CONCAT("${BASE}/data/Item/", REPLACE(STR(?a), "^.*/data/Evidence/([^/]+)/.*$", "$1"))) AS ?item)
    BIND(REPLACE(STR(?t), "^.*[/#]", "") AS ?rel)
  }
  ?item a bf:Item .
}`;

const RELATION_WORDS: Record<string, string> = {
  SignerActivity: "signer",
  InscriberActivity: "inscriber",
  AddresseeActivity: "addressee of an inscription",
  OwnerActivity: "former owner",
  ArtistActivity: "maker of a mark or drawing",
  DealerActivity: "dealer",
  TransfererActivity: "source of the copy",
  DealerDescription: "author of a dealer description",
  Note: "",
};
const RELATION_ORDER = ["author", "contributor", "editor", "translator", "publisher", "signer", "inscriber",
  "addressee of an inscription", "former owner"];

const AUTHORITIES: [string, string][] = [
  ["http://www.wikidata.org/entity/", "Wikidata"],
  ["http://viaf.org/viaf/", "VIAF"],
  ["http://id.loc.gov/authorities/names/", "Library of Congress Name Authority"],
  ["https://isni.org/isni/", "ISNI"],
  ["http://id.loc.gov/vocabulary/relators/", "LC relator term"],
];

function authorityName(iri: string): string {
  return AUTHORITIES.find(([prefix]) => iri.startsWith(prefix))?.[1] ?? new URL(iri).hostname;
}

interface ResourceData {
  doc: Graph;
  index: IndexItem[];
  related: { item: string; rel: string }[];
  terms: Map<string, string>;
}

async function load(path: string): Promise<ResourceData | null> {
  const iri = BASE + path;
  const [doc, index, related, vocab] = await Promise.all([
    fetchDoc(path),
    loadIndex(),
    rows(relatedQuery(iri)).catch(() => []),
    rows("SELECT ?t ?label WHERE { GRAPH wsbg:vocab { ?t rdfs:label ?label } }").catch(() => []),
  ]);
  if (!doc || !doc.has(iri) && doc.inbound(iri).length === 0) return null;
  return {
    doc, index,
    related: related.map((r) => ({ item: r.item!, rel: RELATION_WORDS[r.rel!] ?? r.rel! })).filter((r) => r.rel),
    terms: new Map(vocab.map((r) => [r.t!, r.label!])),
  };
}

// Shown in the page heading or in the links section, so not repeated among the statements.
const ELSEWHERE = new Set([...NAMES, EXACT, CLOSE, RDF_TYPE, NS.skos + "altLabel"]);

function Nested({ g, node, terms, depth = 0 }: { g: Graph; node: string; terms: Map<string, string>; depth?: number }) {
  const props = g.props(node).filter(([p]) => !(depth === 0 && ELSEWHERE.has(p)));
  if (props.length === 0) return null;
  return (
    <dl className={depth === 0 ? "facts" : "facts nested"}>
      {props.map(([p, values]) => (
        <div key={p} className="fact">
          <dt title={p}>{terms.get(p) ?? (p === RDF_TYPE ? "type" : humanize(localName(p)))}</dt>
          <dd>
            {values.map((v: Term, i) => (
              <div key={i}>
                {v.kind === "bnode" && depth < 4 ? <Nested g={g} node={v.value} terms={terms} depth={depth + 1} /> : <Value term={v} graph={g} />}
              </div>
            ))}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function Links({ g, iri }: { g: Graph; iri: string }) {
  const links = [...g.refs(iri, EXACT).map((t) => ({ target: t, exact: true })), ...g.refs(iri, CLOSE).map((t) => ({ target: t, exact: false }))];
  if (links.length === 0) return null;
  const matches = g.subjects().filter((s) => g.isA(s, WSBV + "Match"));
  return (
    <section>
      <h2>The same thing elsewhere</h2>
      <ul className="links">
        {links.map(({ target, exact }) => {
          const match = matches.find((m) => g.refs(m, WSBV + "matchObject").includes(target));
          const method = match && g.text(match, WSBV + "method");
          const signals = match && g.text(match, WSBV + "signals");
          return (
            <li key={target}>
              <a href={target} target="_blank" rel="noreferrer" className="external">
                {authorityName(target)} <span className="muted">{localName(target)}</span>
              </a>
              <span className={`chip ${exact ? "good" : "quiet"}`} title={exact ? "Name, type and dates agree, and something independent corroborates it"
                : "Plausible and unique, but nothing independent corroborates it"}>
                {exact ? "exact match" : "close match, unconfirmed"}
              </span>
              {method && (
                <details>
                  <summary>How this link was made</summary>
                  <p>{method}{g.text(match!, NS.prov + "generatedAtTime") && `, ${g.text(match!, NS.prov + "generatedAtTime")}`}</p>
                  {signals && <pre>{signals}</pre>}
                </details>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function ResourceView({ path, data }: { path: string; data: ResourceData }) {
  const { doc: g, index, related, terms } = data;
  const iri = BASE + path;
  const label = g.label(iri) ?? g.text(iri, NS.rdf + "value") ?? compact(iri);
  useTitle(label);
  const kinds = g.types(iri).map((t) => humanize(localName(t)));
  const variants = g.out(iri, NS.skos + "altLabel").map((t) => t.value);
  const byId = useMemo(() => new Map(index.map((i) => [i.id, i])), [index]);

  const groups = useMemo(() => {
    const byRel = new Map<string, IndexItem[]>();
    for (const r of related) {
      const item = byId.get(r.item);
      if (!item) continue;
      const list = byRel.get(r.rel) ?? [];
      if (!list.includes(item)) list.push(item);
      byRel.set(r.rel, list);
    }
    const rank = (rel: string) => (RELATION_ORDER.indexOf(rel) + 1 || RELATION_ORDER.length + 1);
    return [...byRel].sort((a, b) => rank(a[0]) - rank(b[0]) || a[0].localeCompare(b[0]));
  }, [related, byId]);

  // Statements pointing here from other named resources, apart from evidence and match records shown above.
  const incoming = g.inbound(iri).filter(({ s }) => !s.startsWith("_:") && !s.includes("/data/Evidence/") && !s.includes("/data/Match/"));
  const incomingBy = new Map<string, string[]>();
  for (const { s, p } of incoming) incomingBy.set(p, [...(incomingBy.get(p) ?? []), s]);
  const shownProps = g.props(iri).filter(([p]) => !ELSEWHERE.has(p));
  const evidenceItem = path.match(/^\/data\/Evidence\/([^/]+)\//)?.[1];

  return (
    <main className="page narrow">
      <header>
        <p className="eyebrow">{kinds.join(" · ") || "Resource"}</p>
        <h1>{label}</h1>
        {variants.length > 0 && <p className="muted">Also written: {variants.join("; ")}</p>}
        {evidenceItem && (
          <p>
            Recorded about <Link to={`/data/Item/${evidenceItem}`}>{byId.get(`${BASE}/data/Item/${evidenceItem}`)?.title ?? evidenceItem}</Link>
          </p>
        )}
      </header>
      <Links g={g} iri={iri} />
      {shownProps.length > 0 && (
        <section>
          <h2>Statements</h2>
          <Nested g={g} node={iri} terms={terms} />
        </section>
      )}
      {incomingBy.size > 0 && (
        <section>
          <h2>Referred to by</h2>
          <dl className="facts">
            {[...incomingBy].map(([p, subjects]) => (
              <div key={p} className="fact">
                <dt title={p}>{terms.get(p) ?? humanize(localName(p))}</dt>
                <dd>
                  {subjects.slice(0, 40).map((s) => <div key={s}><Ref iri={s} graph={g}>{g.label(s) ?? compact(s)}</Ref></div>)}
                  {subjects.length > 40 && <div className="muted">and {subjects.length - 40} more</div>}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      )}
      {groups.map(([rel, items]) => (
        <section key={rel}>
          <h2>
            Items: {rel} <span className="count">{items.length}</span>
          </h2>
          <ul className="item-list compact">
            {items.map((item) => <ItemRow key={item.id} item={item} />)}
          </ul>
        </section>
      ))}
      <DataLinks path={path} iri={iri} />
    </main>
  );
}

export function ResourcePage() {
  const path = useLocation().pathname;
  const data = useLoaded(path, () => load(path));
  return (
    <Await of={data} what="this record">
      {(value) =>
        value ? (
          <ResourceView path={path} data={value} />
        ) : (
          <main className="page narrow">
            <h1>Not found</h1>
            <p>Nothing is known about <code>{BASE + path}</code>.</p>
          </main>
        )
      }
    </Await>
  );
}
