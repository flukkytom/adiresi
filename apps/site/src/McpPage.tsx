import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const MCP_URL = `${API_URL}/mcp`;

const TOOLS = [
  {
    name: "resolve_address",
    what: "Everyday text, a Maps link, a place ID or a pin → the official building postcode, coordinates and confidence.",
  },
  {
    name: "suggest_addresses",
    what: "Typeahead suggestions for a partial address, the same data the widget dropdown uses.",
  },
  {
    name: "search_places",
    what: "Find a Nigerian place by name and get labelled candidates with coordinates.",
  },
  {
    name: "reverse_geocode",
    what: "Coordinates → a human-readable label like '39 Akinwunmi St, Yaba'.",
  },
  {
    name: "nearby_postcodes",
    what: "Every NIPOST-coded building within a radius of a point.",
  },
  {
    name: "lookup_postcode",
    what: "Validate a digital postcode. Legacy six-digit zips get recognised and explained too.",
  },
  {
    name: "explain_postcode",
    what: "Decode a code into state, LGA, district, cluster and building unit in plain language.",
  },
  {
    name: "lookup_legacy_zip",
    what: "What the old 6-digit code covered: locality, LGA, state, facility.",
  },
  {
    name: "create_capture_link",
    what: "A pin-confirm link for a customer outside your app, by URL or SMS.",
  },
  {
    name: "get_capture_status",
    what: "Check a capture link: pending, confirmed with postcode, or expired.",
  },
  {
    name: "watch_building",
    what: "No code yet? Register a watch and the contact gets notified by email or SMS if one is assigned.",
  },
  {
    name: "vault_lookup",
    what: "Check if a customer already has a pin-confirmed address, so repeat orders skip the whole capture flow.",
  },
  {
    name: "distance",
    what: "Road distance and ETA between two points: driving, two_wheeler, walking, bicycling or transit.",
  },
  {
    name: "create_geofence",
    what: "Register a circular fence around a depot, pin or market for enter/exit events.",
  },
  {
    name: "list_geofences",
    what: "Every geofence your organisation owns.",
  },
  {
    name: "delete_geofence",
    what: "Remove a fence and its tracked asset states.",
  },
  {
    name: "ping_geofences",
    what: "Report an asset's position; enter/exit transitions fire webhooks. Proof of delivery is a crossing.",
  },
  {
    name: "validate_phone",
    what: "Normalise a Nigerian number to +234 and detect the carrier: MTN, Airtel, Glo, 9mobile, ntel.",
  },
  {
    name: "validate_email",
    what: "Syntax check plus a live MX record lookup on the domain.",
  },
];

const CLIENT_CONFIG = `{
  "mcpServers": {
    "adiresi": {
      "type": "http",
      "url": "${MCP_URL}",
      "headers": {
        "X-API-Key": "adr_your_key_here"
      }
    }
  }
}`;

const CLAUDE_CODE_CMD = `claude mcp add --transport http adiresi ${MCP_URL} \\
  --header "X-API-Key: adr_your_key_here"`;

const OPENAI_TOOL = `// OpenAI Responses API — tools array
"tools": [{
  "type": "mcp",
  "server_label": "adiresi",
  "server_url": "${MCP_URL}",
  "headers": { "X-API-Key": "adr_your_key_here" }
}]`;

const CURL = `curl -X POST ${MCP_URL} \\
  -H "Content-Type: application/json" \\
  -H "Accept: application/json, text/event-stream" \\
  -H "X-API-Key: adr_your_key_here" \\
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/call",
       "params":{"name":"resolve_address",
                 "arguments":{"text":"opposite Mobil, after the second gate, Ibadan"}}}'`;

const STEPS = [
  {
    n: "01",
    title: "Get a key",
    body: "Sign in to the dashboard with Google and mint an adr_ key in a minute. No KYB, no approval queue.",
  },
  {
    n: "02",
    title: "Point your agent at /mcp",
    body: "Any MCP client that speaks streamable HTTP: Cursor, Windsurf, Claude Code, your own agent runtime. Paste the URL and your key as a header.",
  },
  {
    n: "03",
    title: "Ask in plain language",
    body: "\"Resolve this customer's address\", \"is LA 15 A09 CG 02 real?\", \"make a capture link for order 441\". The agent picks the right tool.",
  },
];

const USE_CASES = [
  {
    title: "Support and ops agents",
    body: "An agent handling a delivery complaint can resolve the customer's description, check the code and confirm what it points at, inside the conversation.",
  },
  {
    title: "Coding assistants",
    body: "While you build a checkout or onboarding flow, the assistant can test real resolves against live NIPOST data instead of guessing at fixtures.",
  },
  {
    title: "Field and data pipelines",
    body: "Agents cleansing address books or organising coverage can loop resolve, explain and watch over thousands of records with your own quota and metering.",
  },
];

export default function McpPage() {
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">MCP server</p>
        <h1 className="tool-title">
          Adiresi for <em>AI agents</em>.
        </h1>
        <p className="sub">
          The Model Context Protocol endpoint gives agents the same address
          tools your API key unlocks. Resolve addresses, check postcodes,
          reuse verified addresses, compute distances, geofence assets and
          validate contacts, all inside an agent conversation.
        </p>
      </section>

      <section className="steps band band-dark">
        <h2 className="section-title">Connect in three steps</h2>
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

      <section className="features band band-light">
        <h2 className="section-title">Client configuration</h2>
        <p className="sub" style={{ marginBottom: 24 }}>
          Endpoint: <code>{MCP_URL}</code>, streamable HTTP. Send your key in
          the <code>X-API-Key</code> header. Example for a Cursor or Windsurf{" "}
          <code>mcp.json</code>:
        </p>
        <pre className="code-block light">
          <code>{CLIENT_CONFIG}</code>
        </pre>
        <p className="sub" style={{ margin: "24px 0" }}>
          Or smoke-test it with curl:
        </p>
        <pre className="code-block light">
          <code>{CURL}</code>
        </pre>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Use it with Claude and OpenAI</h2>
        <div className="features-grid agent-grid">
          <div className="feature agent-card">
            <div className="agent-head">
              <img src="/anthropic.svg" alt="Anthropic" width="22" height="22" />
              <h3>Claude</h3>
            </div>
            <ol className="agent-steps">
              <li>
                In Claude.ai or Claude Desktop: <strong>Settings → Connectors →
                Add custom connector</strong>.
              </li>
              <li>
                Name it <code>adiresi</code>, paste <code>{MCP_URL}</code> as the
                remote MCP URL.
              </li>
              <li>
                Under advanced settings add the header{" "}
                <code>X-API-Key: adr_…</code>, then save.
              </li>
            </ol>
            <p className="muted">With Claude Code it's one command:</p>
            <pre className="code-block light small">
              <code>{CLAUDE_CODE_CMD}</code>
            </pre>
          </div>
          <div className="feature agent-card">
            <div className="agent-head">
              <img src="/openai.svg" alt="OpenAI" width="22" height="22" />
              <h3>OpenAI</h3>
            </div>
            <ol className="agent-steps">
              <li>
                In ChatGPT: <strong>Settings → Connectors</strong>, enable{" "}
                <strong>Developer mode</strong>, then create a connector.
              </li>
              <li>
                Set the MCP URL to <code>{MCP_URL}</code> and authenticate with{" "}
                <code>X-API-Key: adr_…</code>.
              </li>
              <li>
                The tools appear in your chats; agent calls meter to your
                dashboard as usual.
              </li>
            </ol>
            <p className="muted">In the API it's one entry in the tools array:</p>
            <pre className="code-block light small">
              <code>{OPENAI_TOOL}</code>
            </pre>
          </div>
        </div>
      </section>

      <section className="features band band-dark">
        <h2 className="section-title">Every tool on your key</h2>
        <div className="features-grid">
          {TOOLS.map((t) => (
            <div className="feature" key={t.name}>
              <h3>
                <code>{t.name}</code>
              </h3>
              <p>{t.what}</p>
            </div>
          ))}
        </div>
        <p className="sub" style={{ marginTop: 28 }}>
          Same key, same quota, same metering. Agent calls show up in your
          dashboard as <code>mcp/&lt;tool&gt;</code> usage events.
        </p>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Where this lands</h2>
        <div className="features-grid">
          {USE_CASES.map((u) => (
            <div className="feature" key={u.title}>
              <h3>{u.title}</h3>
              <p>{u.body}</p>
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
            <h3>Get your key →</h3>
            <p>Sign in and mint a test key in the dashboard.</p>
          </a>
          <a className="seg-cta-card" href="/features">
            <h3>Full feature list →</h3>
            <p>Everything on the API surface, endpoints included.</p>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
