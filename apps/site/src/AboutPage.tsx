import { CONSOLE_URL, SiteFooter, SiteNav } from "./chrome";

const CONTACT = "mailto:support@adiresi.com.ng?subject=Adiresi collaboration";

const NIPOST_FACTS = [
  {
    title: "A national geospatial dataset",
    body: "Every addressable building in Nigeria gets an 11-character code that nests from state → LGA → district → area → building. Not a number for a street, a code for a door.",
  },
  {
    title: "Built on real fieldwork",
    body: "Satellite imagery, GIS processing and a door-to-door mapping campaign across 36 states and the FCT. The dataset is one of the most ambitious public data projects Nigeria has shipped.",
  },
  {
    title: "Open by design",
    body: "A public finder, mobile apps, an API, SDKs and bulk datasets, free for individuals to find, save and share. NIPOST built the rails; the ecosystem builds on them.",
  },
];

const GAP_POINTS = [
  {
    title: "People don't know their code, or that it exists",
    body: "Most people have never seen their building's code. Tell us where you live the way you'd actually say it, \"opposite Mobil, after the second gate\", and we give you the code.",
  },
  {
    title: "Coverage is still filling in",
    body: "The newest streets and fastest-growing estates are often the last to be coded. Tell us where yours is, and you'll be the first to know when it has a code.",
  },
  {
    title: "Businesses need it inside their software",
    body: "Checkouts, onboarding flows, dispatch systems. They need the code where their customers already are, so we built an API, a widget and webhooks.",
  },
];

const AUDIENCES = [
  {
    who: "Residents",
    what: "Find your building's official postcode by describing it the way you'd describe it to a driver. If it isn't coded yet, leave an email and we'll let you know if it gets one.",
  },
  {
    who: "Delivery & logistics",
    what: "Resolve free-form addresses into a code + coordinates before dispatch. Fewer phone calls to customers, fewer failed drops, a clean record for every address.",
  },
  {
    who: "Commerce",
    what: "A typeahead + pin-confirm widget on checkout, or capture links sent over WhatsApp and SMS for DM orders. The address arrives already coded.",
  },
  {
    who: "Banks & fintech",
    what: "Onboarding and KYC need verifiable addresses. A NIPOST building code is stronger address evidence than a scanned utility bill.",
  },
  {
    who: "Insurance",
    what: "A stable building reference for insured assets and business premises, feeding inspection planning and geographic risk analysis.",
  },
  {
    who: "Health & emergency services",
    what: "Every use case starts with knowing where people are. Emergency dispatch, health-worker routing, medicine delivery and outreach planning all work better on a coded building.",
  },
  {
    who: "Field teams",
    what: "Agents confirm pins at the door with GPS, and every confirmed pin makes the next search more accurate.",
  },
  {
    who: "Government & planners",
    what: "Nested codes roll up to area, district and LGA, a shared geography for service mapping, emergency response and investment planning.",
  },
  {
    who: "Rural communities & agriculture",
    what: "Addressing should not stop at the big cities. Farms, agri-businesses and community facilities get the same building-level reference, so suppliers, buyers and support services can reach them.",
  },
];

const DEV_POINTS = [
  {
    title: "One POST, or one script tag",
    body: "POST /v1/resolve turns any input, whether text, a landmark, a Maps link or a pin, into a postcode, coordinates and a confidence score. Or drop the widget in and ship today.",
  },
  {
    title: "Everything an integration needs",
    body: "Signed webhooks, bulk cleanse, automatic re-checks for uncoded buildings, sandbox keys, rate limiting and a public playground where every feature runs on a shared demo key.",
  },
  {
    title: "Docs that teach the API",
    body: "Every request in the playground shows its curl and response. Learn by doing, then paste it into your stack.",
  },
];

const CONTRIBUTE = [
  "Address-data contributors to verify legacy zips, locality keywords, landmark aliases for your area.",
  "Integration builders to make checkout plugins, CRM connectors, field-agent tools on top of the API.",
  "Language work on Pidgin, abbreviations, \"behind the big church\" phrasing for the parser.",
  "Distribution partners: merchants, delivery platforms and agencies who need this in their stack.",
];

export default function AboutPage() {
  return (
    <div className="page">
      <SiteNav />

      {/* 1 — the mission */}
      <section className="tool band band-light">
        <p className="eyebrow">About Adiresi</p>
        <h1 className="tool-title">
          The human layer of <em>Nigeria's address system</em>.
        </h1>
        <p className="sub">
          Nigeria now has an official digital postcode for every building in the
          country. Adiresi is the layer that makes it usable, turning how
          people actually describe places into the codes the system understands,
          and putting those codes inside the software businesses already run.
        </p>
        <p className="about-name">
          <em>àdírẹ́sì</em> means "address" in Yoruba. Nigerians finding their way&nbsp;💚🇳🇬
        </p>
      </section>

      {/* 2 — what NIPOST built */}
      <section className="features band band-dark">
        <h2 className="section-title">What NIPOST built</h2>
        <p className="sub" style={{ marginBottom: 32 }}>
          In October 2026 the Nigerian Postal Service switched on the National
          Digital Alphanumeric Postcode, and quietly released one of the most
          important public datasets in the country's history.
        </p>
        <div className="features-grid">
          {NIPOST_FACTS.map((f) => (
            <div className="feature" key={f.title}>
              <h3>{f.title}</h3>
              <p>{f.body}</p>
            </div>
          ))}
        </div>
        <p className="sub" style={{ marginTop: 28 }}>
          The dataset is a public NIPOST asset. We build the layer that makes
          it usable.{" "}
          <a href="https://postcode.gov.ng" target="_blank" rel="noreferrer">
            postcode.gov.ng →
          </a>
        </p>
      </section>

      {/* 3 — the missing human layer */}
      <section className="features band band-light">
        <h2 className="section-title">The problem we understand</h2>
        <p className="sub" style={{ marginBottom: 32 }}>
          Postcodes only matter when people can find and use theirs. The
          Federal Government estimates ₦50–80 billion is lost every year to
          missed and failed deliveries caused by poor addressing. Adiresi
          exists to close the gap between the codes and the people who need
          them.
        </p>
        <div className="features-grid">
          {GAP_POINTS.map((f) => (
            <div className="feature" key={f.title}>
              <h3>{f.title}</h3>
              <p>{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 4 — who it helps */}
      <section className="features band band-dark">
        <h2 className="section-title">Who it helps</h2>
        <div className="features-grid">
          {AUDIENCES.map((a) => (
            <div className="feature" key={a.who}>
              <h3>{a.who}</h3>
              <p>{a.what}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 5 — the developer layer */}
      <section className="features band band-light">
        <h2 className="section-title">The developer layer</h2>
        <p className="sub" style={{ marginBottom: 32 }}>
          We build for the people who build for Nigerians. If you're shipping
          checkout, onboarding, dispatch or field software, Adiresi is the
          address layer underneath it.
        </p>
        <div className="features-grid">
          {DEV_POINTS.map((f) => (
            <div className="feature" key={f.title}>
              <h3>{f.title}</h3>
              <p>{f.body}</p>
            </div>
          ))}
        </div>
      </section>

      {/* 7 — collaborate */}
      <section className="features band band-light">
        <h2 className="section-title">Work with us</h2>
        <div className="about-open">
          <div className="about-open-copy">
            <p>
              If you want to work on Nigeria's address problem, reach out.
              We bring people in under a team agreement.
            </p>
            <div className="hero-ctas" style={{ marginTop: 24 }}>
              <a className="btn-primary" href={CONTACT}>
                Collaborate with us
              </a>
              <a className="btn-ghost" href={CONSOLE_URL} target="_blank" rel="noreferrer">
                Try the dashboard
              </a>
            </div>
          </div>
          <div className="about-contrib">
            <h3>Where we're looking</h3>
            <ul>
              {CONTRIBUTE.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </div>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
