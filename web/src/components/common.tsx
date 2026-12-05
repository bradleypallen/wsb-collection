import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { API, type IndexItem } from "../api";
import { bibliographyNumber, compact, pathOf, type Graph, type Term } from "../rdf";
import { FEATURE_LABELS } from "../search";
import type { Loaded } from "../hooks";

/** A link to a resource: a route change for the dataset's own IRIs, a new tab for others. */
export function Ref({ iri, children, graph }: { iri: string; children?: ReactNode; graph?: Graph }) {
  // Editions of one work share its title, so a work or edition is named with its number too.
  const number = bibliographyNumber(iri);
  const name = graph?.label(iri) ?? compact(iri);
  const text = children ?? (number ? `${number} · ${name}` : name);
  const path = pathOf(iri);
  if (path) return <Link to={path}>{text}</Link>;
  return (
    <a href={iri} target="_blank" rel="noreferrer" className="external">
      {text}
    </a>
  );
}

/** The bibliography itself: the record of version 5.0, which says where it is published.
 *  /abr50 is something else, this site's rendering of it. The address is written out so that the
 *  test that reads every link here can see it has a page. */
export function BibliographyLink({ children }: { children?: ReactNode }) {
  return <Link to="/data/Instance/anything-but-routine-5.0">{children ?? "Anything But Routine 5.0"}</Link>;
}

export function Value({ term, graph }: { term: Term; graph?: Graph }) {
  if (term.kind === "literal") return <>{term.value}</>;
  if (term.kind === "iri") return <Ref iri={term.value} graph={graph} />;
  return <span className="muted">(unnamed)</span>;
}

export function Thumb({ item, large }: { item: Pick<IndexItem, "thumbnail">; large?: boolean }) {
  // The scans are 67 by 100 pixels; they are shown at that size, or doubled on an item's own page.
  const size = large ? { width: 134, height: 200 } : { width: 67, height: 100 };
  if (!item.thumbnail) return <div className="thumb empty" style={size} aria-hidden="true" />;
  return <img className="thumb" src={`${API}${item.thumbnail}`} alt="" loading="lazy" {...size} />;
}

export function ItemRow({ item, extra }: { item: IndexItem; extra?: ReactNode }) {
  const imprint = [item.places.join(", "), item.publishers.join(", ")].filter(Boolean).join(": ");
  const marks = [
    ...item.copy_types,
    ...(item.signed_by.length ? [`Signed by ${item.signed_by.join(", ")}`] : []),
    ...item.features.filter((f) => !["signature", "copy_type"].includes(f)).map((f) => FEATURE_LABELS[f] ?? f),
  ];
  return (
    <li className="item-row">
      <Link to={item.path} className="item-thumb" tabIndex={-1} aria-hidden="true">
        <Thumb item={item} />
      </Link>
      <div className="item-body">
        <h3>
          <Link to={item.path}>{item.title}</Link>
          {item.date && <span className="item-date">{item.date}</span>}
        </h3>
        {imprint && <p className="item-imprint">{imprint}</p>}
        {item.note && <p className="item-note">{item.note}</p>}
        {(marks.length > 0 || extra) && (
          <p className="chips">
            {extra}
            {marks.map((m) => (
              <span className="chip" key={m}>
                {m}
              </span>
            ))}
          </p>
        )}
      </div>
    </li>
  );
}

/** Render a loaded value, or say plainly that it is loading or failed. */
export function Await<T>({ of, children, what }: { of: Loaded<T>; children: (value: T) => ReactNode; what: string }) {
  if (of.state === "loading") return <p className="muted status">Loading {what}…</p>;
  if (of.state === "error")
    return (
      <p className="error status" role="alert">
        Could not load {what}. {of.message}
      </p>
    );
  return <>{children(of.value)}</>;
}

const FORMATS: [string, string][] = [
  ["ttl", "Turtle"],
  ["jsonld", "JSON-LD"],
  ["nt", "N-Triples"],
  ["rdf", "RDF/XML"],
  ["trig", "TriG"],
];

/** The same resource as data. Plain links: these leave the application for the service. */
export function DataLinks({ path, iri }: { path: string; iri: string }) {
  return (
    <aside className="data-links">
      <code>{iri}</code>
      <span>
        {FORMATS.map(([ext, name]) => (
          <a key={ext} href={`${API}${path}.${ext}`}>
            {name}
          </a>
        ))}
      </span>
    </aside>
  );
}
