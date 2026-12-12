import { useState } from "react";
import { SiteFooter, SiteNav } from "./chrome";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";

interface ZipInfo {
  code: string;
  locality: string;
  lga: string;
  state: string;
  facility: string;
  towns: number;
  areas: string[];
  message: string | null;
}

export default function ZipPage() {
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [info, setInfo] = useState<ZipInfo | null>(null);
  const [miss, setMiss] = useState(false);

  async function lookup(e: React.FormEvent) {
    e.preventDefault();
    if (!/^\d{6}$/.test(code.trim())) return;
    setBusy(true);
    setInfo(null);
    setMiss(false);
    try {
      const r = await fetch(`${API_URL}/v1/legacy-zip/${code.trim()}`);
      if (r.ok) {
        setInfo(await r.json());
      } else {
        setMiss(true);
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">Old code → new code</p>
        <h1 className="tool-title">
          Have a 6-digit <em>zip code</em>? Here's what it was.
        </h1>
        <p className="sub">
          The old six-digit system coded a post office's delivery catchment.
          Hundreds of buildings shared one number. The new digital postcode
          identifies your exact building. Look yours up, then go get the code
          that actually points at your door.
        </p>

        <div className="tool-card">
          <form className="typeahead" onSubmit={lookup}>
            <input
              className="addr-input"
              value={code}
              maxLength={6}
              inputMode="numeric"
              placeholder="e.g. 100001"
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
            />
            <button className="btn-primary" disabled={busy || code.length !== 6}>
              {busy ? "Looking…" : "Look it up"}
            </button>
          </form>

          {info && (
            <div className="tool-result">
              <span className="status info">post-office catchment</span>
              <div className="tool-code">{info.code}</div>
              <p>
                <strong>{info.locality}</strong>, {info.lga} LGA, {info.state}.
                {info.towns > 1 && ` Covered ${info.towns} towns and villages.`}
              </p>
              {info.areas.length > 1 && (
                <p className="muted">Areas: {info.areas.join(", ")}</p>
              )}
              <p>{info.message}</p>
              <a
                className="btn-primary zip-cta"
                href={`/postcode?q=${encodeURIComponent(info.locality)}`}
              >
                Find my building's code in {info.locality} →
              </a>
            </div>
          )}

          {miss && (
            <div className="tool-result">
              <span className="status warn">not in our records</span>
              <p>
                That zip isn't in the old records we hold. No problem: the new
                postcode works without it. Search for your building directly.
              </p>
              <a className="btn-primary zip-cta" href="/postcode">
                Find my building's code →
              </a>
            </div>
          )}
        </div>

        <p className="tool-foot muted">
          Integrating? Old zips come back in the API too.{" "}
          <code>legacy_postcode</code> on every resolve, and cleanse flags rows
          where a typed zip contradicts the real location.
        </p>
      </section>

      <SiteFooter />
    </div>
  );
}
