import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";


interface Item {
  title: string;
  body: string;
}

interface Segment {
  kicker: string;
  title: React.ReactNode;
  sub: string;
  sectors?: string;
  img?: { src: string; alt: string };
  live: Item[];
  soon: Item[];
}

const SEGMENTS: Record<"business" | "commerce", Segment> = {
  business: {
    kicker: "For businesses",
    title: (
      <>
        Address infrastructure for <em>logistics, health, fintech and field teams</em>.
      </>
    ),
    sub: "One API for the whole lifecycle: describe, locate, confirm, code, and keep working where coverage hasn't reached yet. The same primitives that move parcels also route health workers, verify customers and point responders at the right building.",
    sectors: "Logistics · Health & emergency response · Banking & fintech · Insurance · Field operations · Agriculture & rural services",
    img: {
      src: "/images/dispatch-rider.jpg",
      alt: "A dispatch rider checking a delivery address on his phone at a Lagos gate",
    },
    live: [
      {
        title: "Resolve + suggest API",
        body: "Free-form text, Maps links, place IDs and pins → postcode + coordinates + confidence. Sandbox keys are free.",
      },
      {
        title: "Capture links + QR",
        body: "Customers not in your app? Send a pin-confirm link by SMS or QR. They confirm, you get the code.",
      },
      {
        title: "Signed webhooks",
        body: "resolution.completed and pending.resolved pushed to your endpoint with an HMAC signature.",
      },
      {
        title: "Pending-code tracking",
        body: "Buildings without a NIPOST code are re-polled automatically, so your records heal as coverage expands.",
      },
      {
        title: "Bulk cleanse",
        body: "Upload your address book as written → postcodes, coordinates and confidence back, JSON or CSV.",
      },
      {
        title: "Notify-when-coded",
        body: "POST /v1/watch: customers or field agents get notified by email or SMS if their building gets a code.",
      },
      {
        title: "Household & facility locating",
        body: "Health teams, responders and social programs resolve households by everyday description, confirm pins at the door, and track homes still waiting for codes.",
      },
    ],
    soon: [
      {
        title: "Match-rate dashboard",
        body: "Resolved/pending/failed over time, the \"deliveries saved\" number for ops reviews.",
      },
      {
        title: "Territory intelligence",
        body: "Postcode segments → LGA/district zones for sort planning and coverage maps.",
      },
      {
        title: "Driver capture app",
        body: "Agent workflow on top of capture: one driver, many sessions, collected-today history.",
      },
      {
        title: "Team + usage controls",
        body: "Multiple keys, roles, publishable vs secret keys, usage caps per environment.",
      },
    ],
  },
  commerce: {
    kicker: "For commerce",
    title: (
      <>
        Checkout address capture that <em>actually converts</em>.
      </>
    ),
    sub: "Customers describe their address in their own words: a street, a landmark, an estate name. They get the official building postcode back, which means fewer abandoned checkouts and fewer failed deliveries.",
    img: {
      src: "/images/resident-phone.jpg",
      alt: "A resident checking her address on her phone outside her Lagos home",
    },
    live: [
      {
        title: "Embeddable widget",
        body: "One script tag on any checkout: typeahead, pin confirm, official postcode. Works today, no plugin needed.",
      },
      {
        title: "Typeahead suggestions",
        body: "The type-ahead suggestions dropdown customers expect from modern checkout: street, landmark or landmark-plus-area.",
      },
      {
        title: "Pin-confirm fallback",
        body: "When text isn't enough, a 10-second map confirm settles it, or GPS if they're home.",
      },
      {
        title: "DM + phone-order capture",
        body: "Selling over WhatsApp or calls? Send a capture link and the customer pins their building themselves.",
      },
    ],
    soon: [
      {
        title: "WooCommerce plugin",
        body: "Install, paste a key, done. It replaces the address field on the standard checkout.",
      },
      {
        title: "Shopify app",
        body: "Checkout extension with the same typeahead + resolve flow.",
      },
      {
        title: "Bumpa / Paystack Storefronts",
        body: "Address capture inside the storefronts Nigerian sellers already run on.",
      },
      {
        title: "Pickup-point finder",
        body: "Offer the nearest collection station as a delivery option at checkout.",
      },
      {
        title: "Saved addresses",
        body: "Returning customers pick a previously-confirmed building with zero retyping.",
      },
    ],
  },
};

function ItemCard({ item, soon }: { item: Item; soon?: boolean }) {
  return (
    <div className={`feature feat-card${soon ? " feat-soon" : ""}`}>
      <div className="feat-head">
        <h3>{item.title}</h3>
        <span className={`feat-badge ${soon ? "soon" : "live"}`}>
          {soon ? "coming soon" : "live"}
        </span>
      </div>
      <p>{item.body}</p>
    </div>
  );
}

export default function SegmentPage({ kind }: { kind: "business" | "commerce" }) {
  const s = SEGMENTS[kind];
  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <div className={s.img ? "seg-hero" : undefined}>
          <div>
            <p className="eyebrow">{s.kicker}</p>
            <h1 className="tool-title">{s.title}</h1>
            <p className="sub">{s.sub}</p>
            {"sectors" in s && (
              <p className="seg-sectors muted">{s.sectors}</p>
            )}
          </div>
          {s.img && (
            <img className="seg-hero-img" src={s.img.src} alt={s.img.alt} />
          )}
        </div>
      </section>

      <section className="features band band-dark">
        <h2 className="section-title">Live now</h2>
        <div className="features-grid">
          {s.live.map((i) => (
            <ItemCard key={i.title} item={i} />
          ))}
        </div>
      </section>

      <section className="features band band-light">
        <h2 className="section-title">Coming soon</h2>
        <div className="features-grid">
          {s.soon.map((i) => (
            <ItemCard key={i.title} item={i} soon />
          ))}
        </div>
      </section>

      <section className="seg-cta band band-dark">
        <div className="seg-cta-grid">
          <a className="seg-cta-card" href={CONSOLE_URL} target="_blank" rel="noreferrer">
            <h3>Try it in the playground →</h3>
            <p>Every live feature above runs on the shared demo key.</p>
          </a>
          <a className="seg-cta-card" href="/features">
            <h3>Full feature list →</h3>
            <p>API surface, endpoints and try-it links in one place.</p>
          </a>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
