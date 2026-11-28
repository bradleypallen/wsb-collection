import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { queryUrl, select, type Binding, type SelectResult } from "../api";
import { Ref } from "../components/common";
import { useTitle } from "../hooks";

const EXAMPLES: { name: string; query: string }[] = [
  {
    name: "Who signed the most copies",
    query: `SELECT ?signer (COUNT(DISTINCT ?item) AS ?copies) WHERE {
  ?item arma:hasActivity ?a .
  ?a a arma:SignerActivity ; bf:agent ?signer .
} GROUP BY ?signer ORDER BY DESC(?copies) LIMIT 20`,
  },
  {
    name: "Numbered copies and the size of their series",
    query: `SELECT ?item ?designation ?series ?quote WHERE {
  GRAPH wsbg:evidence {
    ?n a arm:LimitationNote ; prov:wasDerivedFrom ?item ;
       wsbv:copyDesignation ?designation ; wsbv:sourceQuote ?quote .
    OPTIONAL { ?n wsbv:seriesSize ?series }
  }
} ORDER BY ?item LIMIT 100`,
  },
  {
    name: "States and issues of an edition, and what tells them apart",
    query: `SELECT ?edition ?what ?label ?point ?copy WHERE {
  GRAPH wsbg:impressions {
    ?s a ?what ; wsbv:subdivisionOf ?edition ; rdfs:label ?label ; wsbv:point ?point .
    FILTER(?what IN (wsbv:State, wsbv:Issue, wsbv:Variant))
    OPTIONAL { ?copy wsbv:inState ?s }
  }
} ORDER BY ?edition ?label`,
  },
  {
    name: "Agents linked to Wikidata, and how",
    query: `SELECT ?agent ?wikidata ?relation ?method WHERE {
  GRAPH wsbg:links {
    ?m a wsbv:Match ; wsbv:matchSubject ?agent ; wsbv:matchObject ?wikidata ;
       wsbv:matchRelation ?relation ; wsbv:method ?method .
    FILTER(STRSTARTS(STR(?wikidata), STR(wd:)))
  }
} ORDER BY ?relation ?agent`,
  },
  {
    name: "Former owners named in the notes",
    query: `SELECT ?owner ?item ?basis WHERE {
  ?item armc:hasCustodialHistory/bf:hasPart ?o .
  ?o arma:hasActivity/bf:agent ?owner .
  OPTIONAL { ?o wsbv:basis ?basis }
} ORDER BY ?owner`,
  },
  {
    name: "How many statements each layer holds",
    query: `SELECT ?graph (COUNT(*) AS ?statements) WHERE {
  GRAPH ?graph { ?s ?p ?o }
} GROUP BY ?graph ORDER BY DESC(?statements)`,
  },
];

function Cell({ value }: { value: Binding | undefined }) {
  if (!value) return null;
  if (value.type === "uri") return <Ref iri={value.value} />;
  return <>{value.value}</>;
}

export function SparqlPage() {
  useTitle("SPARQL");
  const [params, setParams] = useSearchParams();
  const initial = params.get("q") ?? EXAMPLES[0].query;
  const [text, setText] = useState(initial);
  const [state, setState] = useState<
    { kind: "idle" } | { kind: "running" } | { kind: "error"; message: string } | { kind: "done"; result: SelectResult; ms: number; query: string }
  >({ kind: "idle" });

  async function run(query: string) {
    setState({ kind: "running" });
    setParams({ q: query }, { replace: true });
    const started = performance.now();
    try {
      const result = await select(query);
      setState({ kind: "done", result, ms: Math.round(performance.now() - started), query });
    } catch (e) {
      setState({ kind: "error", message: e instanceof Error ? e.message : String(e) });
    }
  }

  // A query in the address is run on arrival, so a result can be shared as a link.
  useEffect(() => {
    if (params.get("q")) void run(params.get("q")!);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="page narrow sparql">
      <h1>SPARQL</h1>
      <p>
        Queries run against the public endpoint at <code>/sparql</code>, which any SPARQL client can use. It answers
        queries only. The default graph is every layer together; name one with <code>GRAPH wsbg:data</code>,{" "}
        <code>wsbg:links</code>, <code>wsbg:evidence</code>, <code>wsbg:series</code>, <code>wsbg:impressions</code>, <code>wsbg:vocab</code> or <code>wsbg:abr50</code> (the
        bibliography). Common prefixes
        (<code>bf:</code>, <code>arm:</code>, <code>arma:</code>, <code>armc:</code>, <code>wsbv:</code>, <code>prov:</code>,{" "}
        <code>skos:</code>, <code>wd:</code>) are already declared.
      </p>
      <form onSubmit={(e) => { e.preventDefault(); void run(text); }}>
        <label className="sort">
          Example
          <select value="" onChange={(e) => { const ex = EXAMPLES[Number(e.target.value)]; if (ex) setText(ex.query); }}>
            <option value="" disabled>
              Choose an example…
            </option>
            {EXAMPLES.map((ex, i) => (
              <option key={ex.name} value={i}>
                {ex.name}
              </option>
            ))}
          </select>
        </label>
        <textarea value={text} onChange={(e) => setText(e.target.value)} rows={12} spellCheck={false} aria-label="SPARQL query"
          onKeyDown={(e) => { if ((e.metaKey || e.ctrlKey) && e.key === "Enter") void run(text); }} />
        <button type="submit" className="primary" disabled={state.kind === "running" || !text.trim()}>
          {state.kind === "running" ? "Running…" : "Run query"}
        </button>
      </form>
      {state.kind === "error" && (
        <pre className="error" role="alert">
          {state.message}
        </pre>
      )}
      {state.kind === "done" && (
        <section>
          <p className="result-count" role="status">
            {state.result.rows.length} {state.result.rows.length === 1 ? "row" : "rows"} in {state.ms} ms
            <a href={queryUrl(state.query, "text/csv")}>CSV</a>
            <a href={queryUrl(state.query, "application/sparql-results+json")}>JSON</a>
          </p>
          <div className="table-scroll">
            <table className="members">
              <thead>
                <tr>
                  {state.result.vars.map((v) => (
                    <th key={v}>{v}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {state.result.rows.map((row, i) => (
                  <tr key={i}>
                    {state.result.vars.map((v) => (
                      <td key={v}>
                        <Cell value={row[v]} />
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </main>
  );
}
