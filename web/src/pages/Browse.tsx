import { useEffect, useMemo, useState } from "react";
import { useSearchParams } from "react-router-dom";
import type { IndexItem } from "../api";
import { Await, ItemRow } from "../components/common";
import { useIndex, useTitle } from "../hooks";
import {
  FACETS, FACET_TITLES, SORTS, activeCount, emptyFilters, facetCounts, facetLabel, filterItems, fromParams,
  sortItems, toParams, toggle, type Facet, type Filters, type Sort,
} from "../search";

const SHOWN_BY_DEFAULT = 8;
const PAGE = 60;

function FacetGroup({ facet, items, filters, onToggle }: {
  facet: Facet; items: IndexItem[]; filters: Filters; onToggle: (facet: Facet, value: string) => void;
}) {
  const [expanded, setExpanded] = useState(false);
  const counts = useMemo(() => facetCounts(items, filters, facet), [items, filters, facet]);
  if (counts.length === 0) return null;
  // Selected values stay visible however far down the list they fall.
  const shown = expanded ? counts : counts.filter((c, i) => i < SHOWN_BY_DEFAULT || c.selected);
  return (
    <fieldset className="facet">
      <legend>{FACET_TITLES[facet]}</legend>
      <ul>
        {shown.map((c) => (
          <li key={c.value}>
            <label className={c.count === 0 ? "empty" : undefined}>
              <input type="checkbox" checked={c.selected} onChange={() => onToggle(facet, c.value)} />
              <span className="facet-value">{facetLabel(facet, c.value)}</span>
              <span className="facet-count">{c.count}</span>
            </label>
          </li>
        ))}
      </ul>
      {counts.length > shown.length || expanded ? (
        <button type="button" className="link-button" onClick={() => setExpanded(!expanded)}>
          {expanded ? "Show fewer" : `Show all ${counts.length}`}
        </button>
      ) : null}
    </fieldset>
  );
}

function Results({ items }: { items: IndexItem[] }) {
  const [params, setParams] = useSearchParams();
  const filters = useMemo(() => fromParams(params), [params]);
  const [draft, setDraft] = useState(filters.q);
  const [limit, setLimit] = useState(PAGE);
  const [facetsOpen, setFacetsOpen] = useState(false);

  // Typing updates the address after a pause; back and forward update the box.
  useEffect(() => {
    setDraft(filters.q);
  }, [filters.q]);
  useEffect(() => {
    if (draft === filters.q) return;
    const timer = setTimeout(() => setParams(toParams({ ...filters, q: draft }), { replace: true }), 200);
    return () => clearTimeout(timer);
  }, [draft, filters, setParams]);
  useEffect(() => {
    setLimit(PAGE);
  }, [params]);

  const results = useMemo(() => sortItems(filterItems(items, filters), filters.sort, filters.q), [items, filters]);
  const update = (next: Filters) => setParams(toParams(next));
  const chosen = FACETS.flatMap((f) => filters.selected[f].map((v) => ({ facet: f, value: v })));
  const filtered = filters.q.trim() !== "" || chosen.length > 0;

  return (
    <main className="page browse">
      <aside className={`facets${facetsOpen ? " open" : ""}`} aria-label="Filters">
        <button type="button" className="facets-toggle" aria-expanded={facetsOpen} onClick={() => setFacetsOpen(!facetsOpen)}>
          Filters{activeCount(filters) > 0 ? ` (${activeCount(filters)})` : ""}
        </button>
        <div className="facets-body">
          {FACETS.map((f) => (
            <FacetGroup key={f} facet={f} items={items} filters={filters} onToggle={(facet, v) => update(toggle(filters, facet, v))} />
          ))}
        </div>
      </aside>
      <section className="results" aria-label="Items">
        <div className="search-bar">
          <input
            type="search" value={draft} onChange={(e) => setDraft(e.target.value)} autoFocus
            placeholder="Search titles, notes, publishers, signers…" aria-label="Search the collection"
          />
          <label className="sort">
            Sort
            <select value={filters.sort} onChange={(e) => update({ ...filters, sort: e.target.value as Sort })}>
              {Object.entries(SORTS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
        <p className="result-count" role="status">
          {filtered ? `${results.length} of ${items.length} items` : `${items.length} items`}
          {chosen.map(({ facet, value }) => (
            <button key={`${facet}:${value}`} type="button" className="chip removable"
              onClick={() => update(toggle(filters, facet, value))} aria-label={`Remove filter ${facetLabel(facet, value)}`}>
              {facetLabel(facet, value)} <span aria-hidden="true">×</span>
            </button>
          ))}
          {filtered && (
            <button type="button" className="link-button" onClick={() => { setDraft(""); update({ ...emptyFilters(), sort: filters.sort }); }}>
              Clear all
            </button>
          )}
        </p>
        {results.length === 0 ? (
          <p className="status">No items match. Remove a filter or shorten the search.</p>
        ) : (
          <ul className="item-list">
            {results.slice(0, limit).map((item) => (
              <ItemRow key={item.id} item={item} />
            ))}
          </ul>
        )}
        {results.length > limit && (
          <button type="button" className="more" onClick={() => setLimit(limit + PAGE)}>
            Show {Math.min(PAGE, results.length - limit)} more of {results.length}
          </button>
        )}
      </section>
    </main>
  );
}

export function Browse() {
  useTitle(undefined);
  const index = useIndex();
  return (
    <Await of={index} what="the collection">
      {(items) => <Results items={items} />}
    </Await>
  );
}
