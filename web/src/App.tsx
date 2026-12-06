import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useEffect } from "react";
import { Browse } from "./pages/Browse";
import { ItemPage } from "./pages/Item";
import { ResourcePage } from "./pages/Resource";
import { ClassList } from "./pages/ClassList";
import { SparqlPage } from "./pages/Sparql";
import { About } from "./pages/About";
import { Bibliography } from "./pages/Bibliography";
import { useTitle } from "./hooks";

function ScrollToTop() {
  const { pathname } = useLocation();
  // Braces matter: an effect must return nothing or a cleanup function, and scrollTo's
  // return value is not reliably undefined in every browser.
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [pathname]);
  return null;
}

function NotFound() {
  useTitle("Not found");
  return (
    <main className="page narrow">
      <h1>Not found</h1>
      <p>Nothing is published at this address.</p>
    </main>
  );
}

// The service answers an address that ends .html with this application, so the router is handed
// the extension and found no page for it ("Nothing is known about ….html"). The page is the one
// at the address without it.
export function withoutHtml(pathname: string): string | null {
  return /^\/(?:data|vocab)\/.+\.html$|^\/abr50\.html$/.test(pathname) ? pathname.slice(0, -".html".length) : null;
}

export function App() {
  const { pathname, search, hash } = useLocation();
  const plain = withoutHtml(pathname);
  if (plain) return <Navigate to={plain + search + hash} replace />;
  return (
    <>
      <ScrollToTop />
      <header className="site-header">
        <NavLink to="/" className="brand" end>
          <span className="brand-title">The William S. Burroughs Collection</span>
          <span className="brand-sub">of Bradley P. Allen</span>
        </NavLink>
        <nav aria-label="Sections">
          <NavLink to="/" end>
            Items
          </NavLink>
          <NavLink to="/data/Agent">Agents</NavLink>
          <NavLink to="/data/Work">Works</NavLink>
          <NavLink to="/data/Place">Places</NavLink>
          <NavLink to="/sparql">Queries</NavLink>
          <NavLink to="/about">About</NavLink>
        </nav>
      </header>
      <Routes>
        <Route path="/" element={<Browse />} />
        <Route path="/about" element={<About />} />
        <Route path="/abr50" element={<Bibliography />} />
        <Route path="/sparql" element={<SparqlPage />} />
        <Route path="/data/Item" element={<Navigate to="/" replace />} />
        <Route path="/data/Item/:slug" element={<ItemPage />} />
        <Route path="/data/:cls" element={<ClassList />} />
        <Route path="/data/*" element={<ResourcePage />} />
        <Route path="/vocab/*" element={<ResourcePage />} />
        <Route path="*" element={<NotFound />} />
      </Routes>
      <footer className="site-footer">
        <span>
          Data: <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/">CC BY-NC-SA 4.0</a>
        </span>
        <span>
          <a href="/dumps/all.nq">Download everything</a> · <a href="/.well-known/void">VoID</a> ·{" "}
          <a href="https://github.com/bradleypallen/wsb-collection">Source</a>
        </span>
      </footer>
    </>
  );
}
