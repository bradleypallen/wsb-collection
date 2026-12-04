import { Link } from "react-router-dom";
import { API, rows } from "../api";
import { Await } from "../components/common";
import { useIndex, useLoaded, useTitle } from "../hooks";
import { BASE } from "../rdf";

const LAYERS = `
SELECT ?graph ?title ?triples ?dump WHERE {
  GRAPH wsbg:meta { ?graph a void:Dataset ; dcterms:title ?title ; void:triples ?triples ; void:dataDump ?dump }
} ORDER BY DESC(?triples)`;

export function About() {
  useTitle("About");
  const index = useIndex();
  const layers = useLoaded("layers", () => rows(LAYERS));
  return (
    <main className="page narrow prose">
      <h1>About this collection</h1>
      <p>
        An evolving experiment in applying linked data principles to descriptive bibliography: a catalogue of a personal
        collection of works by and about William S. Burroughs, described with BIBFRAME and the Art and Rare Materials
        ontologies.
      </p>
      <p>
        <Link to="/data/Agent/bradley-p-allen">Bradley P. Allen</Link> owns the collection and is responsible for this
        site.
      </p>
      <Await of={index} what="the collection">
        {(items) => (
          <p>
            The collection holds <Link to="/">{items.length} items</Link>.{" "}
            {items.filter((i) => i.features.length > 0).length} of them carry structured facts about the particular copy
            (signatures, inscriptions, limitation, former owners, condition) read from the collector’s notes. Each such fact
            quotes the passage it was read from, and the item page shows that passage highlighted.
          </p>
        )}
      </Await>

      <h2>The bibliography</h2>
      <Await of={index} what="the collection">
        {(items) => (
          <p>
            Copies are identified against Brian E. C. Schottlaender’s{" "}
            <a href="https://escholarship.org/uc/item/61h5s0mr">
              <cite>Anything But Routine: A Selectively Annotated Bibliography of William S. Burroughs</cite>, version 5.0
            </a>{" "}
            (2023). Every entry of it has an address here, whether or not the collection holds a copy: its{" "}
            <Link to="/data/Work">works</Link> and <Link to="/data/Instance">editions</Link> are published with the
            citation as printed. {items.filter((i) => i.abr50.length > 0).length} of the {items.length} items are matched
            to an edition in it.
          </p>
        )}
      </Await>
      <p>
        That layer was made by program from the text of the bibliography. The citation on each edition, and the
        heading on each work, are as printed. Titles and publication statements were then read by a language model and
        kept only where they are found word for word in the citation or the heading. The physical description was
        split by rule and has not been reviewed, so where a field and the citation disagree the citation is right. The publishers, places
        and authors it names are the same <Link to="/data/Agent">records</Link> the collection uses where it has one,
        and a string that is not safely a name is left as text. Each copy is recorded against its edition in version
        5.0. Where a note in the bibliography says an edition includes numbered or lettered copies, that group is
        a <Link to="/data/Series">limitation series</Link> with an address of its own, and a copy whose own note gives
        its number or letter is listed under it. Where a note names a later <Link to="/data/Impression">printing</Link>,
        an <Link to="/data/Issue">issue</Link>, a <Link to="/data/State">state</Link> or
        a <Link to="/data/Variant">variant</Link>, that too has an address, with the point that tells it apart in the
        note’s own words; what each is called follows the word the note uses. The collector’s notes cite the numbers of version 4.0, most of
        which changed in 5.0; each 4.0 number still resolves and points to the entry that replaced it. The bibliography
        is used under its{" "}
        <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">Creative Commons Attribution-NonCommercial-ShareAlike 4.0</a>{" "}
        licence.
      </p>

      <h2>How the data is layered</h2>
      <p>
        The description written by hand is kept apart from what programs derived from it. Each layer is a named graph, so
        a query can use the hand-made description alone or include the derived layers.
      </p>
      <Await of={layers} what="the layers">
        {(list) => (
          <table className="members">
            <thead>
              <tr>
                <th>Layer</th>
                <th>What it holds</th>
                <th className="num">Statements</th>
                <th>Download</th>
              </tr>
            </thead>
            <tbody>
              {list.map((l) => (
                <tr key={l.graph}>
                  <td className="layer">
                    <code>wsbg:{l.graph!.slice(l.graph!.lastIndexOf("/") + 1)}</code>
                  </td>
                  <td>{l.title}</td>
                  <td className="num">{Number(l.triples).toLocaleString()}</td>
                  <td>
                    <a href={`${API}${l.dump!.slice(BASE.length)}`}>Turtle</a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Await>

      <h2>Using the data</h2>
      <ul>
        <li>
          Every identifier beginning <code>{BASE}/data/</code> resolves: a browser gets a page, a program asking for RDF
          gets Turtle, JSON-LD, N-Triples, RDF/XML or TriG. Add <code>.ttl</code> or <code>.jsonld</code> to an address to
          pick a format by hand.
        </li>
        <li>
          A <Link to="/sparql">SPARQL endpoint</Link> answers queries at <code>{BASE}/sparql</code>.
        </li>
        <li>
          Everything can be downloaded as <a href={`${API}/dumps/all.nq`}>N-Quads</a> or{" "}
          <a href={`${API}/dumps/all.trig`}>TriG</a>, and the dataset is described in{" "}
          <a href={`${API}/.well-known/void`}>VoID</a>.
        </li>
      </ul>

      <h2>Links to other datasets</h2>
      <p>
        People, publishers and places are linked to Wikidata, and through it to VIAF, the Library of Congress and ISNI.
        A link marked <em>exact</em> was corroborated by something independent of the name; one marked <em>close</em> is a
        plausible, unique candidate that nothing else confirms, and may be wrong. Each record page says how its links were
        made.
      </p>

      <h2>Licence</h2>
      <p>
        The data is available under a{" "}
        <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">Creative Commons Attribution-NonCommercial-ShareAlike 4.0</a>{" "}
        licence; the software, and the vocabulary and shapes with it, under the MIT licence. Both are on{" "}
        <a href="https://github.com/bradleypallen/wsb-collection">GitHub</a>.
      </p>
    </main>
  );
}
