import { useMemo } from "react";
import { Link, useLocation } from "react-router-dom";
import { fetchDoc, loadIndex, rows, type IndexItem } from "../api";
import { Await, BibliographyLink, DataLinks, ItemRow, Ref, Value } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE, Graph, NS, RDF_TYPE, bibliographyNumber, compact, humanize, localName, type Term } from "../rdf";

const WSBV = NS.wsbv;
const EXACT = NS.skos + "exactMatch";
const CLOSE = NS.skos + "closeMatch";
const NAMES = new Set([NS.rdfs + "label", NS.dc + "title"]);
const REPLACES = NS.dcterms + "replaces";
// The same link as REPLACES, stated from the other end by a 4.0 record in data.ttl.
const REPLACED_BY = NS.dcterms + "isReplacedBy";
const CITATION = NS.dcterms + "bibliographicCitation";
// Words for statements whose property name alone would mislead.
const OUTGOING_WORDS: Record<string, string> = { [REPLACES]: "replaces (numbered in version 4.0)" };
const FROM_BIBLIOGRAPHY = /^\/data\/(Work|Instance)\/abr50-/;
// Version 5.0 of the bibliography itself. It is the one edition here that the bibliography does not
// list (it lists its earlier versions, at I12), so its record says where it came from.
const BIBLIOGRAPHY_ITSELF = "/data/Instance/anything-but-routine-5.0";
// Where a thing is published online. Shown in the heading, as a place to go, not among the statements.
const LOCATOR = NS.bf + "electronicLocator";
const SERIES = /^\/data\/Series\//;
// What a note of the bibliography tells apart within an edition, and the word for each.
const WITHIN = /^\/data\/(Impression|Issue|State|Variant)\//;
const WITHIN_WORDS: Record<string, [string, string]> = {
  Impression: ["A printing of an edition", "A copy is listed here when its own note says which printing it is and this is the only one that answers."],
  Issue: ["An issue of an edition", "The bibliography calls it an issue, or says the edition was reissued."],
  State: ["A state", "The bibliography calls it a state: strictly a state is of the part of the book that differs, which the point names. A copy is listed here when its own note says which state it shows."],
  Variant: ["A variant", "The bibliography calls it a variant, or calls it an issue in quotation marks of its own, so what the difference amounts to is left open."],
};
const SOURCE_NOTE = NS.wsbv + "sourceNote";
const SOURCE_QUOTE = NS.wsbv + "sourceQuote";

// Every way an item can be connected to another resource, with a word for the connection.
// One query serves agents, places, works, editions, sections and rare-book terms.
// "bf:itemOf/dcterms:replaces?" is the edition of the current bibliography that data.ttl names
// for a copy and also the version 4.0 record that edition replaced, so both records list the copy.
// Each branch says first that ?item is an item. Stated once after the UNION, the store walked
// back from the resource through everything that names it (1,553 editions for Burroughs) before
// keeping the items: a second for him here, against a hundredth. The contributions of the items
// are found in a sub-select of their own for the same reason: Oxigraph 0.5.13 otherwise starts
// that branch from the agent's contributions whatever is said about ?item, though 0.5.11 did not.
const relatedQuery = (iri: string) => `
SELECT DISTINCT ?item ?rel WHERE {
  {
    { SELECT ?item ?c WHERE {
        ?item a bf:Item ; bf:itemOf/dcterms:replaces? ?i . { ?i bf:contribution ?c } UNION { ?i bf:instanceOf/bf:contribution ?c }
    } }
    ?c bf:agent <${iri}> . OPTIONAL { ?c bf:role/rdfs:label ?role }
    BIND(COALESCE(?role, "contributor") AS ?rel)
  }
  UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces?/bf:provisionActivity/bf:agent <${iri}> . BIND("publisher" AS ?rel) }
  UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces?/bf:provisionActivity/bf:place <${iri}> . BIND("place of publication" AS ?rel) }
  UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces? <${iri}> . BIND("copy of this edition" AS ?rel) }
  UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces?/bf:instanceOf <${iri}> . BIND("copy of this work" AS ?rel) }
  UNION { ?item a bf:Item ; bf:itemOf/dcterms:replaces?/bf:classification/rdfs:subClassOf* <${iri}> . BIND("in this section" AS ?rel) }
  UNION { ?item a bf:Item ; wsbv:inSeries <${iri}> . BIND("copy in this series" AS ?rel) }
  UNION { ?item a bf:Item ; wsbv:inImpression <${iri}> . BIND("copy of this printing" AS ?rel) }
  UNION { ?item a bf:Item ; wsbv:inState <${iri}> . BIND("copy in this state" AS ?rel) }
  UNION { ?item a bf:Item ; bf:genreForm <${iri}> . BIND("described with this term" AS ?rel) }
  UNION { ?item a bf:Item ; bf:heldBy <${iri}> . BIND("holder" AS ?rel) }
  UNION {
    # Named on a record of evidence: as a contributor in a role (signer, former owner), or as
    # the one a description or a statement is attributed to.
    GRAPH wsbg:evidence {
      { ?a bf:agent <${iri}> ; bf:role/rdfs:label ?t }
      UNION { ?a prov:wasAttributedTo|wsbv:statedBy <${iri}> ; a ?t }
    }
    FILTER(STRSTARTS(STR(?a), "${BASE}/data/Evidence/"))
    BIND(IRI(CONCAT("${BASE}/data/Item/", REPLACE(STR(?a), "^.*/data/Evidence/([^/]+)/.*$", "$1"))) AS ?item)
    BIND(REPLACE(STR(?t), "^.*[/#]", "") AS ?rel)
    ?item a bf:Item .
  }
}`;

// The editions of the bibliography that name a publisher, an author or a place, whether or
// not the collection holds a copy. An author is recorded on the work, so its editions are listed.
// An editor, translator or other contributor is recorded on the edition whose citation or note
// credits them, under the role it gives.
// The editions are found first, starting from the name, and only then given titles: as one
// flat pattern with DISTINCT and ORDER BY it took five seconds for Burroughs's 1,553, and this
// takes a hundredth of one. Sorting and the number (read from the address) are done here.
// An edition the bibliography lists has its citation; its own version 5.0 has a record and none.
const editionsQuery = (iri: string) => `
SELECT ?edition ?rel ?title ?date WHERE {
  GRAPH wsbg:abr50 {
    { SELECT DISTINCT ?edition ?rel WHERE {
        { ?c bf:agent <${iri}> . ?w bf:contribution ?c ; bf:hasInstance ?edition . BIND("author" AS ?rel) }
        UNION { ?c bf:agent <${iri}> ; bf:role/rdfs:label ?rel . ?edition bf:contribution ?c ; a bf:Instance }
        UNION { ?pa bf:agent <${iri}> . ?edition bf:provisionActivity ?pa . BIND("publisher" AS ?rel) }
        UNION { ?pa bf:place <${iri}> . ?edition bf:provisionActivity ?pa . BIND("place of publication" AS ?rel) }
    } }
    ?edition rdfs:label ?title ; dcterms:bibliographicCitation ?cited .
    OPTIONAL { ?edition bf:originDate ?date }
  }
}`;
const NAMED_IN_EDITIONS = /^\/data\/(Agent|Place)\//;
const EDITIONS_SHOWN = 150;

interface Edition {
  path: string;
  rel: string;
  number: string;
  title: string;
  date: string;
}

const RELATION_WORDS: Record<string, string> = {
  dedicatee: "addressee of an inscription",
  artist: "maker of a mark or drawing",
  annotator: "maker of a mark or drawing",
  transferer: "source of the copy",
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
  editions: Edition[];
  terms: Map<string, string>;
}

async function load(path: string): Promise<ResourceData | null> {
  const iri = BASE + path;
  const [doc, index, related, editions, vocab] = await Promise.all([
    fetchDoc(path),
    loadIndex(),
    rows(relatedQuery(iri)).catch(() => []),
    NAMED_IN_EDITIONS.test(path) ? rows(editionsQuery(iri)).catch(() => []) : Promise.resolve([]),
    rows("SELECT ?t ?label WHERE { GRAPH wsbg:vocab { ?t rdfs:label ?label } }").catch(() => []),
  ]);
  if (!doc || !doc.has(iri) && doc.inbound(iri).length === 0) return null;
  return {
    doc, index,
    related: related.map((r) => ({ item: r.item!, rel: RELATION_WORDS[r.rel!] ?? r.rel! })).filter((r) => r.rel),
    editions: editions
      .map((r) => ({
        path: r.edition!.slice(BASE.length), rel: r.rel!, number: bibliographyNumber(r.edition!), title: r.title ?? "", date: r.date ?? "",
      }))
      .sort((a, b) => (a.date || "9999").localeCompare(b.date || "9999") || a.number.localeCompare(b.number, undefined, { numeric: true })),
    terms: new Map(vocab.map((r) => [r.t!, r.label!])),
  };
}

// Shown in the page heading or in the links section, so not repeated among the statements.
const ELSEWHERE = new Set([...NAMES, EXACT, CLOSE, RDF_TYPE, NS.skos + "altLabel", CITATION, REPLACED_BY, LOCATOR]);

function Nested({ g, node, terms, depth = 0 }: { g: Graph; node: string; terms: Map<string, string>; depth?: number }) {
  const props = g.props(node).filter(([p]) => !(depth === 0 && ELSEWHERE.has(p)));
  if (props.length === 0) return null;
  return (
    <dl className={depth === 0 ? "facts" : "facts nested"}>
      {props.map(([p, values]) => (
        <div key={p} className="fact">
          <dt title={p}>{terms.get(p) ?? OUTGOING_WORDS[p] ?? (p === RDF_TYPE ? "type" : humanize(localName(p)))}</dt>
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
  const { doc: g, index, related, editions, terms } = data;
  const iri = BASE + path;
  const label = g.label(iri) ?? g.text(iri, NS.rdf + "value") ?? compact(iri);
  useTitle(label);
  const kinds = g.types(iri).map((t) => humanize(localName(t)));
  // A work or edition says which bibliography numbers it, and what the number is.
  const numbers = g.refs(iri, NS.bf + "identifiedBy")
    .map((i) => [g.text(i, NS.bf + "source"), g.text(i, NS.rdf + "value")].filter(Boolean).join(" "))
    .filter(Boolean)
    .sort((a, b) => Number(b.includes("v5.0")) - Number(a.includes("v5.0")) || a.localeCompare(b));
  const citation = g.text(iri, CITATION);
  const fromBibliography = FROM_BIBLIOGRAPHY.test(path);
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

  const editionGroups = useMemo(() => {
    const byRel = new Map<string, Edition[]>();
    for (const e of editions) byRel.set(e.rel, [...(byRel.get(e.rel) ?? []), e]);
    return [...byRel].sort((a, b) => a[0].localeCompare(b[0]));
  }, [editions]);

  // Statements pointing here from other named resources, apart from evidence and match records shown above.
  // The successor of a 4.0 record is named in the heading, so it is not repeated here.
  const incoming = g.inbound(iri).filter(({ s, p }) => !s.startsWith("_:") && !s.includes("/data/Evidence/") && !s.includes("/data/Match/") && p !== REPLACES && p !== REPLACED_BY);
  const incomingBy = new Map<string, string[]>();
  for (const { s, p } of incoming) incomingBy.set(p, [...(incomingBy.get(p) ?? []), s]);
  const shownProps = g.props(iri).filter(([p]) => !ELSEWHERE.has(p));
  const replacedBy = g.inbound(iri).filter(({ p, s }) => p === REPLACES && !s.startsWith("_:")).map(({ s }) => s);
  const evidenceItem = path.match(/^\/data\/Evidence\/([^/]+)\//)?.[1];

  return (
    <main className="page narrow">
      <header>
        <p className="eyebrow">{[...kinds, ...numbers].join(" · ") || "Resource"}</p>
        <h1>{label}</h1>
        {citation && <p className="citation">{citation}</p>}
        {g.refs(iri, LOCATOR).map((address) => (
          <p key={address}>
            Published online at{" "}
            <a href={address} target="_blank" rel="noreferrer" className="external">
              {address}
            </a>
            .
          </p>
        ))}
        {path === BIBLIOGRAPHY_ITSELF && (
          <p className="muted">
            The bibliography the copies in this collection are identified against. Read it and cite it at the address
            above. Its entries are published here one by one as works and editions:{" "}
            <Link to="/abr50">the rendering as linked data</Link> says how that was made. This record was made here, from
            the sheet that opens the bibliography’s PDF and the notice that closes it: the bibliography lists its four
            earlier versions and not itself.
          </p>
        )}
        {fromBibliography && (
          <p className="muted">
            From Brian E. C. Schottlaender’s <BibliographyLink />.
            {citation ? " The citation above is as printed." : ""} The title and the publication
            statement were checked against the printed text by a language model and kept only where they are found
            there word for word; the physical description was split by rule and has not been reviewed.
          </p>
        )}
        {SERIES.test(path) && g.text(iri, SOURCE_NOTE) && (
          <>
            <p className="citation">{g.text(iri, SOURCE_NOTE)}</p>
            <p className="muted">
              A group of copies within an edition, read by rule from the note above in Brian E. C. Schottlaender’s{" "}
              <BibliographyLink />, where it says “{g.text(iri, SOURCE_QUOTE)}”. The bibliography
              gives the series no number of its own. A copy is listed here when its own note gives a number or letter
              that picks out this series and no other.
            </p>
          </>
        )}
        {WITHIN.test(path) && g.text(iri, SOURCE_NOTE) && (
          <>
            <p className="citation">{g.text(iri, SOURCE_NOTE)}</p>
            <p className="muted">
              {WITHIN_WORDS[path.split("/")[2]][0]}, read from the note above in Brian E. C. Schottlaender’s{" "}
              <BibliographyLink />, where it says “{g.text(iri, SOURCE_QUOTE)}”. What it is
              called follows the word the note uses, and is not a judgement made here. {WITHIN_WORDS[path.split("/")[2]][1]}
            </p>
          </>
        )}
        {replacedBy.length > 0 && (
          <p>
            Numbered as in version 4.0 of the bibliography. In version 5.0 this is{" "}
            {replacedBy.map((s, i) => (
              <span key={s}>
                {i > 0 && ", "}
                <Ref iri={s} graph={g}>{bibliographyNumber(s) || (g.label(s) ?? compact(s))}</Ref>
              </span>
            ))}
            .
          </p>
        )}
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
      {editionGroups.map(([rel, list]) => (
        <section key={rel}>
          <h2>
            In the bibliography: {rel} <span className="count">{list.length}</span>
          </h2>
          <p className="muted">
            Editions listed in <BibliographyLink />, whether or not the collection holds a copy.
          </p>
          <ul className="edition-list">
            {list.slice(0, EDITIONS_SHOWN).map((e) => (
              <li key={e.path}>
                <span className="muted nowrap">{e.number}</span> <Link to={e.path}>{e.title}</Link>
                {e.date && <span className="muted"> {e.date}</span>}
              </li>
            ))}
          </ul>
          {list.length > EDITIONS_SHOWN && (
            <p className="muted">
              and {list.length - EDITIONS_SHOWN} more; the <Link to="/sparql">SPARQL endpoint</Link> lists them all.
            </p>
          )}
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
