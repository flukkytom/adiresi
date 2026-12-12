import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const EVERYONE = [
  {
    q: "Is Adiresi the postcode itself?",
    a: "No. NIPOST assigns the official digital postcode to each building. Adiresi is the layer that finds your code and carries it to whoever needs it. The code you get here is the official one.",
  },
  {
    q: "How do I find my postcode?",
    a: "Go to Find my postcode and describe where you live the way you'd actually say it: street, landmark, estate name. You get the building's official postcode back, plus a card you can keep.",
    link: { href: "/postcode", label: "Find my postcode" },
  },
  {
    q: "What if my building has no code yet?",
    a: "Tell us once and we watch it. If a postcode is assigned to that building, we email you. You don't have to keep checking.",
  },
  {
    q: "What's the difference between the old 6-digit zip and the new code?",
    a: "The old zip identified a post office's delivery catchment, so hundreds of buildings shared one number. The new postcode identifies your exact building. If you have an old zip, look it up to see what it covered.",
    link: { href: "/zip", label: "Check an old zip" },
  },
  {
    q: "What do the parts of the postcode mean?",
    a: "Five segments: state, LGA, district, cluster, then the building unit. There's a full breakdown on the postcode page.",
    link: { href: "/postcode", label: "How to read your postcode" },
  },
  {
    q: "Does the postcode belong to me or the building?",
    a: "The building. If you move, you use the postcode of your new building. Everyone in the same building shares its code.",
  },
  {
    q: "Can I share my postcode?",
    a: "Yes, that's the point. Every lookup comes with a card you can save, send on WhatsApp or print, with a QR that anyone can scan to verify it.",
  },
  {
    q: "Is it free?",
    a: "Finding your postcode, checking a code, exploring the map and downloading your card are all free. No account needed.",
  },
];

const BUILDERS = [
  {
    q: "How is Adiresi different from postcode.gov.ng?",
    a: "NIPOST runs the official registry and API, and integrating it directly requires organisation verification (KYB). Adiresi sits on top: natural-language resolution over landmarks and estates, pin confirmation, verified address records, SDKs, an MCP server and webhooks, all on one key with no KYB.",
  },
  {
    q: "Do I need a NIPOST developer account to use the API?",
    a: "No. We hold the NIPOST integration. Sign in to the dashboard and mint an adr_ key in a minute.",
    link: { href: CONSOLE_URL, label: "Get a key", external: true },
  },
  {
    q: "How do customers share an address they can't type?",
    a: "Send them a capture link by SMS or chat. They drop a pin on their doorstep, you get a verified address record with postcode and coordinates. Repeat customers skip the whole thing: the vault remembers them.",
  },
  {
    q: "What about customers on feature phones?",
    a: "SMS postcode lookup is on the roadmap: text a description, get the code back, no data connection needed. The capture flow already works over SMS for the link itself.",
  },
  {
    q: "Can AI agents use Adiresi?",
    a: "Yes. The MCP server exposes nineteen tools, resolve, suggest, capture, distance, geofences, validation, on one streamable-HTTP endpoint. Works with Claude, Cursor, OpenAI and any MCP client.",
    link: { href: "/mcp", label: "Connect an agent" },
  },
  {
    q: "What does the API cost?",
    a: "Every key gets 100 free calls a day, enough to build and test the whole flow. Higher quotas and volume pricing come with a conversation while we finalise plans.",
  },
  {
    q: "My customer typed an old 6-digit zip. Now what?",
    a: "Resolve returns it as legacy_postcode with its real catchment, and cleanse flags rows where a typed zip contradicts the actual location.",
  },
];

function FaqItem({ q, a, link }: { q: string; a: string; link?: { href: string; label: string; external?: boolean } }) {
  return (
    <details className="faq-item">
      <summary>{q}</summary>
      <div className="faq-body">
        <p>{a}</p>
        {link && (
          <a
            className="faq-link"
            href={link.href}
            {...(link.external ? { target: "_blank", rel: "noreferrer" } : {})}
          >
            {link.label} →
          </a>
        )}
      </div>
    </details>
  );
}

export default function FaqPage() {
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">Questions</p>
        <h1 className="tool-title">
          Frequently asked <em>questions</em>.
        </h1>
        <p className="sub">
          What the postcode is, how to get yours, and how the platform fits
          around the official NIPOST system.
        </p>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">For everyone</h2>
        <div className="faq-list">
          {EVERYONE.map((f) => (
            <FaqItem key={f.q} {...f} />
          ))}
        </div>
      </section>

      <section className="features band band-dark">
        <h2 className="section-title">For businesses and developers</h2>
        <div className="faq-list">
          {BUILDERS.map((f) => (
            <FaqItem key={f.q} {...f} />
          ))}
        </div>
      </section>

      <section className="seg-cta band band-light">
        <div className="seg-cta-grid">
          <a className="seg-cta-card" href="/postcode">
            <h3>Find your postcode →</h3>
            <p>Describe where you live, get the code.</p>
          </a>
          <a
            className="seg-cta-card"
            href={CONSOLE_URL}
            target="_blank"
            rel="noreferrer"
          >
            <h3>Get an API key →</h3>
            <p>100 free calls a day on every key.</p>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
