import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

interface UseCase {
  job: string;
  call: string;
  note: string;
}

const GROUPS: { title: string; items: UseCase[] }[] = [
  {
    title: "Collect an address",
    items: [
      {
        job: "Turn a typed address into a postcode",
        call: "POST /v1/resolve",
        note: "Free text, a Maps link, a place ID or a pin. Returns the code, coordinates and a confidence score.",
      },
      {
        job: "Suggestions while the user types",
        call: "GET /v1/suggest",
        note: "Debounce about 300ms, minimum three characters. This is what the widget dropdown calls.",
      },
      {
        job: "Skip building the form at all",
        call: "/v1/widget.js",
        note: "One script tag gives checkout a real address field: typeahead, pin confirm, the lot.",
      },
      {
        job: "Get a customer to confirm their exact door",
        call: "POST /v1/capture",
        note: "Creates a pin-confirm link. Deliver it by SMS, share the URL, or print the QR.",
      },
    ],
  },
  {
    title: "Reuse and operate",
    items: [
      {
        job: "Reuse a returning customer's address",
        call: "GET /v1/vault/lookup",
        note: "Look up by phone or your customer ref. On a hit you skip the capture flow entirely.",
      },
      {
        job: "Distance and ETA between two points",
        call: "GET /v1/geo/distance",
        note: "Driving, okada, walking or transit. Traffic-aware for driving. Falls back to straight-line distance.",
      },
      {
        job: "Confirm a rider actually arrived",
        call: "POST /v1/geofences + /ping",
        note: "Register a fence around the confirmed pin, ping the device's position, get geofence.enter and geofence.exit webhooks.",
      },
      {
        job: "Get told when a building gets coded",
        call: "POST /v1/watch",
        note: "For a point with no code yet. The contact gets notified by email or SMS if one is assigned.",
      },
    ],
  },
  {
    title: "Check and clean",
    items: [
      {
        job: "Clean a spreadsheet of addresses",
        call: "POST /v1/cleanse",
        note: "Bulk-resolve a list, poll the job, download results as JSON or CSV.",
      },
      {
        job: "Check a phone number at signup",
        call: "GET /v1/validate/phone",
        note: "Normalises to +234 and detects the carrier: mtn, airtel, glo, 9mobile, ntel.",
      },
      {
        job: "Check an email address",
        call: "GET /v1/validate/email",
        note: "Syntax check plus an MX lookup on the domain.",
      },
      {
        job: "Check or decode a code",
        call: "GET /v1/geo/lookup/{code}",
        note: "Validates a digital postcode. Old six-digit zips get recognised and explained too.",
      },
    ],
  },
  {
    title: "Explore and integrate",
    items: [
      {
        job: "See what's coded around a point",
        call: "GET /v1/geo/nearby",
        note: "Every NIPOST-coded building within a radius. The Explorer page is this call on a map.",
      },
      {
        job: "Push events into your stack",
        call: "POST /v1/webhooks",
        note: "resolution.completed, pending.resolved, capture.confirmed, geofence.enter, geofence.exit. Signed deliveries.",
      },
      {
        job: "Translate an old zip",
        call: "GET /v1/legacy-zip/{code}",
        note: "What a six-digit code covered: locality, LGA, state, facility.",
      },
      {
        job: "Let an AI agent do all of it",
        call: "POST /mcp",
        note: "The same tools over Model Context Protocol, inside Claude, Cursor or Windsurf.",
      },
    ],
  },
];

export default function UseCasesPage() {
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">Use cases</p>
        <h1 className="tool-title">
          What are you <em>trying to build</em>?
        </h1>
        <p className="sub">
          Most builds only need two or three calls. Find your situation below,
          then the <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer">API
          docs</a> for the parameters.
        </p>
      </section>

      {GROUPS.map((g, i) => (
        <section
          className={`features band ${i % 2 === 0 ? "band-dark" : "band-light"}`}
          key={g.title}
        >
          <h2 className="section-title">{g.title}</h2>
          <ul className="usecase-list">
            {g.items.map((u) => (
              <li className="usecase" key={u.call}>
                <h3>{u.job}</h3>
                <code className="usecase-call">{u.call}</code>
                <p>{u.note}</p>
              </li>
            ))}
          </ul>
        </section>
      ))}

      <section className="tool band band-light">
        <p className="sub">
          Mint a key in the <a href={CONSOLE_URL} target="_blank" rel="noreferrer">dashboard</a>,
          try each call in the playground, then paste the curl it shows you into
          your stack.
        </p>
      </section>

      <SiteFooter />
    </div>
  );
}
