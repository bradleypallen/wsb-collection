import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { rows } from "../api";
import { Await } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE, bibliographyNumber } from "../rdf";
import { fold } from "../search";

const TITLES: Record<string, string> = {
  Agent: "Agents",
  Work: "Works",
  Instance: "Editions",
  Place: "Places of publication",
  Role: "Roles",
  Classification: "Sections of the bibliography",
  Series: "Limitation series",
  Impression: "Impressions (printings)",
  Issue: "Issues",
  State: "States",
  Variant: "Variants",
};

// What the list is of, where the heading alone does not say.
const NOTES: Record<string, string> = {
  Series: "Groups of numbered or lettered copies within an edition, read from the notes of Schottlaender’s Anything But Routine 5.0. A copy is listed under a series when its own note gives a number or letter that picks out exactly one.",
  Impression: "Later printings of an edition that a note in Schottlaender’s Anything But Routine 5.0 names: by number (“2nd printing”) or by year (“Reprinted in 1970”). A copy is listed under one when its own note says which printing it is and exactly one answers.",
  Issue: "Groups of copies that a note in Schottlaender’s Anything But Routine 5.0 calls an issue or a reissue. Limitation series are issues too, and have a list of their own.",
  State: "Copies that a note in Schottlaender’s Anything But Routine 5.0 calls a state, with the point that tells them apart. A copy is listed under one when its own note says which state it shows.",
  Variant: "Copies that a note in Schottlaender’s Anything But Routine 5.0 calls variants, or calls “issues” in quotation marks of its own. Which came first, or what the difference amounts to, is not settled.",
  Agent: "People, publishers, booksellers and others named in the collection and in Schottlaender’s Anything But Routine 5.0. Untick the box to include those with no copy in the collection.",
  Place: "Places from the collection and from Schottlaender’s Anything But Routine 5.0. Untick the box to include those with no copy in the collection.",
  Work: "Entries of Schottlaender’s Anything But Routine 5.0. A record made under a version 4.0 number is reached from the entry that replaces it.",
  Instance: "Editions listed in Schottlaender’s Anything But Routine 5.0, and version 5.0 of that bibliography itself, which it does not list. A record made under a version 4.0 number is reached from the edition that replaces it.",
};

interface Member {
  path: string;
  label: string;
  number: string;
  kind: string;
  items: number;
  editions: number;
  linked: boolean;
}

// Members of one class with a name and whether each is linked out. A record that a later
// one replaces (a 4.0 number that 5.0 renumbered) is left to its successor's page.
const membersQuery = (cls: string) => `
SELECT ?s (SAMPLE(?name) AS ?label) (MAX(?person) AS ?isPerson) (MAX(?fromNote) AS ?minted) (MAX(?wd) AS ?linked) WHERE {
  ?s a ?type . FILTER(STRSTARTS(STR(?s), "${BASE}/data/${cls}/"))
  FILTER NOT EXISTS { ?newer dcterms:replaces ?s }
  OPTIONAL { ?s rdfs:label|dc:title ?name }
  OPTIONAL { ?s a bf:Person . BIND(1 AS ?person) }
  OPTIONAL { ?s wsbv:mintedFrom ?source . BIND(1 AS ?fromNote) }
  OPTIONAL { ?s skos:exactMatch|skos:closeMatch ?m . BIND(1 AS ?wd) }
} GROUP BY ?s`;

// How many items touch each member. Every branch starts from the items, of which there are a
// few hundred, so it costs the same however many members the class has. The item pattern is
// written inside each branch on purpose: stated once after the UNION, the store works out every
// connection in the dataset first and only then keeps the items, which took 1.7 seconds for
// agents (4.6 on the live service) against a few milliseconds this way. An item's edition is the
// 5.0 edition data.ttl names and, through dcterms:replaces, the 4.0 record it took the place of.
const countsQuery = (cls: string) => `
SELECT ?s (COUNT(DISTINCT ?item) AS ?items) WHERE {
  { ?item a bf:Item ; bf:itemOf/dcterms:replaces? ?i .
    { ?i bf:instanceOf? ?s } UNION { ?i bf:classification/rdfs:subClassOf* ?s }
    UNION { ?i bf:contribution/bf:agent ?s } UNION { ?i bf:instanceOf/bf:contribution/bf:agent ?s }
    UNION { ?i bf:provisionActivity/bf:agent ?s } UNION { ?i bf:provisionActivity/bf:place ?s } }
  UNION { ?item a bf:Item ; (arm:markedBy|arm:hasItemHistory|bf:hasPart)+/bf:contribution/bf:agent ?s }
  UNION { ?item a bf:Item ; wsbv:inSeries|wsbv:inImpression|wsbv:inState ?s }
  FILTER(STRSTARTS(STR(?s), "${BASE}/data/${cls}/"))
} GROUP BY ?s`;

// How many editions of the bibliography name each publisher, author, contributor or place. An
// author is recorded on the work, so the count is of that work's editions; an editor or
// translator is recorded on the edition that credits them. An edition the bibliography lists
// has its citation: version 5.0 of the bibliography itself is an instance here and is not one.
const editionsQuery = (cls: string) => `
SELECT ?s (COUNT(DISTINCT ?e) AS ?editions) WHERE {
  GRAPH wsbg:abr50 {
    ?e a bf:Instance ; dcterms:bibliographicCitation ?cited .
    { ?e bf:provisionActivity/(bf:agent|bf:place) ?s } UNION { ?e bf:instanceOf/bf:contribution/bf:agent ?s }
    UNION { ?e bf:contribution/bf:agent ?s }
  }
  FILTER(STRSTARTS(STR(?s), "${BASE}/data/${cls}/"))
} GROUP BY ?s`;
const NAMED_IN_EDITIONS = new Set(["Agent", "Place"]);

function List({ cls, members }: { cls: string; members: Member[] }) {
  const [filter, setFilter] = useState("");
  const [onlyPresent, setOnlyPresent] = useState(cls === "Work" || cls === "Instance" || NAMED_IN_EDITIONS.has(cls));
  // A series is listed after its edition, so the list reads in the bibliography's order.
  const counted = NAMED_IN_EDITIONS.has(cls);
  const shown = useMemo(() => {
    const words = fold(filter).split(" ").filter(Boolean);
    return members.filter((m) => (!onlyPresent || m.items > 0) && words.every((w) => ` ${fold(m.label)} ${fold(m.number)}`.includes(` ${w}`)));
  }, [members, filter, onlyPresent]);
  const kinds = cls === "Agent";
  const numbered = members.some((m) => m.number);
  return (
    <main className="page narrow">
      <h1>{TITLES[cls] ?? cls}</h1>
      {NOTES[cls] && <p className="muted">{NOTES[cls]}</p>}
      <div className="search-bar">
        <input type="search" value={filter} onChange={(e) => setFilter(e.target.value)} placeholder={numbered ? "Filter by name or number…" : "Filter by name…"} aria-label="Filter by name" />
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
            {numbered && <th>Number</th>}
            <th>Name</th>
            {kinds && <th>Kind</th>}
            <th className="num">Items</th>
            {counted && <th className="num" title="Editions in Anything But Routine 5.0 that name it">Editions</th>}
            <th>Linked</th>
          </tr>
        </thead>
        <tbody>
          {shown.map((m) => (
            <tr key={m.path}>
              {numbered && <td className="muted nowrap">{m.number}</td>}
              <td>
                <Link to={m.path}>{m.label}</Link>
              </td>
              {kinds && <td className="muted nowrap">{m.kind}</td>}
              <td className="num">{m.items || ""}</td>
              {counted && <td className="num">{m.editions || ""}</td>}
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
    const [result, counted, named] = await Promise.all([
      rows(membersQuery(cls)), rows(countsQuery(cls)),
      NAMED_IN_EDITIONS.has(cls) ? rows(editionsQuery(cls)) : Promise.resolve([]),
    ]);
    const items = new Map(counted.map((r) => [r.s!, Number(r.items ?? 0)]));
    const editions = new Map(named.map((r) => [r.s!, Number(r.editions ?? 0)]));
    return result
      .map((r) => ({
        path: r.s!.slice(BASE.length),
        label: r.label ?? r.s!.slice(r.s!.lastIndexOf("/") + 1),
        number: bibliographyNumber(r.s!),
        // Names met only in item notes carry no type beyond "agent".
        kind: r.isPerson ? "person" : r.minted ? "named in a note" : "publisher",
        items: items.get(r.s!) ?? 0,
        editions: editions.get(r.s!) ?? 0,
        linked: Boolean(r.linked),
      }))
      .sort((a, b) => fold(a.label).localeCompare(fold(b.label)) || a.number.localeCompare(b.number, undefined, { numeric: true }));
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
