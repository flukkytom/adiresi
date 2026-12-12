import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

const CURL = `curl "${API_URL}/v1/resolve?text=opposite%20Mobil%2C%20Ikeja" \\
  -H "X-API-Key: adr_your_key_here"`;

const PY_SNIPPET = `from adiresi import Adiresi

adr = Adiresi("adr_your_key_here")
hit = adr.resolve("opposite Mobil, after the second gate, Ikeja")
print(hit["postcode"], hit["confidence"])`;

const JS_SNIPPET = `import { Adiresi } from "@adiresi/sdk";

const adr = new Adiresi("adr_your_key_here");
const hit = await adr.resolve("opposite Mobil, Ikeja");
console.log(hit.postcode, hit.confidence);`;

const STEPS = [
  {
    n: "01",
    title: "Get a key",
    body: "Sign in to the dashboard with Google and mint an adr_ key. No KYB, no approval queue, live in a minute.",
  },
  {
    n: "02",
    title: "Make one call",
    body: "Resolve a description into the official building postcode, coordinates and a confidence score. Curl or an SDK, same endpoint.",
  },
  {
    n: "03",
    title: "Wire it in",
    body: "Drop in the address widget, point an agent at the MCP server, or register a webhook for capture and geofence events.",
  },
];

const SDKS = [
  {
    lang: "Python",
    install: "pip install adiresi",
    snippet: PY_SNIPPET,
    registry: "https://pypi.org/project/adiresi/",
    registryName: "PyPI",
  },
  {
    lang: "JavaScript",
    install: "npm install @adiresi/sdk",
    snippet: JS_SNIPPET,
    registry: "https://www.npmjs.com/package/@adiresi/sdk",
    registryName: "npm",
  },
];

const GO_SNIPPET = `client, _ := postcode.NewClient()

res, _ := client.Lookup(ctx, "EK 01 A03 FK 01", postcode.Level1)
lat, lng, _ := postcode.Coordinates("EK-01-A03-FK-01")`;

const COMMUNITY_SDKS = [
  {
    lang: "Go",
    install: "go get github.com/abcubed3/postcode",
    snippet: GO_SNIPPET,
    registry: "https://pkg.go.dev/github.com/abcubed3/postcode",
    registryName: "pkg.go.dev",
    author: "Abdul Salam",
    authorUrl: "https://github.com/abcubed3",
    note: "Speaks to the NIPOST gateway directly — lookup, autocomplete, reverse and a CLI with its own MCP server. For when you want the raw API, or a head start on Go.",
  },
];

const MCP_URL = `${API_URL}/mcp`;

const MCP_CONFIG = `{
  "mcpServers": {
    "adiresi": {
      "type": "http",
      "url": "${MCP_URL}",
      "headers": { "X-API-Key": "adr_your_key_here" }
    }
  }
}`;

const SURFACES = [
  {
    title: "REST API",
    body: "Resolve, suggest, capture, vault, distance, geofences, validation, bulk cleanse and webhooks. Full reference in the interactive docs.",
    href: `${API_URL}/docs`,
    cta: "API reference →",
    external: true,
  },
  {
    title: "MCP server",
    body: "Nineteen tools for AI agents on one streamable-HTTP endpoint. Same key, same quota, metered as mcp/ calls.",
    href: "/mcp",
    cta: "Connect an agent →",
    external: false,
  },
  {
    title: "Address widget",
    body: "A script tag that turns any address field into typeahead with pin-confirm fallback. Shadow-DOM isolated, works in any checkout.",
    href: "/features",
    cta: "See the widget →",
    external: false,
  },
  {
    title: "Webhooks",
    body: "capture.confirmed, postcode.assigned, geofence.enter and geofence.exit pushed to your endpoint. Register URLs in the dashboard.",
    href: CONSOLE_URL,
    cta: "Open dashboard →",
    external: true,
  },
  {
    title: "Capture links",
    body: "Send a customer a link or SMS, they drop a pin on their doorstep, you get a verified address record back.",
    href: "/features",
    cta: "How capture works →",
    external: false,
  },
  {
    title: "Playground",
    body: "Every endpoint runnable from the dashboard with your key already attached. Resolve, distance, geofences, validation.",
    href: CONSOLE_URL,
    cta: "Try the playground →",
    external: true,
  },
];

export default function DevelopersPage() {
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">For developers</p>
        <h1 className="tool-title">
          One key, <em>every right way to build</em>.
        </h1>
        <p className="sub">
          The REST API, Python and JavaScript SDKs, an MCP server for agents,
          an embeddable address widget and webhooks, all on a single
          <code> adr_</code> key from the dashboard.
        </p>
      </section>

      <section className="steps band band-dark">
        <h2 className="section-title">Live in three steps</h2>
        <div className="steps-grid">
          {STEPS.map((s) => (
            <div className="step" key={s.n}>
              <span className="step-n">{s.n}</span>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
            </div>
          ))}
        </div>
        <pre className="code-block" style={{ marginTop: 32 }}>
          <code>{CURL}</code>
        </pre>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">SDKs on the registries</h2>
        <p className="sub" style={{ marginBottom: 24 }}>
          Typed clients covering the whole API surface. Published and
          installable today.
        </p>
        <div className="features-grid agent-grid">
          {SDKS.map((s) => (
            <div className="feature agent-card" key={s.lang}>
              <div className="agent-head">
                <h3>{s.lang}</h3>
              </div>
              <p className="muted">
                <code>{s.install}</code>
              </p>
              <pre className="code-block light small">
                <code>{s.snippet}</code>
              </pre>
              <p className="muted" style={{ marginTop: 12 }}>
                <a href={s.registry} target="_blank" rel="noreferrer">
                  View on {s.registryName} →
                </a>
              </p>
            </div>
          ))}
        </div>

        <p className="eyebrow" style={{ marginTop: 48 }}>
          From the community
        </p>
        <div className="features-grid agent-grid">
          {COMMUNITY_SDKS.map((s) => (
            <div className="feature agent-card" key={s.lang}>
              <div className="agent-head">
                <h3>{s.lang}</h3>
                <span className="feat-badge community">Community</span>
              </div>
              <p className="muted">{s.note}</p>
              <p className="muted">
                <code>{s.install}</code>
              </p>
              <pre className="code-block light small">
                <code>{s.snippet}</code>
              </pre>
              <p className="muted" style={{ marginTop: 12 }}>
                Built by{" "}
                <a href={s.authorUrl} target="_blank" rel="noreferrer">
                  {s.author}
                </a>{" "}
                ·{" "}
                <a href={s.registry} target="_blank" rel="noreferrer">
                  View on {s.registryName} →
                </a>
              </p>
            </div>
          ))}
        </div>
      </section>

      <section className="features band band-dark">
        <div className="embed">
          <div className="embed-copy">
            <p className="eyebrow">MCP server</p>
            <h2 className="section-title">
              The big models already speak it.
            </h2>
            <p>
              Claude, ChatGPT, Gemini and every MCP-capable agent plug straight
              into the address layer. One streamable-HTTP endpoint, nineteen
              tools — resolve everyday descriptions, confirm pins, reuse
              verified addresses, compute distances, run geofences — all
              metered on the same <code>adr_</code> key. No second integration,
              no separate auth.
            </p>
            <div className="mcp-chips">
              <span className="mcp-chip">
                <img src="/anthropic.svg" alt="" width="15" height="15" />{" "}
                Claude
              </span>
              <span className="mcp-chip">
                <img src="/openai.svg" alt="" width="15" height="15" /> ChatGPT
              </span>
              <span className="mcp-chip">Gemini</span>
              <span className="mcp-chip">Cursor</span>
              <span className="mcp-chip">Windsurf</span>
              <span className="mcp-chip">Your agent</span>
            </div>
            <p>
              <a href="/mcp">Connect your agent →</a>
            </p>
          </div>
          <pre className="code-block">
            <code>{MCP_CONFIG}</code>
          </pre>
        </div>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Pick your surface</h2>
        <div className="features-grid">
          {SURFACES.map((s) => (
            <div className="feature" key={s.title}>
              <h3>{s.title}</h3>
              <p>{s.body}</p>
              <a
                href={s.href}
                {...(s.external ? { target: "_blank", rel: "noreferrer" } : {})}
              >
                {s.cta}
              </a>
            </div>
          ))}
        </div>
      </section>

      <section className="seg-cta band band-dark">
        <div className="seg-cta-grid">
          <a
            className="seg-cta-card"
            href={CONSOLE_URL}
            target="_blank"
            rel="noreferrer"
          >
            <h3>Get your API key →</h3>
            <p>Sign in and mint a key in the dashboard.</p>
          </a>
          <a
            className="seg-cta-card"
            href={`${API_URL}/docs`}
            target="_blank"
            rel="noreferrer"
          >
            <h3>Read the docs →</h3>
            <p>Every endpoint, request and response, interactive.</p>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
