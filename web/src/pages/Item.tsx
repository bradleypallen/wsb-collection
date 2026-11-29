import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { fetchDoc, loadIndex, rows, type IndexItem } from "../api";
import { Await, DataLinks, ItemRow, Ref, Thumb } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE, Graph, NS, RDF_TYPE, humanize, localName } from "../rdf";

const WSBV = NS.wsbv;
const QUOTE = WSBV + "sourceQuote";
const OFFSET = WSBV + "sourceOffset";

// Evidence facets in reading order, with the heading each gets on the page.
const FACET_ORDER: [string, string][] = [
  ["signature", "Signed"],
  ["inscription", "Inscription"],
  ["copy_type", "Kind of copy"],
  ["ownership", "Former owner"],
  ["acquisition", "Acquisition"],
  ["limitation", "Limitation"],
  ["impression", "Printing"],
  ["state", "State"],
  ["annotation", "Marks and annotations"],
  ["laid_in", "Laid in"],
  ["housing", "Housing"],
  ["condition", "Condition"],
  ["dealer_description", "Dealer description"],
];
// Who did what to the copy is a contribution with a role (ARM 1.0); these are the words for
// each role in a row of evidence.
const ROLE_WORDS: Record<string, string> = {
  signer: "Signed by",
  inscriber: "Inscribed by",
  dedicatee: "Inscribed to",
  "former owner": "Owner",
  artist: "By",
  annotator: "By",
  dealer: "Dealer",
  transferer: "From",
};
// Shown elsewhere on the row, or bookkeeping a reader does not need repeated.
const HIDDEN = new Set([
  QUOTE, OFFSET, RDF_TYPE, NS.prov + "wasDerivedFrom", NS.prov + "wasGeneratedBy", NS.bf + "contribution",
  NS.arm + "hasType",
  NS.rdf + "subject", NS.rdf + "predicate", NS.rdf + "object", NS.rdfs + "label", NS.rdf + "value", NS.bf + "agent",
  WSBV + "agentAsWritten",
]);

interface Evidence {
  id: string;
  facet: string;
  quote: string;
  offset: number;
  method: string | undefined;
}

function evidenceOf(g: Graph, item: string): Evidence[] {
  const prefix = `${BASE}/data/Evidence/${localName(item)}/`;
  return g
    .subjects()
    .filter((s) => s.startsWith(prefix) && g.text(s, QUOTE) !== undefined)
    .map((s) => ({
      id: s,
      facet: localName(s).replace(/-\d+$/, ""),
      quote: g.text(s, QUOTE)!,
      offset: Number(g.text(s, OFFSET) ?? -1),
      method: g.refs(s, NS.prov + "wasGeneratedBy").map(localName)[0],
    }))
    .sort((a, b) => a.offset - b.offset || a.id.localeCompare(b.id));
}

/** The note cut at every evidence boundary, each piece knowing which evidence quotes it. */
function segments(note: string, evidence: Evidence[]) {
  const spans = evidence.filter((e) => e.offset >= 0 && note.slice(e.offset, e.offset + e.quote.length) === e.quote);
  const cuts = [...new Set([0, note.length, ...spans.flatMap((e) => [e.offset, e.offset + e.quote.length])])].sort((a, b) => a - b);
  return cuts.slice(0, -1).map((start, i) => ({
    text: note.slice(start, cuts[i + 1]),
    ids: spans.filter((e) => e.offset <= start && cuts[i + 1] <= e.offset + e.quote.length).map((e) => e.id),
  }));
}

function Agent({ g, node }: { g: Graph; node: string }) {
  const agent = g.refs(node, NS.bf + "agent")[0];
  const written = g.text(node, WSBV + "agentAsWritten");
  if (!agent) return <>{written ?? "unnamed"}</>;
  const name = g.label(agent);
  return (
    <>
      <Ref iri={agent} graph={g} />
      {written && written !== name && <span className="muted"> (written “{written}”)</span>}
    </>
  );
}

function EvidenceRow({ g, e, active, onHover, terms }: {
  g: Graph; e: Evidence; active: boolean; onHover: (id: string | null) => void; terms: Map<string, string>;
}) {
  const contributions = g.refs(e.id, NS.bf + "contribution");
  const text = g.text(e.id, NS.rdf + "value") ?? g.text(e.id, NS.rdfs + "label");
  const details = g.props(e.id).filter(([p]) => !HIDDEN.has(p));
  // A copy tied to a printing or a state: the record is the statement itself, so name what it is tied to.
  const tiedTo = e.facet === "impression" || e.facet === "state" ? g.refs(e.id, NS.rdf + "object")[0] : undefined;
  return (
    <li className={`evidence${active ? " active" : ""}`} onMouseEnter={() => onHover(e.id)} onMouseLeave={() => onHover(null)}
      onFocus={() => onHover(e.id)} onBlur={() => onHover(null)}>
      <div className="evidence-fact">
        {text && text !== e.quote && <span className="evidence-text">{text}</span>}
        {tiedTo && <span><Ref iri={tiedTo} graph={g} /></span>}
        {contributions.map((c) => {
          const role = g.refs(c, NS.bf + "role").map((r) => g.label(r) ?? localName(r).replace(/-/g, " "))[0] ?? "";
          return (
            <span key={c}>
              {ROLE_WORDS[role] ?? humanize(role)} <Agent g={g} node={c} />
            </span>
          );
        })}
        {details.map(([p, values]) => (
          <span key={p} className="evidence-detail">
            {terms.get(p) ?? humanize(localName(p))}:{" "}
            {values.map((v, i) => (
              <span key={i}>
                {i > 0 && ", "}
                {v.kind === "literal" ? v.value : <Ref iri={v.value} graph={g} />}
              </span>
            ))}
          </span>
        ))}
      </div>
      <blockquote>“{e.quote}”</blockquote>
      <div className="evidence-meta">
        <span className="chip quiet" title={e.method === "llm" ? "Read from the note by a language model, then verified against the text"
          : "Read from the note by a rule, then verified against the text"}>
          {e.method === "llm" ? "language model" : ["rules", "series", "impressions"].includes(e.method ?? "") ? "rule" : e.method ?? "unknown"}
        </span>
        <Link to={e.id.slice(BASE.length)} className="quiet-link">
          record
        </Link>
      </div>
    </li>
  );
}

const ITEM_OF = NS.bf + "itemOf";
const REPLACED_BY = NS.dcterms + "isReplacedBy";
const CITATION = NS.dcterms + "bibliographicCitation";
const CURRENT_SOURCE = "Schottlaender v5.0";

// The record of the edition made under its version 4.0 number, where the collection has one.
function earlierRecord(edition: Graph, iri: string): string | undefined {
  return edition.inbound(iri).filter(({ p }) => p === REPLACED_BY).map(({ s }) => s).sort()[0];
}

// An item names an edition of the current bibliography (5.0). Where the collection also has
// that edition's record under its 4.0 number, the contributors, imprint and notes are read
// from there: it says more (editors, illustrators) and is what the collector's note cites.
function Edition({ edition, instance, record, index, self }: {
  edition: Graph; instance: string; record: { g: Graph; iri: string } | null; index: IndexItem[]; self: string;
}) {
  const BF = NS.bf;
  const { g, iri: source } = record ?? { g: edition, iri: instance };
  const has = (iri: string, graph: Graph) => graph.refs(iri, BF + "provisionActivity").length + graph.refs(iri, BF + "contribution").length > 0;
  // A 4.0 record that is only an identifier describes nothing; the 5.0 entry is used instead.
  const bare = record !== null && !has(record.iri, record.g);
  const from = bare ? { g: edition, iri: instance } : { g, iri: source };
  const publications = from.g.refs(from.iri, BF + "provisionActivity");
  const own = from.g.refs(from.iri, BF + "contribution").map((c) => ({ c, graph: from.g }));
  const ofWork = edition.refs(instance, BF + "instanceOf").flatMap((w) => edition.refs(w, BF + "contribution").map((c) => ({ c, graph: edition })));
  // A 4.0 record names everyone on the edition. A 5.0 entry names the author on the work, and
  // on the edition those its citation or notes credit (editor, translator), so both are shown.
  const contributions = from.iri === instance ? [...ofWork, ...own] : own.length > 0 ? own : ofWork;
  const identifiers = from.g.refs(from.iri, BF + "identifiedBy").filter((i) => from.g.text(i, BF + "source") !== CURRENT_SOURCE);
  const notes = from.g.refs(from.iri, BF + "note").map((n) => from.g.text(n, NS.rdf + "value")).filter(Boolean) as string[];
  const works = edition.refs(instance, BF + "instanceOf");
  const classes = edition.refs(instance, BF + "classification");
  const related = from.g.refs(from.iri, BF + "relatedTo");
  const copies = edition.inbound(instance).filter(({ p, s }) => p === ITEM_OF && s !== self).map(({ s }) => s);
  const byId = new Map(index.map((i) => [i.id, i]));
  const current = byId.get(self)?.abr50 ?? [];
  const series = byId.get(self)?.series ?? [];
  const impression = byId.get(self)?.impression ?? [];
  const state = byId.get(self)?.state ?? [];
  const title = edition.label(instance);
  const citation = edition.text(instance, CITATION);
  return (
    <section>
      <h2>Edition</h2>
      <dl className="facts">
        <dt>Edition record</dt>
        <dd>
          <Ref iri={instance}>{title ?? localName(instance)}</Ref>
          {citation && <div className="citation">{citation}</div>}
        </dd>
        {works.length > 0 && (
          <>
            <dt>Work</dt>
            <dd>{works.map((w) => <div key={w}><Ref iri={w} graph={edition} /></div>)}</dd>
          </>
        )}
        {contributions.length > 0 && (
          <>
            <dt>Contributors</dt>
            <dd>
              {contributions.map((c) => (
                <div key={c.c}>
                  {c.graph.refs(c.c, BF + "agent").map((a) => <Ref key={a} iri={a} graph={c.graph} />)}
                  {c.graph.refs(c.c, BF + "role").map((r) => <span key={r} className="muted">, {c.graph.label(r) ?? localName(r)}</span>)}
                </div>
              ))}
            </dd>
          </>
        )}
        {publications.length > 0 && (
          <>
            <dt>Published</dt>
            <dd>
              {publications.map((p) => (
                <div key={p}>
                  {from.g.refs(p, BF + "place").map((x, i) => <span key={x}>{i > 0 && ", "}<Ref iri={x} graph={from.g} /></span>)}
                  {from.g.refs(p, BF + "place").length > 0 && from.g.refs(p, BF + "agent").length > 0 && ": "}
                  {from.g.refs(p, BF + "agent").map((x, i) => <span key={x}>{i > 0 && ", "}<Ref iri={x} graph={from.g} /></span>)}
                  {from.g.text(p, BF + "date") && <span>, {from.g.text(p, BF + "date")}</span>}
                </div>
              ))}
            </dd>
          </>
        )}
        {identifiers.length + current.length > 0 && (
          <>
            <dt>Bibliographies</dt>
            <dd>
              {current.map((e) => (
                <div key={e.path}>
                  Schottlaender v5.0{" "}
                  <strong>
                    <Link to={e.path}>{e.number}</Link>
                  </strong>
                  <span className="muted"> — the current bibliography</span>
                </div>
              ))}
              {identifiers.map((i) => (
                <div key={i}>
                  {from.g.text(i, BF + "source")} <strong>{from.g.text(i, NS.rdf + "value")}</strong>
                </div>
              ))}
              {record && !bare && (
                <div>
                  <Ref iri={record.iri} graph={record.g}>The record made under the version 4.0 number</Ref>
                </div>
              )}
            </dd>
          </>
        )}
        {series.length > 0 && (
          <>
            <dt>Series</dt>
            <dd>
              {series.map((u) => (
                <div key={u.path}>
                  <Link to={u.path}>{u.label}</Link>
                  <span className="muted"> — from this copy’s own number or letter</span>
                </div>
              ))}
            </dd>
          </>
        )}
        {impression.length > 0 && (
          <>
            <dt>Printing</dt>
            <dd>
              {impression.map((u) => (
                <div key={u.path}>
                  <Link to={u.path}>{u.label}</Link>
                  <span className="muted"> — from what this copy’s own note says</span>
                </div>
              ))}
            </dd>
          </>
        )}
        {state.length > 0 && (
          <>
            <dt>State</dt>
            <dd>
              {state.map((u) => (
                <div key={u.path}>
                  <Link to={u.path}>{u.label}</Link>
                  <span className="muted"> — from what this copy’s own note says</span>
                </div>
              ))}
            </dd>
          </>
        )}
        {classes.length > 0 && (
          <>
            <dt>Section</dt>
            <dd>{classes.map((c) => <div key={c}><Ref iri={c} graph={edition} /></div>)}</dd>
          </>
        )}
        {related.length > 0 && (
          <>
            <dt>Related editions</dt>
            <dd>{related.map((r) => <div key={r}><Ref iri={r} graph={from.g}>{from.g.label(r) ?? localName(r)}</Ref></div>)}</dd>
          </>
        )}
      </dl>
      {notes.length > 0 && (
        <>
          <h3>Bibliographic notes on the edition</h3>
          <ul className="notes">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>
        </>
      )}
      {copies.length > 0 && (
        <>
          <h3>Other copies of this edition in the collection</h3>
          <ul className="item-list compact">
            {copies.map((c) => (byId.has(c) ? <ItemRow key={c} item={byId.get(c)!} /> : null))}
          </ul>
        </>
      )}
    </section>
  );
}

interface ItemData {
  doc: Graph;
  instance: Graph | null;
  record: { g: Graph; iri: string } | null;
  index: IndexItem[];
  terms: Map<string, string>;
}

async function load(path: string): Promise<ItemData | null> {
  const [doc, index, vocab] = await Promise.all([
    fetchDoc(path),
    loadIndex(),
    rows("SELECT ?t ?label WHERE { GRAPH wsbg:vocab { ?t rdfs:label ?label } }").catch(() => []),
  ]);
  if (!doc) return null;
  const instancePath = doc.refs(BASE + path, NS.bf + "itemOf")[0]?.slice(BASE.length);
  const instance = instancePath ? await fetchDoc(instancePath).catch(() => null) : null;
  const earlier = instance && instancePath ? earlierRecord(instance, BASE + instancePath) : undefined;
  const recordDoc = earlier ? await fetchDoc(earlier.slice(BASE.length)).catch(() => null) : null;
  const record = earlier && recordDoc ? { g: recordDoc, iri: earlier } : null;
  return { doc, instance, record, index, terms: new Map(vocab.map((r) => [r.t!, r.label!])) };
}

function ItemView({ path, data }: { path: string; data: ItemData }) {
  const { doc: g, instance, record: earlier, index, terms } = data;
  const iri = BASE + path;
  const [hover, setHover] = useState<string | null>(null);
  const record = index.find((i) => i.id === iri);
  const title = g.text(iri, NS.dc + "title") ?? record?.title ?? localName(iri);
  useTitle(title);
  const note = g
    .refs(iri, NS.bf + "note")
    .filter((n) => g.refs(n, NS.arm + "hasType").includes(NS.armnote + "descriptiveNote"))
    .map((n) => g.text(n, NS.rdf + "value"))
    .find(Boolean);
  const evidence = useMemo(() => evidenceOf(g, iri), [g, iri]);
  const pieces = useMemo(() => (note ? segments(note, evidence) : []), [note, evidence]);
  const instanceIri = g.refs(iri, NS.bf + "itemOf")[0];
  const holder = g.refs(iri, NS.bf + "heldBy")[0];
  const forms = g.refs(iri, NS.bf + "genreForm");
  // An RBMS term's address is a number (cv00176); the record of the term on this copy has its name.
  const termName = (f: string) => {
    const record = g.inbound(f).find((r) => r.p === NS.rdf + "object");
    return (record && g.label(record.s)) || localName(f);
  };
  const groups = FACET_ORDER.map(([facet, heading]) => ({ heading, list: evidence.filter((e) => e.facet === facet) }))
    .concat([{ heading: "Other", list: evidence.filter((e) => !FACET_ORDER.some(([f]) => f === e.facet)) }])
    .filter((group) => group.list.length > 0);

  return (
    <main className="page narrow item-page">
      <header className="item-header">
        {record && <Thumb item={record} large />}
        <div>
          <p className="eyebrow">Item in the collection</p>
          <h1>{title}</h1>
          <p className="item-date-line">{g.text(iri, NS.bf + "originDate")}</p>
          {holder && <p className="muted">Held by <Ref iri={holder} graph={g} /></p>}
        </div>
      </header>

      {note && (
        <section>
          <h2>Description</h2>
          <p className="note">
            {pieces.map((piece, i) =>
              piece.ids.length === 0 ? (
                <span key={i}>{piece.text}</span>
              ) : (
                <mark key={i} className={hover && piece.ids.includes(hover) ? "active" : undefined}>
                  {piece.text}
                </mark>
              ),
            )}
          </p>
          {evidence.length > 0 && (
            <p className="muted small">
              Highlighted passages are the source of the {evidence.length} structured {evidence.length === 1 ? "fact" : "facts"} below.
            </p>
          )}
        </section>
      )}

      {groups.length > 0 && (
        <section>
          <h2>This copy</h2>
          {groups.map((group) => (
            <div key={group.heading} className="evidence-group">
              <h3>{group.heading}</h3>
              <ul>
                {group.list.map((e) => (
                  <EvidenceRow key={e.id} g={g} e={e} active={hover === e.id} onHover={setHover} terms={terms} />
                ))}
              </ul>
            </div>
          ))}
          {forms.length > 0 && (
            <p className="muted small">
              Rare-book terms: {forms.map((f, i) => <span key={f}>{i > 0 && ", "}<Ref iri={f} graph={g}>{termName(f)}</Ref></span>)}
            </p>
          )}
        </section>
      )}

      {instanceIri && instance && <Edition edition={instance} instance={instanceIri} record={earlier} index={index} self={iri} />}
      <DataLinks path={path} iri={iri} />
    </main>
  );
}

export function ItemPage() {
  const { slug } = useParams();
  const path = `/data/Item/${slug}`;
  const data = useLoaded(path, () => load(path));
  return (
    <Await of={data} what="this item">
      {(value) =>
        value ? (
          <ItemView path={path} data={value} />
        ) : (
          <main className="page narrow">
            <h1>Not found</h1>
            <p>There is no item at this address. <Link to="/">Browse the collection</Link>.</p>
          </main>
        )
      }
    </Await>
  );
}
