import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

interface Feature {
  title: string;
  body: string;
  api: string[];
  tryLabel?: string;
  tryHref?: string;
}

const LIVE: Feature[] = [
  {
    title: "Address resolve",
    body: "Free text, landmarks, Maps links, place IDs or pins → NIPOST building postcode + coordinates + confidence.",
    api: ["POST /v1/resolve"],
    tryLabel: "Playground → Resolve",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Typeahead suggest",
    body: "Debounced suggestion dropdown data. The type-ahead input your checkout expects.",
    api: ["GET /v1/suggest"],
    tryLabel: "Playground → Resolve",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Drop-in widget",
    body: "One script tag: typeahead, pin confirm and the postcode, Shadow-DOM isolated inside your page.",
    api: ["GET /v1/widget.js"],
    tryLabel: "Live demo on the homepage",
    tryHref: "#",
  },
  {
    title: "Capture links",
    body: "Generate a pin-confirm link for customers outside your app. Send by SMS, paste into WhatsApp, or print a QR.",
    api: ["POST /v1/capture", "GET /v1/capture/{token}/qr.png"],
    tryLabel: "Playground → Capture link",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "GPS + pin confirm",
    body: "The capture page geolocates, lets the customer drag the pin, and confirms the building.",
    api: ["POST /v1/capture/{token}/confirm"],
    tryLabel: "Create a link, open it",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Webhooks",
    body: "Signed events (resolution.completed, pending.resolved, geofence.enter, geofence.exit) pushed to your endpoint the moment they happen.",
    api: ["/v1/webhooks"],
    tryLabel: "Playground → Webhooks",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Verified-address vault",
    body: "Every confirmed address becomes a reusable record keyed to your customer. Returning customers skip the capture flow entirely.",
    api: ["GET /v1/vault/lookup"],
    tryLabel: "Playground → Tools",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Distance + ETA",
    body: "Road distance and travel time between two points: driving, okada, walking or transit, traffic-aware where it matters.",
    api: ["GET /v1/geo/distance"],
    tryLabel: "Playground → Tools",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Geofencing",
    body: "Draw a fence around a confirmed pin or a depot. Ping a device position and enter/exit webhooks tell you when it crossed: proof of arrival.",
    api: ["/v1/geofences", "POST /v1/geofences/ping"],
    tryLabel: "Playground → Geofences",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Contact validation",
    body: "Check a Nigerian phone number or email at signup: +234 normalisation, carrier detection and MX lookup.",
    api: ["GET /v1/validate/phone", "GET /v1/validate/email"],
    tryLabel: "Playground → Tools",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Pending-code tracking",
    body: "Un-coded buildings get re-polled as NIPOST coverage expands; the code arrives by webhook and SMS when it lands.",
    api: ["automatic"],
  },
  {
    title: "Bulk cleanse",
    body: "Send a list of addresses as your customers wrote them and get back postcodes, coordinates and confidence, as JSON or CSV.",
    api: ["POST /v1/cleanse", "GET /v1/cleanse/{id}/csv"],
    tryLabel: "Playground → Cleanse",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Find my postcode",
    body: "The free consumer tool. Describe a building the way you'd say it to a friend, get its official code.",
    api: ["/postcode"],
    tryLabel: "Find my postcode →",
    tryHref: "/postcode",
  },
  {
    title: "Notify when coded",
    body: "A building with no code yet? Anyone can leave an email and get notified if one gets assigned.",
    api: ["POST /v1/watch"],
    tryLabel: "Inside Find my postcode",
    tryHref: "/postcode",
  },
  {
    title: "Client SDKs",
    body: "Python and JavaScript packages that wrap the whole API: resolve, vault, distance, geofencing, validation and cleanse in typed one-liners.",
    api: ["sdks/python", "sdks/js"],
  },
  {
    title: "MCP server",
    body: "AI agents get the same address tools over the Model Context Protocol. Point any MCP client at /mcp with your key and it can resolve, suggest, look codes up and create capture links.",
    api: ["POST /mcp"],
    tryLabel: "Setup guide →",
    tryHref: "/mcp",
  },
  {
    title: "Early-access leads",
    body: "Your own key reads the leads your signup form collected. It's the start of the customer pipeline.",
    api: ["GET /v1/leads"],
    tryLabel: "Playground → Leads",
    tryHref: `${CONSOLE_URL}`,
  },
  {
    title: "Legacy zip bridge",
    body: "Old 6-digit zip on a form or in your database? Every resolve returns the matching legacy_postcode, and cleanse flags rows where a typed zip contradicts the real location.",
    api: ["GET /v1/legacy-zip/{code}", "legacy_postcode"],
    tryLabel: "Old code → new code",
    tryHref: "/zip",
  },
];

const SOON: Feature[] = [
  {
    title: "Deep address detail",
    body: "Level-2 lookups. A code comes back with its full administrative address: area, district, LGA and state names spelled out alongside the segment codes.",
    api: ["GET /v1/geo/lookup/{code}"],
  },
  {
    title: "Building intelligence",
    body: "Level-3 lookups. House address and building-use status per code. Verification-grade detail for KYC, lending and field operations.",
    api: ["GET /v1/geo/lookup/{code}"],
  },
  {
    title: "Commerce plugins",
    body: "WooCommerce, Shopify, Bumpa and Paystack Storefront apps. The widget without the code.",
    api: ["/commerce"],
  },
  {
    title: "Pickup-point finder",
    body: "\"Which hub serves this address\": nearest depot/station on the NIPOST grid for delivery routing.",
    api: ["planned"],
  },
  {
    title: "Territory intelligence",
    body: "Postcode segments → LGA/district zones for sort planning, coverage maps and delivery pricing.",
    api: ["planned"],
  },
  {
    title: "Match-rate dashboard",
    body: "Resolved vs pending vs failed over time, the \"failed deliveries avoided\" number for your ops review.",
    api: ["planned"],
  },
  {
    title: "SMS postcode verification",
    body: "Text an address, get the building postcode back. No app, no data connection, works on any phone. The capture flow with a reply-by-text path for customers who never open the link.",
    api: ["planned"],
  },
  {
    title: "Mobile SDKs",
    body: "React Native and Flutter clients for the resolve + capture pipeline.",
    api: ["planned"],
  },
];

function FeatureCard({ f, soon }: { f: Feature; soon?: boolean }) {
  return (
    <div className={`feature feat-card${soon ? " feat-soon" : ""}`}>
      <div className="feat-head">
        <h3>{f.title}</h3>
        <span className={`feat-badge ${soon ? "soon" : "live"}`}>
          {soon ? "coming soon" : "live"}
        </span>
      </div>
      <p>{f.body}</p>
      <div className="feat-foot">
        <span className="feat-apis">
          {f.api.map((a) => (
            <code key={a}>{a}</code>
          ))}
        </span>
        {f.tryHref && (
          <a className="feat-try" href={f.tryHref} target={f.tryHref.startsWith("http") ? "_blank" : undefined} rel="noreferrer">
            {f.tryLabel}
          </a>
        )}
      </div>
    </div>
  );
}

export default function FeaturesPage() {
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">Product</p>
        <h1 className="tool-title">
          Everything Adiresi does, <em>and what's next</em>.
        </h1>
        <p className="sub">
          Every feature below is live today. Click through and try it on real
          calls in the playground. Coming soon items are marked.
        </p>
      </section>

      <section className="features band band-dark">
        <h2 className="section-title">Live now</h2>
        <div className="features-grid">
          {LIVE.map((f) => (
            <FeatureCard key={f.title} f={f} />
          ))}
        </div>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Coming soon</h2>
        <div className="features-grid">
          {SOON.map((f) => (
            <FeatureCard key={f.title} f={f} soon />
          ))}
        </div>
      </section>

      <section className="features band band-dark">
        <h2 className="section-title">One key. No paperwork.</h2>
        <p className="sub" style={{ marginBottom: 32 }}>
          Everything a developer needs to work with Nigerian addresses lives
          behind one Adiresi key. Sign in with Google, copy your key, ship.
          No company registration, no KYB queue, no waiting for approval.
        </p>
        <div className="vs-table">
          <div className="vs-row vs-head">
            <span />
            <span>Going direct</span>
            <span className="vs-us">With Adiresi</span>
          </div>
          {[
            ["Get an API key", "KYB + company docs, days of review", "Google sign-in, key in a minute"],
            ["Building postcode lookup", "Paid-tier approval", "Included on every key"],
            ["Free-text address input", "Not offered", "Core of the API"],
            ["Address typeahead", "Postcode segments only", "Real address suggestions"],
            ["Drop-in widget", "Session-token + identity-gated", "One script tag"],
            ["Bulk cleanse + webhooks", "Not offered", "Built in"],
          ].map(([what, them, us]) => (
            <div className="vs-row" key={what}>
              <span>{what}</span>
              <span className="vs-them">{them}</span>
              <span className="vs-us">{us}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="seg-cta band band-dark">
        <div className="seg-cta-grid">
          <a className="seg-cta-card" href="/business">
            <h3>For businesses →</h3>
            <p>Logistics, health, fintech and field teams. The full address API.</p>
          </a>
          <a className="seg-cta-card" href="/commerce">
            <h3>For commerce →</h3>
            <p>Checkout capture, plugins and DM-selling flows.</p>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
