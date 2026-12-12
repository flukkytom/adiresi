import { SiteFooter, SiteNav } from "./chrome";

const TERMS: [string, string][] = [
  [
    "1. Agreement",
    "These terms govern your use of Adiresi: the website at adiresi.com.ng, the API, the developer dashboard, the embeddable widget, capture links, and related services (together, the \"Service\"), operated by the Adiresi team in Lagos, Nigeria. By creating an account, minting an API key, or calling the API, you accept these terms. If you use the Service on behalf of a company, you confirm you are authorised to bind that company, and \"you\" means that company.",
  ],
  [
    "2. The Service",
    "Adiresi provides address-resolution infrastructure for Nigeria: free-form address parsing, NIPOST building-postcode lookup, coordinates and confidence scores, typeahead suggestions, capture links and QR codes, pin confirmation, pending-code tracking, bulk cleansing, webhooks, and legacy postcode bridging. Public tools are rate-limited; authenticated access is governed by API keys tied to an organisation. Features marked beta or \"coming soon\" may change, ship late, or not ship at all. No section of this document promises them.",
  ],
  [
    "3. Accounts and API keys",
    "You sign in with Google; we receive your name and email to create your account and organisation. Each organisation may hold a limited number of live keys (currently three). Keys are secrets: keep them server-side where possible, rotate them if exposed, and never embed production keys in public client code you don't control. You are responsible for all activity under your keys. We may revoke keys that are compromised, abused, or used in breach of these terms.",
  ],
  [
    "4. Acceptable use",
    "You must hold lawful rights to the addresses and data you submit, and use the Service in compliance with applicable law, including Nigeria's data protection law and the terms of upstream providers. You must not: probe, scrape, or bulk-extract the postcode dataset to build a competing database; circumvent quotas or authentication; submit data designed to deceive; resell raw access to the Service or upstream data without a written agreement; or use the Service to spam, harass, or surveil individuals. We may suspend access for violations, with notice where practical.",
  ],
  [
    "5. Quotas and fair use",
    "Keys carry rate limits and daily quotas shown in your dashboard. Quotas exist to protect upstream credit pools and keep the Service fast for everyone. If you need more, contact us and we'll find the right tier. Sustained volume materially above your tier, or traffic patterns that degrade the Service, may be throttled or suspended.",
  ],
  [
    "6. Upstream data and attribution",
    "Postcodes and geographic data originate from the official NIPOST digital postcode system and are served through their gateway; place search and geocoding are provided by Google Maps Platform. By using the Service you also accept the applicable upstream terms, including Google's requirement that its data is used live only and not cached into your own database. We do not warrant the completeness, accuracy, or continued availability of upstream data. Where a building has no assigned code, we return a pending status. We will not invent an answer.",
  ],
  [
    "7. Capture links, SMS and consent",
    "Capture links, QR codes and SMS delivery let you collect addresses from end users. When you send a capture link or request an SMS to a phone number, you represent that you have that person's consent and a lawful basis to contact them, and you are responsible for the content and timing of what they receive. Do not use capture to collect data beyond what you need, or to message people who have not agreed to hear from you.",
  ],
  [
    "8. Webhooks",
    "We deliver events to endpoints you register, signed so you can verify them. You are responsible for securing your endpoints, honouring retries, and responding within a reasonable time. Endpoints that consistently fail may be paused.",
  ],
  [
    "9. Intellectual property",
    "We own the Service: the parsing layer, matching logic, widget, dashboard, and site content. NIPOST owns its postcode data; Google owns its platform data. You own the data you submit. Integrating the Service grants you a limited, revocable, non-exclusive right to call our APIs under these terms. Nothing more transfers to you, and nothing you submit transfers to us beyond what's needed to operate the Service.",
  ],
  [
    "10. Availability",
    "We run the Service with care, but we offer no SLA on free tiers. Scheduled maintenance, upstream outages, and events outside our control may interrupt availability. Where a feature matters to your production systems, design for graceful fallback. A resolve miss should never block your checkout.",
  ],
  [
    "11. Disclaimers and liability",
    "The Service is provided \"as is\" and \"as available\" to the maximum extent the law permits. We disclaim implied warranties of merchantability, fitness for a purpose, and non-infringement. We are not liable for indirect, incidental, or consequential losses, including lost revenue, missed deliveries, or decisions made on a wrong or pending resolution. Our aggregate liability is limited to the amounts you paid us in the three months preceding the claim; on free tiers, that amount is zero.",
  ],
  [
    "12. Termination",
    "You may stop using the Service and delete your keys at any time. We may suspend or terminate access for breach, abuse, or legal requirement. Sections that should survive termination, such as liability, IP, upstream terms and data-handling obligations, do.",
  ],
  [
    "13. Changes to these terms",
    "We may update these terms as the Service evolves. Material changes will be signposted on the site or by email where we hold yours. Continuing to use the Service after an update constitutes acceptance.",
  ],
  [
    "14. Governing law",
    "These terms are governed by the laws of the Federal Republic of Nigeria. Disputes are subject to the courts of Lagos State, unless a written agreement between us says otherwise.",
  ],
];

const PRIVACY: [string, string][] = [
  [
    "1. Scope",
    "This policy explains what Adiresi collects when you use the site, the API, the dashboard, the widget, or a capture link, and what we do with it. It applies to visitors, account holders, developers integrating the API, and end users whose addresses are captured through our tools.",
  ],
  [
    "2. What we collect",
    "Account data: your Google profile name and email when you sign in, plus the organisation and API keys you create. Submissions: free-text address descriptions, coordinates you pin or confirm, and places you search. Capture data: phone numbers you or your users provide for code delivery, and GPS coordinates shared through capture links, always with explicit action by the person holding the device. Contact data: emails and company details left through our forms. Technical data: API key used, endpoint, timestamp, and response status for every request; IP addresses appear transiently in infrastructure logs.",
  ],
  [
    "3. What we deliberately don't collect",
    "We do not store personal names against postcodes. We do not retain Google Maps response payloads. We keep only the resolved coordinate and the resulting code. We do not run advertising trackers, we do not sell personal data to anyone, and we do not build advertising profiles of the people whose addresses flow through the system.",
  ],
  [
    "4. How we use it",
    "To resolve addresses and return codes; to deliver results by SMS, link, or webhook; to notify watchers when a pending building receives a code; to meter usage and enforce quotas; to detect abuse; and to improve matching accuracy, which includes retaining resolution outcomes (the description, the point, the code) as training signal for the parser. Early-access and notify-list emails are used to contact you about the product and nothing else.",
  ],
  [
    "5. Legal bases",
    "Under the Nigeria Data Protection Act 2023 (and the NDPR it builds on) we process personal data on the basis of: performance of a contract (resolving what you asked us to resolve), legitimate interest (securing, metering, and improving the Service), and consent (capture flows, notify lists). Where we rely on consent you may withdraw it at any time.",
  ],
  [
    "6. Processors and sharing",
    "Requests are processed by upstream providers acting on our behalf: the NIPOST postcode gateway, Google Maps Platform, our SMS delivery provider, and our cloud host (AWS, af-south-1). Each processes only what the request requires, under their own terms. We do not share your submissions with other customers, and we do not sell data. We may disclose data where the law compels us.",
  ],
  [
    "7. Retention",
    "Resolution records (submitted text, resolved point, returned code) are retained to improve the Service and power features like pending-code tracking. Usage events are retained for billing and analytics and aggregated over time. Contact submissions are kept until you ask us to remove them. You may request deletion of personal data tied to you at any point.",
  ],
  [
    "8. Your rights",
    "You may request access to, correction of, export of, or deletion of your personal data; object to processing; or withdraw consent by emailing support@adiresi.com.ng. We will act on verifiable requests within a reasonable period. You may also lodge a complaint with the Nigeria Data Protection Commission.",
  ],
  [
    "9. Security",
    "API keys are stored hashed, so we cannot show you a key twice. Sessions are opaque, revocable tokens. Traffic is TLS-only in production. Credentials and upstream secrets live in AWS Secrets Manager. No system is perfectly secure; if we become aware of a breach affecting your data we will tell you promptly.",
  ],
  [
    "10. Cookies and storage",
    "The dashboard keeps a session token in localStorage; that's how you stay signed in. Marketing pages currently set no tracking cookies. If we introduce analytics or consent-required cookies, we will ask first and update this policy.",
  ],
  [
    "11. Children",
    "The Service is infrastructure for businesses and developers and is not directed at children. If you believe a child's data has reached us through a capture flow, contact us and we will remove it.",
  ],
  [
    "12. Changes and contact",
    "We may update this policy as the Service evolves; material changes will be signposted on the site. Data-protection questions, requests, and complaints go to support@adiresi.com.ng.",
  ],
];

export default function LegalPage({ kind }: { kind: "terms" | "privacy" }) {
  const title = kind === "terms" ? "Terms of service" : "Privacy policy";
  const sections = kind === "terms" ? TERMS : PRIVACY;
  return (
    <div className="page">
      <SiteNav />
      <section className="tool band band-light legal">
        <p className="eyebrow">Legal</p>
        <h1 className="tool-title">{title}</h1>
        <p className="muted">Last updated October 2026 · Adiresi · Lagos, Nigeria</p>
        {sections.map(([h, body]) => (
          <div className="legal-sec" key={h}>
            <h3>{h}</h3>
            <p>{body}</p>
          </div>
        ))}
        <p className="legal-sec">
          Questions?{" "}
          <a href="mailto:support@adiresi.com.ng?subject=Adiresi legal">
            support@adiresi.com.ng
          </a>
        </p>
      </section>
      <SiteFooter />
    </div>
  );
}
