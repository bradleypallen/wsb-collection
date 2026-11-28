import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { rows } from "../api";
import { Await } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE } from "../rdf";
import { fold } from "../search";

const TITLES: Record<string, string> = {
  Agent: "People and publishers",
  Work: "Works",
  Instance: "Editions",
  Place: "Places of publication",
  Role: "Roles",
  Classification: "Sections of the bibliography",
};

interface Member {
  path: string;
  label: string;
  kind: string;
  items: number;
  linked: boolean;
}

// Members of one class with a name, how many items each touches, and whether it is linked out.
const query = (cls: string) => `
SELECT ?s (SAMPLE(?name) AS ?label) (MAX(?person) AS ?isPerson) (MAX(?fromNote) AS ?minted)
       (COUNT(DISTINCT ?item) AS ?items) (MAX(?wd) AS ?linked) WHERE {
  ?s a ?type . FILTER(STRSTARTS(STR(?s), "${BASE}/data/${cls}/"))
  OPTIONAL { ?s rdfs:label|dc:title ?name }
  OPTIONAL { ?s a bf:Person . BIND(1 AS ?person) }
  OPTIONAL { ?s wsbv:mintedFrom ?source . BIND(1 AS ?fromNote) }
  OPTIONAL { ?s skos:exactMatch|skos:closeMatch ?m . BIND(1 AS ?wd) }
  OPTIONAL {
    { ?item bf:itemOf ?i . { ?i bf:contribution/bf:agent ?s } UNION { ?i bf:instanceOf/bf:contribution/bf:agent ?s }
      UNION { ?i bf:provisionActivity/bf:agent ?s } UNION { ?i bf:provisionActivity/bf:place ?s }
      UNION { ?i bf:instanceOf ?s } UNION { ?i bf:classification/rdfs:subClassOf* ?s } }
    UNION { ?item bf:itemOf ?s }
    UNION { ?item (arma:hasActivity|arm:markedBy|armc:hasCustodialHistory|bf:hasPart)+/bf:agent ?s }
  }
} GROUP BY ?s`;

function List({ cls, members }: { cls: string; members: Member[] }) {
  const [filter, setFilter] = useState("");
  const [onlyPresent, setOnlyPresent] = useState(cls === "Work" || cls === "Instance");
  const shown = useMemo(() => {
    const words = fold(filter).split(" ").filter(Boolean);
    return members.filter((m) => (!onlyPresent || m.items > 0) && words.every((w) => ` ${fold(m.label)}`.includes(` ${w}`)));
  }, [members, filter, onlyPresent]);
  const kinds = cls === "Agent";
  return (
    <main className="page narrow">
      <h1>{TITLES[cls] ?? cls}</h1>
      <div className="search-bar">
        <input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="Filter by name…" aria-label="Filter by name" />
        <label className="check">
          <input type="checkbox" checked={onlyPresent} onChange={(e) => setOnlyPresent(e.target.checked)} /> Only those with items in the collection
        </label>
      </div>
      <p className="result-count" role="status">
        {shown.length} of {members.length}
      </p>
      <table className="members">
        <thead>
          <tr>
            <th>Name</th>
            {kinds && <th>Kind</th>}
            <th className="num">Items</th>
            <th>Linked</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((m) => (
            <tr key={m.path}>
              <td>
                <Link to={m.path}>{m.label}</Link>
              </td>
              {kinds && <td className="muted nowrap">{m.kind}</td>}
              <td className="num">{m.items || ""}</td>
              <td>{m.linked && <span className="chip quiet">linked</span>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </main>
  );
}

export function ClassList() {
  const { cls = "" } = useParams();
  useTitle(TITLES[cls] ?? cls);
  const safe = /^[A-Za-z]+$/.test(cls);
  const data = useLoaded(`class:${cls}`, async () => {
    if (!safe) return [];
    const result = await rows(query(cls));
    return result
      .map((r) => ({
        path: r.s!.slice(BASE.length),
        label: r.label ?? r.s!.slice(r.s!.lastIndexOf("/") + 1),
        // Names met only in item notes carry no type beyond "agent".
        kind: r.isPerson ? "person" : r.minted ? "named in a note" : "publisher",
        items: Number(r.items ?? 0),
        linked: Boolean(r.linked),
      }))
      .sort((a, b) => fold(a.label).localeCompare(fold(b.label)));
  });
  return (
    <Await of={data} what="this list">
      {(members) =>
        members.length === 0 ? (
          <main className="page narrow">
            <h1>Not found</h1>
            <p>There is no list at this address.</p>
          </main>
        ) : (
          <List cls={cls} members={members} />
        )
      }
    </Await>
  );
}
