import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { queryUrl, select, type Binding, type SelectResult } from "../api";
import { Ref } from "../components/common";
import { useTitle } from "../hooks";
import catalogue from "../questions.json";

interface Question {
  id: string;
  role: string;
  question: string;
  query: string;
}
// The competency questions the model is meant to answer, by who asks them. One file holds them:
// this page lists them, ONTOLOGY.md documents them, and a test runs every one on each build.
const ROLES: { name: string; about: string }[] = catalogue.roles;
const QUESTIONS: Question[] = catalogue.questions;
const BY_ID = new Map(QUESTIONS.map((q) => [q.id, q]));

function Cell({ value }: { value: Binding | undefined }) {
  if (!value) return null;
  if (value.type === "uri") return <Ref iri={value.value} />;
  return <>{value.value}</>;
}

export function SparqlPage() {
  useTitle("Queries");
  const [params, setParams] = useSearchParams();
  // "?cq=B1" names one of the questions below; "?q=" carries a whole query.
  const asked = BY_ID.get((params.get("cq") ?? "").toUpperCase());
  const initial = asked?.query ?? params.get("q") ?? QUESTIONS[0].query;
  const [text, setText] = useState(initial);
  const [state, setState] = useState<
    { kind: "idle" } | { kind: "running" } | { kind: "error"; message: string } | { kind: "done"; result: SelectResult; ms: number; query: string }
  >({ kind: "idle" });
  // The question the query in the box is, if it is one of them unchanged.
  const current = QUESTIONS.find((q) => q.query === text.trim());
  // Which groups of questions are open. Kept here, so that typing in the box does not close one.
  const [open, setOpen] = useState(() => new Set([(asked ?? QUESTIONS[0]).role]));

  async function run(query: string) {
    setState({ kind: "running" });
    const known = QUESTIONS.find((q) => q.query === query.trim());
    setParams(known ? { cq: known.id } : { q: query }, { replace: true });   // a question keeps its short address
    const started = performance.now();
    try {
      const result = await select(query);
      setState({ kind: "done", result, ms: Math.round(performance.now() - started), query });
    } catch (e) {
      setState({ kind: "error", message: e instanceof Error ? e.message : String(e) });
    }
  }

  function ask(q: Question) {
    setText(q.query);
    void run(q.query);
  }

  // A question or a query in the address is run on arrival, so an answer can be shared as a link.
  useEffect(() => {
    if (asked) void run(asked.query);
    else if (params.get("q")) void run(params.get("q")!);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <main className="page narrow sparql">
      <h1>Queries</h1>
      <p>
        Questions the data is meant to answer, for the different people who might ask them. Choosing one runs it and
        shows the query, which can then be changed. Queries are written in SPARQL and run against the public endpoint
        at <code>/sparql</code>, which any SPARQL client can use. It answers queries only. The default graph is every
        layer together; name one with <code>GRAPH wsbg:data</code>, <code>wsbg:links</code>,{" "}
        <code>wsbg:evidence</code>, <code>wsbg:series</code>, <code>wsbg:impressions</code>, <code>wsbg:vocab</code> or{" "}
        <code>wsbg:abr50</code> (the bibliography). Common prefixes (<code>bf:</code>, <code>arm:</code>,{" "}
        <code>armnote:</code>, <code>rbms:</code>, <code>wsbr:</code>, <code>wsbv:</code>, <code>prov:</code>, <code>skos:</code>,{" "}
        <code>wd:</code>) are already declared.
      </p>
      <section className="questions" aria-label="Questions by who asks them">
        {ROLES.map((role) => (
          <details key={role.name} open={open.has(role.name)}
            onToggle={(e) => {
              const now = e.currentTarget.open;
              setOpen((was) => {
                if (was.has(role.name) === now) return was;
                const next = new Set(was);
                if (now) next.add(role.name);
                else next.delete(role.name);
                return next;
              });
            }}>
            <summary>
              {role.name} <span className="muted">{role.about}</span>
            </summary>
            <ol>
              {QUESTIONS.filter((q) => q.role === role.name).map((q) => (
                <li key={q.id} className={current?.id === q.id ? "active" : undefined}>
                  <span className="muted">{q.id}</span>{" "}
                  <a href={`/sparql?cq=${q.id}`} onClick={(e) => { e.preventDefault(); ask(q); }}>
                    {q.question}
                  </a>
                </li>
              ))}
            </ol>
          </details>
        ))}
      </section>
      <form onSubmit={(e) => { e.preventDefault(); void run(text); }}>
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
          {BY_ID.get(params.get("cq") ?? "") && (
            <h2 className="asked">
              <span className="muted">{params.get("cq")}</span> {BY_ID.get(params.get("cq")!)!.question}
            </h2>
          )}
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
