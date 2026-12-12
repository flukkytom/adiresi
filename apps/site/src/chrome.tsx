import { useEffect, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
export const CONSOLE_URL =
  import.meta.env.VITE_CONSOLE_URL ?? "http://localhost:5180";
const CONTACT = "mailto:support@adiresi.com.ng?subject=Adiresi collaboration";

function LogoMark() {
  return (
    <svg className="logo-mark" viewBox="0 0 32 32" aria-hidden="true">
      <circle cx="16" cy="16" r="15.5" fill="#00c46a" />
      <path
        d="M16 8.5 9.5 23.5M16 8.5l6.5 15M12.3 18.7h7.4"
        stroke="#04110a"
        strokeWidth="2.8"
        strokeLinecap="round"
        fill="none"
      />
    </svg>
  );
}

export function BrandWord({ beta = true }: { beta?: boolean }) {
  return (
    <>
      <LogoMark />
      Àdírẹ́sì<span className="brand-dot">.</span>
      {beta && <span className="brand-beta">beta</span>}
    </>
  );
}

function ApiCounter() {
  const [total, setTotal] = useState<number | null>(null);
  useEffect(() => {
    fetch(`${API_URL}/v1/stats/public`)
      .then((r) => (r.ok ? r.json() : null))
      .then((d) => d && setTotal(d.total_calls))
      .catch(() => {});
  }, []);
  if (total === null) return null;
  return (
    <p className="api-counter">
      <span className="api-counter-n">{total.toLocaleString()}</span> address
      lookups served
    </p>
  );
}

export function SiteNav() {
  const signedIn = document.cookie.includes("adr_in=1");
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);
  return (
    <nav className="nav">
      <a href="/" className="brand">
        <BrandWord />
      </a>
      <button
        className={`nav-toggle${open ? " open" : ""}`}
        aria-label={open ? "Close menu" : "Open menu"}
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
      >
        <span />
        <span />
        <span />
      </button>
      <div className={`nav-links${open ? " open" : ""}`}>
        <a href="/features" onClick={close}>The Product</a>
        <a href="/use-cases" onClick={close}>Use cases</a>
        <a href="/postcode" onClick={close}>Find my postcode</a>
        <a href="/geo" onClick={close}>Explorer</a>
        <a href="/mcp" onClick={close}>@MCP</a>
        <a href="/developers" onClick={close}>Developers</a>
        <a
          href={CONSOLE_URL}
          className="nav-cta"
          target="_blank"
          rel="noreferrer"
          onClick={close}
        >
          {signedIn ? "Dashboard" : "Get started"}
        </a>
      </div>
    </nav>
  );
}

export function SiteFooter() {
  return (
    <footer className="footer footer-rich">
      <div className="footer-grid">
        <div className="footer-brand">
          <a href="/" className="brand">
            <BrandWord />
          </a>
          <p>The address layer for Nigeria.</p>
          <ApiCounter />
        </div>

        <div className="footer-col">
          <h4>Product</h4>
          <a href="/features">All features</a>
          <a href="/use-cases">Use cases</a>
          <a href="/business">For businesses</a>
          <a href="/commerce">For commerce</a>
          <a href={CONSOLE_URL} target="_blank" rel="noreferrer">
            Dashboard
          </a>
          <a href="/#get-started">Get started</a>
        </div>

        <div className="footer-col">
          <h4>Tools</h4>
          <a href="/postcode">Find my postcode</a>
          <a href="/geo">Explorer</a>
          <a href="/zip">Old zip → new code</a>
        </div>

        <div className="footer-col">
          <h4>Developers</h4>
          <a href="/developers">Developer hub</a>
          <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer">
            API docs
          </a>
          <a href="/mcp">MCP server</a>
          <a href="https://pypi.org/project/adiresi/" target="_blank" rel="noreferrer">
            Python SDK
          </a>
          <a href="https://www.npmjs.com/package/@adiresi/sdk" target="_blank" rel="noreferrer">
            JS SDK
          </a>
        </div>

        <div className="footer-col">
          <h4>Company</h4>
          <a href="/about">About</a>
          <a href="/faq">FAQ</a>
          <a href={CONTACT}>Collaborate with us</a>
        </div>

      </div>

      <div className="footer-bottom">
        <span>
          © 2026 Adiresi. The address layer for Nigeria.
        </span>
        <span className="footer-legal">
          <a href="/terms">Terms</a>
          <a href="/privacy">Privacy</a>
        </span>
      </div>
    </footer>
  );
}
