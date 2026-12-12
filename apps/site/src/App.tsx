import { useEffect, useRef, useState } from "react";
import AboutPage from "./AboutPage";
import FeaturesPage from "./FeaturesPage";
import GeoPage from "./GeoPage";
import LegalPage from "./LegalPage";
import PostcodePage from "./PostcodePage";
import McpPage from "./McpPage";
import DevelopersPage from "./DevelopersPage";
import FaqPage from "./FaqPage";
import UseCasesPage from "./UseCasesPage";
import SegmentPage from "./SegmentPage";
import ZipPage from "./ZipPage";
import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";
import { legacyHashRedirect, useLinkInterceptor, useRoute } from "./router";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
// Dev-only demo key — set VITE_DEMO_KEY in .env (see .env.example). Never commit a real key.
const DEMO_KEY = import.meta.env.VITE_DEMO_KEY ?? "";

declare global {
  interface Window {
    Adiresi?: {
      mount: (
        el: HTMLElement,
        opts: {
          apiUrl: string;
          apiKey: string;
          onResolved?: (r: {
          postcode?: string | null;
          status: string;
          matched_label?: string | null;
          nearest_coded_m?: number | null;
        }) => void;
        },
      ) => { destroy(): void; setValue(v: string): void };
    };
  }
}

function useScript(src: string) {
  const [ready, setReady] = useState(false);
  useEffect(() => {
    const s = document.createElement("script");
    s.src = src;
    s.onload = () => setReady(true);
    document.body.appendChild(s);
    return () => {
      s.remove();
    };
  }, [src]);
  return ready;
}

interface WidgetHandle {
  destroy(): void;
  setValue(v: string): void;
}
interface DemoOutcome {
  status: string;
  postcode?: string | null;
  matched_label?: string | null;
  nearest_coded_m?: number | null;
}

function WidgetMount({
  onResolved,
  widgetRef,
}: {
  onResolved?: (r: DemoOutcome) => void;
  widgetRef?: { current: WidgetHandle | null };
}) {
  const ref = useRef<HTMLDivElement>(null);
  const ready = useScript(`${API_URL}/v1/widget.js`);

  useEffect(() => {
    if (!ready || !ref.current || !window.Adiresi) return;
    const w = window.Adiresi.mount(ref.current, {
      apiUrl: API_URL,
      apiKey: DEMO_KEY,
      onResolved: (r) => onResolved?.(r),
    });
    if (widgetRef) widgetRef.current = w;
    return () => w.destroy();
  }, [ready, onResolved]);

  return <div ref={ref} />;
}

const DEMO_EXAMPLES = [
  "Opposite Mobil filling station, Alausa, Ikeja",
  "Eko Hotel, Victoria Island",
  "12 Aminu Kano Crescent, Wuse II",
];

function LiveDemo() {
  const widgetRef = useRef<WidgetHandle | null>(null);
  const [outcome, setOutcome] = useState<DemoOutcome | null>(null);

  return (
    <div className="demo-card">
      <div className="demo-label">
        <span className="demo-dot" /> Find your postcode
      </div>
      <WidgetMount widgetRef={widgetRef} onResolved={setOutcome} />
      <div className="demo-try">
        <span>Try:</span>
        {DEMO_EXAMPLES.map((x) => (
          <button
            key={x}
            type="button"
            onClick={() => widgetRef.current?.setValue(x)}
          >
            {x}
          </button>
        ))}
      </div>
      {outcome?.status === "resolved" && (
        <p className="demo-note">
          An everyday description just became the official code for a door. On
          your checkout, that's one less "where exactly?" phone call per order.
        </p>
      )}
      {outcome?.status === "pending" && (
        <p className="demo-note">
          Not every building has a code yet. This one's placed and the gap is
          measured — leave an email and we'll let you know if a code is assigned.
        </p>
      )}
    </div>
  );
}

function BrowserMock() {
  return (
    <div className="browser-mock">
      <div className="browser-chrome">
        <span className="b-dot red" />
        <span className="b-dot yellow" />
        <span className="b-dot green" />
        <div className="b-url">lagosgadgets.ng/checkout</div>
      </div>
      <div className="browser-body">
        <div className="mock-checkout">
          <div className="mock-head">
            <span className="mock-store">Lagos Gadgets</span>
            <span className="mock-total">₦48,500</span>
          </div>
          <div className="mock-field">
            <span className="mock-label">Name</span>
            <div className="mock-input">Ada Obi</div>
          </div>
          <div className="mock-field">
            <span className="mock-label">Delivery address</span>
            <WidgetMount />
          </div>
          <div className="mock-btn">Pay ₦48,500</div>
        </div>
      </div>
    </div>
  );
}

const STEPS = [
  {
    n: "01",
    title: "Your customer describes it",
    body: "Street, landmark, Pidgin, a dropped pin, a Google Maps link. Whatever they actually know works. 'Opposite Mobil, after the second gate' is a valid address.",
  },
  {
    n: "02",
    title: "Adiresi finds the building",
    body: "AI parses the input, candidate places are ranked, and the engine snaps to the exact building on the NIPOST grid. Low confidence? A 10-second pin confirm settles it.",
  },
  {
    n: "03",
    title: "You get the official code",
    body: "The NIPOST building postcode, coordinates and a confidence score, by API, webhook or right in the widget. No code yet? It reaches your customers when one exists.",
  },
];

const FEATURES = [
  {
    title: "Free-form input engine",
    body: "Free text, landmarks, Pidgin, Maps links, parsed by AI into something geocodable.",
  },
  {
    title: "Typeahead capture",
    body: "A real suggestion dropdown: keyboard-navigable, debounced, Shadow-DOM isolated.",
  },
  {
    title: "Pin-confirm precision",
    body: "When the match needs eyes, the customer confirms on a map, or drops GPS if they're standing at the building.",
  },
  {
    title: "No dead ends",
    body: "A building with no code today doesn't stay a dead end — we keep checking as coverage grows, and push the code to your webhook.",
  },
  {
    title: "Reach them anywhere",
    body: "Capture links by SMS, QR codes for on-site capture, agent-assisted GPS. WhatsApp plugs into the same flow when you want it.",
  },
  {
    title: "Built for developers",
    body: "One script tag or one POST. Signed webhooks, API-key auth, sandbox keys, a console for usage and match rates.",
  },
];

function GetStarted() {
  const [email, setEmail] = useState("");
  const [company, setCompany] = useState("");
  const [useCase, setUseCase] = useState("");
  const [website, setWebsite] = useState(""); // honeypot — humans never see it
  const [state, setState] = useState<"idle" | "busy" | "done" | "err">("idle");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setState("busy");
    try {
      const r = await fetch(`${API_URL}/v1/early-access`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email,
          company: company || undefined,
          use_case: useCase || undefined,
          website: website || undefined,
        }),
      });
      if (!r.ok) throw new Error();
      setState("done");
    } catch {
      setState("err");
    }
  }

  return (
    <section className="getstarted band band-dark" id="get-started">
      <div className="gs-copy">
        <p className="eyebrow">Get started</p>
        <h2 className="section-title">Your own key in a minute</h2>
        <p>
          Sign in with Google, mint an <code>adr_</code> key yourself. Real
          resolve, suggest, capture and webhooks, tracked in your dashboard. No
          KYB, no waiting on us.
        </p>
        <a
          className="btn-primary gs-cta"
          href={CONSOLE_URL}
          target="_blank"
          rel="noreferrer"
        >
          Sign in and get a key
        </a>
        <p className="gs-alt">
          Prefer email?{" "}
          <a href="mailto:support@adiresi.com.ng?subject=Adiresi">
            support@adiresi.com.ng
          </a>
        </p>
      </div>
      <div className="gs-card">
        {state === "done" ? (
          <div className="gs-done">
            <h3>You're on the list.</h3>
            <p>
              We'll ping you as new capabilities land, like deep address detail,
              building intelligence, commerce plugins.
            </p>
          </div>
        ) : (
          <form onSubmit={submit}>
            <p className="gs-form-title">
              Or leave your email and we'll ping you as new capabilities land.
            </p>
            <label>
              Work email
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@yourcompany.ng"
              />
            </label>
            <label>
              Company <span className="opt">optional</span>
              <input
                value={company}
                onChange={(e) => setCompany(e.target.value)}
                placeholder="Lagos Gadgets Ltd"
              />
            </label>
            <label>
              What are you building? <span className="opt">optional</span>
              <textarea
                value={useCase}
                onChange={(e) => setUseCase(e.target.value)}
                placeholder="Checkout address capture for a Lagos delivery service…"
                rows={3}
              />
            </label>
            <input
              className="hp"
              type="text"
              tabIndex={-1}
              autoComplete="off"
              value={website}
              onChange={(e) => setWebsite(e.target.value)}
            />
            <button className="btn-primary" disabled={state === "busy"}>
              {state === "busy" ? "Sending…" : "Keep me posted"}
            </button>
            {state === "err" && (
              <p className="gs-err">Something went wrong. Try the email instead.</p>
            )}
          </form>
        )}
      </div>
    </section>
  );
}

const SNIPPET = `<div
  data-adiresi
  data-api-url="https://api.adiresi.com.ng"
  data-api-key="adr_…"
></div>
<script src="https://api.adiresi.com.ng/v1/widget.js"></script>`;

// Per-route title/description for search indexing. Aliases canonicalise to
// their real path so duplicate URLs don't compete.
const HOME_TITLE = "Àdírẹ́sì: Every Nigerian address, one postcode away";
const HOME_DESC =
  "Describe where you live the way you'd say it and get the official NIPOST building postcode, coordinates and a confidence score.";

const ROUTE_META: Record<string, [string, string]> = {
  "/": [HOME_TITLE, HOME_DESC],
  "/postcode": [
    "Find my postcode",
    "Type your address the way you'd say it and get the official NIPOST building postcode, plus a card you can keep and share.",
  ],
  "/geo": [
    "Postcode map explorer",
    "See which buildings already have postcodes around any point in Nigeria.",
  ],
  "/zip": [
    "Old 6-digit zip to new postcode",
    "What your old zip code actually covered, and how to get the building postcode that replaced it.",
  ],
  "/features": [
    "All features",
    "Resolve, suggest, capture links, verified addresses, distance, geofences and phone and email validation on one API.",
  ],
  "/use-cases": [
    "What are you building?",
    "Checkout capture, KYC verification, agent networks, delivery proofs: pick the job and see the calls.",
  ],
  "/business": [
    "Address verification for businesses",
    "Capture once, reuse forever: verified customer addresses with NIPOST postcodes for onboarding, KYC and delivery.",
  ],
  "/commerce": [
    "Address capture for commerce",
    "Customers describe the address the way they'd say it, street, landmark or estate, and you get the official building postcode.",
  ],
  "/developers": [
    "API, SDKs and MCP for developers",
    "REST API, Python and JavaScript SDKs, an MCP server for agents, an embeddable widget and webhooks. One key.",
  ],
  "/faq": [
    "Frequently asked questions",
    "What the digital postcode is, how to find yours, and how Adiresi fits around the official NIPOST system.",
  ],
  "/mcp": [
    "MCP server for AI agents",
    "Nineteen address tools on one streamable-HTTP endpoint. Works with Claude, Cursor, OpenAI and any MCP client.",
  ],
  "/about": [
    "About",
    "Why we built a Nigerian address layer on NIPOST's digital postcodes.",
  ],
  "/terms": ["Terms of service", "The terms covering use of Adiresi."],
  "/privacy": ["Privacy policy", "How Adiresi handles data."],
};

const ROUTE_CANON: Record<string, string> = {
  "/dev": "/developers",
  "/build": "/about",
};

function applyMeta(path: string) {
  const [title, desc] = ROUTE_META[path] ?? ROUTE_META["/"];
  const suffix = path === "/" ? "" : ` | Àdírẹ́sì`;
  const fullTitle = `${title}${suffix}`;
  const canon = `https://adiresi.com.ng${ROUTE_CANON[path] ?? path}`;
  document.title = fullTitle;
  document
    .querySelector('meta[name="description"]')
    ?.setAttribute("content", desc);
  document
    .querySelector('link[rel="canonical"]')
    ?.setAttribute("href", canon);
  for (const [sel, val] of [
    ['meta[property="og:title"]', fullTitle],
    ['meta[property="og:description"]', desc],
    ['meta[property="og:url"]', canon],
    ['meta[name="twitter:title"]', fullTitle],
    ['meta[name="twitter:description"]', desc],
  ]) {
    document.querySelector(sel)?.setAttribute("content", val);
  }
}

export default function App() {
  const path = useRoute();
  useLinkInterceptor();

  // One-shot redirect for links shared before real paths existed
  useEffect(() => {
    if (legacyHashRedirect()) window.dispatchEvent(new PopStateEvent("popstate"));
  }, []);

  useEffect(() => applyMeta(path), [path]);

  switch (path) {
    case "/build":
      return <AboutPage />;
    case "/about":
      return <AboutPage />;
    case "/features":
      return <FeaturesPage />;
    case "/postcode":
      return <PostcodePage />;
    case "/zip":
      return <ZipPage />;
    case "/geo":
      return <GeoPage />;
    case "/business":
      return <SegmentPage kind="business" />;
    case "/commerce":
      return <SegmentPage kind="commerce" />;
    case "/mcp":
      return <McpPage />;
    case "/developers":
    case "/dev":
      return <DevelopersPage />;
    case "/faq":
      return <FaqPage />;
    case "/use-cases":
      return <UseCasesPage />;
    case "/terms":
      return <LegalPage kind="terms" />;
    case "/privacy":
      return <LegalPage kind="privacy" />;
  }

  return (
    <div className="page">
      <SiteNav />

      <div className="hero-wrap">
        <img
          className="hero-bg"
          src="/images/olumo-rock.jpg"
          alt=""
          aria-hidden="true"
        />
        <section className="hero">
          <p className="eyebrow">The Nigerian address layer</p>
          <h1>
            From <em>"opposite Mobil, after the second gate"</em> to a postcode in
            seconds.
          </h1>
          <p className="sub">
            Adiresi turns how Nigerians actually describe where they live into the
            official NIPOST building postcode, typed, spoken or pinned. Built for
            checkout, onboarding and delivery.
          </p>
          <div className="hero-demo">
            <LiveDemo />
            <p className="env-note">
              <strong>We're on NIPOST's test environment.</strong> Better
              results come when we switch to NIPOST Live.
            </p>
          </div>
          <div className="hero-ctas">
            <a href="/#get-started" className="btn-primary">
              Add to your site
            </a>
            <a href={`${API_URL}/docs`} className="btn-ghost" target="_blank" rel="noreferrer">
              Read the docs →
            </a>
          </div>
        </section>

        <section className="stats">
          <div className="stats-grid">
            <div className="stat">
              <strong>₦50–80bn</strong>
              <span>
                lost every year to missed and failed deliveries in Nigeria.
                Federal Government estimate.
              </span>
            </div>
            <div className="stat">
              <strong>11</strong>
              <code className="stat-code">FC-02-C40-EY-24</code>
              <span>
                characters identify every addressable building in the country,
                from state down to the door.
              </span>
            </div>
            <div className="stat">
              <strong>5</strong>
              <span>
                geographic levels inside every code: state, LGA, district, area,
                building.
              </span>
            </div>
          </div>
          <p className="rock-caption">Olumo Rock, Abeokuta.</p>
        </section>
      </div>

      <section className="steps band band-light">
        <h2 className="section-title">How it works</h2>
        <div className="steps-grid">
          {STEPS.map((s) => (
            <div className="step" key={s.n}>
              <span className="step-n">{s.n}</span>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
            </div>
          ))}
        </div>
      </section>

      <section className="embed band band-light">
        <div className="embed-copy">
          <p className="eyebrow">Your address, portable</p>
          <h2 className="section-title">A card you'll actually keep</h2>
          <p>
            Look up a building and take its official postcode with you, as a
            branded card with the address it belongs to, the code and a scannable
            barcode that links straight back to it. Save the PDF, share it on
            WhatsApp, hand it to anyone who needs to find you.
          </p>
          <a className="btn-primary" href="/postcode">
            Get your card →
          </a>
        </div>
        <img
          className="card-img"
          src={`${API_URL}/v1/postcode-card.svg?code=FC-02-C40-EY-24&address=12%20Aminu%20Kano%20Crescent%2C%20Wuse%20II&locality=Abuja%20FCT&src=showcase`}
          alt="Adiresi postcode card: address, official postcode and scannable barcode"
        />
      </section>

      <section className="embed band band-dark" id="embed">
        <div className="embed-copy">
          <p className="eyebrow">Drop-in capture</p>
          <h2 className="section-title">Live in a day</h2>
          <p>
            One script tag and this is your checkout. Typeahead suggestions, pin
            confirm and the official postcode, straight into your page and your API.
            No forms to redesign, no backend to rebuild.
          </p>
          <pre className="code-block light">
            <code>{SNIPPET}</code>
          </pre>
        </div>
        <BrowserMock />
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Built for how Nigeria addresses work</h2>
        <div className="features-grid">
          {FEATURES.map((f) => (
            <div className="feature" key={f.title}>
              <h3>{f.title}</h3>
              <p>{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      <GetStarted />

      <SiteFooter />
    </div>
  );
}
