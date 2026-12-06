import { Link } from "react-router-dom";
import { API, fetchDoc } from "../api";
import { Await, BibliographyLink, DataLinks, Ref } from "../components/common";
import { useLoaded, useTitle } from "../hooks";
import { BASE, NS, pathOf } from "../rdf";

// /abr50 is this site's rendering of Anything But Routine 5.0 (wsb:abr50, a void:Dataset): every
// entry as a work and its editions. It is not the bibliography, which has a record of its own
// (BOOK) that says where it is published. The generic resource page is for things under /data
// and /vocab, so this address had no page and a browser was told "Not found".
const PATH = "/abr50";
const IRI = BASE + PATH;
const BOOK = "/data/Instance/anything-but-routine-5.0";
const BOOK_IRI = BASE + BOOK;
const ESTABLISHED_BY = NS.wsbv + "establishedBy";
// What a note of the bibliography tells apart within an edition: the list it has here, and
// the word for one and for several.
const WITHIN: [string, string, string][] = [
  ["Series", "limitation series", "limitation series"],
  ["Impression", "printing", "printings"],
  ["Issue", "issue", "issues"],
  ["State", "state", "states"],
  ["Variant", "variant", "variants"],
];

export function Bibliography() {
  useTitle("Anything But Routine 5.0 as linked data");
  // Two documents: the rendering's own description, and the record of the bibliography it is made from.
  const docs = useLoaded(PATH, () => Promise.all([fetchDoc(PATH), fetchDoc(BOOK)]));
  return (
    <main className="page narrow prose">
      <header>
        <p className="eyebrow">A layer of this dataset</p>
        <h1>
          <cite>Anything But Routine</cite> 5.0 as linked data
        </h1>
      </header>
      <p>
        A rendering, made by program, of Brian E. C. Schottlaender’s{" "}
        <BibliographyLink>
          <cite>Anything But Routine: A Selectively Annotated Bibliography of William S. Burroughs</cite>, version 5.0
        </BibliographyLink>{" "}
        (2023), the bibliography the copies in this collection are identified against. It is not the bibliography.
      </p>
      <Await of={docs} what="the description of the bibliography">
        {([, book]) => {
          const online = book?.refs(BOOK_IRI, NS.bf + "electronicLocator")[0];
          return online ? (
            <p>
              The bibliography itself is published at{" "}
              <a href={online} target="_blank" rel="noreferrer" className="external">
                {online}
              </a>
              : read it and cite it there.
            </p>
          ) : null;
        }}
      </Await>

      <h2>Whose it is</h2>
      <Await of={docs} what="the description of the bibliography">
        {([g, book]) => {
          const holder = g?.refs(IRI, NS.dcterms + "rightsHolder")[0];
          const rights = book?.text(BOOK_IRI, NS.dcterms + "rights");
          const licence = g?.refs(IRI, NS.dcterms + "license")[0];
          return (
            <>
              <p>
                The bibliography is the work of {holder ? <Ref iri={holder} graph={g!} /> : "Brian E. C. Schottlaender"},
                who holds the copyright in it.{rights ? " Its closing notice reads:" : ""}
              </p>
              {rights && <p className="citation">{rights}</p>}
              <p>
                It is used here under that licence,{" "}
                <a href={licence ?? "https://creativecommons.org/licenses/by-nc-sa/4.0/legalcode"} target="_blank" rel="noreferrer" className="external">
                  Creative Commons Attribution-NonCommercial-ShareAlike 4.0
                </a>
                , and this rendering is offered under the same one.
              </p>
            </>
          );
        }}
      </Await>

      <h2>What the rendering holds</h2>
      <p>
        Every numbered entry is a <Link to="/data/Work">work</Link> and every lettered edition an{" "}
        <Link to="/data/Instance">edition</Link>, each with an address of its own, whether or not the collection holds a
        copy. The citation on each edition, and the heading on each work, are as printed.
      </p>
      <p>
        Titles and publication statements were read by a language model and kept only where they are found word for
        word in the citation or the heading. The physical description was split by rule and has not been reviewed.
        Where a field and the citation disagree, the citation is right, and where this rendering and the bibliography
        disagree, the bibliography is.
      </p>
      <Await of={docs} what="what was read from the bibliography’s notes">
        {([, book]) => {
          const made = (book?.inbound(BOOK_IRI) ?? []).filter(({ p }) => p === ESTABLISHED_BY).map(({ s }) => pathOf(s) ?? "");
          const counts = WITHIN.map(([cls, one, many]) => {
            const n = made.filter((p) => p.startsWith(`/data/${cls}/`)).length;
            return { cls, n, words: n === 1 ? one : many };
          }).filter(({ n }) => n > 0);
          return (
            <p>
              Where a note says an edition includes numbered or lettered copies, or names a later printing, an issue, a
              state or a variant, that has an address too. Where the note gives the point that tells one apart, it is
              kept in the note’s own words.
              {counts.length > 0 && (
                <>
                  {" "}
                  There are{" "}
                  {counts.map(({ cls, n, words }, i) => (
                    <span key={cls}>
                      {i > 0 && (i === counts.length - 1 ? " and " : ", ")}
                      <Link to={`/data/${cls}`}>
                        {n.toLocaleString()} {words}
                      </Link>
                    </span>
                  ))}
                  .
                </>
              )}{" "}
              What each is called follows the word the note uses.
            </p>
          );
        }}
      </Await>

      <h2>Earlier versions</h2>
      <p>
        The bibliography enters itself, at <Link to="/data/Work/abr50-i12">I12</Link>, with its versions 1.0 to 4.0 and
        the address each is posted at. The collector’s notes cite the numbers of version 4.0, most of which changed in
        5.0. A 4.0 number that has a successor in 5.0 still resolves here and points to it.
      </p>

      <h2>Using it</h2>
      <ul>
        <li>
          The whole rendering can be downloaded as <a href={`${API}/dumps/abr50.ttl`}>Turtle</a>.
        </li>
        <li>
          In a <Link to="/sparql">query</Link> it is the named graph <code>wsbg:abr50</code>.
        </li>
        <li>
          <Link to="/about">About this collection</Link> says how it sits beside the catalogue and the other layers.
        </li>
      </ul>
      <DataLinks path={PATH} iri={IRI} />
    </main>
  );
}
