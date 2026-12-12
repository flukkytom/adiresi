import { useCallback, useEffect, useRef, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const SITE_URL = import.meta.env.VITE_SITE_URL ?? "http://localhost:5181";
// Your API key powers the playground — paste it once, it stays in localStorage.

const SESSION_KEY = "adr_session";

// Marker cookie on the parent domain so the marketing site can swap its
// "Get started" CTA for "Dashboard". Holds no credential, just a flag.
function setSignedInFlag(on: boolean) {
  if (!window.location.hostname.endsWith("adiresi.com.ng")) return;
  document.cookie = on
    ? "adr_in=1; Domain=.adiresi.com.ng; Path=/; Max-Age=2592000; SameSite=Lax; Secure"
    : "adr_in=; Domain=.adiresi.com.ng; Path=/; Max-Age=0; SameSite=Lax; Secure";
}

interface Suggestion {
  id: string;
  label: string;
  secondary: string;
  source: string;
}

interface ResolveResult {
  resolution_id: string;
  status: string;
  postcode: string | null;
  postcode_display: string | null;
  coordinates: { lat: number; lng: number } | null;
  confidence: number | null;
  match_method: string;
  message: string | null;
}

interface CaptureResult {
  token: string;
  url: string;
  qr_url: string;
  delivery: string;
  expires_at: string;
}

interface Webhook {
  id: string;
  url: string;
  events: string[];
  secret: string | null; // only populated on the POST response
  active: boolean;
}

interface Exchange {
  curl: string;
  status: number;
  body: string;
}

const TABS = [
  "Overview",
  "API keys",
  "Resolve",
  "Capture link",
  "Tools",
  "Geofences",
  "Cleanse",
  "Webhooks",
  "Leads",
] as const;
type Tab = (typeof TABS)[number];

const LOGO = (
  <svg className="logo-mark" viewBox="0 0 32 32" aria-hidden="true">
    <circle cx="16" cy="16" r="15.5" fill="#00c46a" />
    <path
      d="M16 8.5 9.5 23.5M16 8.5l6.5 15M12.3 18.7h7.4"
      stroke="#04110a"
      strokeWidth="2.8"
      strokeLinecap="round"
      fill="none"
    />
  </svg>
);

interface SessionUser {
  email: string;
  name: string | null;
  avatar_url: string | null;
  org_id: string;
  is_admin?: boolean;
}

interface KeyRow {
  id: string;
  label: string;
  prefix: string;
  live: boolean;
  daily_limit: number;
  created_at: string | null;
  revoked: boolean;
}

interface UsageData {
  days: number;
  total_calls: number;
  by_endpoint: { endpoint: string; count: number }[];
  by_day: { day: string; count: number }[];
}

/* ------------------------------------------------------------------ */
/*  Sign-in                                                            */
/* ------------------------------------------------------------------ */

function LoginScreen() {
  return (
    <div className="login">
      <div className="login-card">
        {LOGO}
        <h1>Àdírẹ́sì Dashboard</h1>
        <p>
          Sign in to mint API keys, watch your usage, and run the playground
          against your own calls.
        </p>
        <a className="btn-primary google-btn" href={`${API_URL}/v1/auth/google`}>
          <svg viewBox="0 0 18 18" width="16" height="16" aria-hidden="true">
            <path
              fill="#fff"
              d="M17.64 9.2c0-.63-.06-1.25-.16-1.84H9v3.48h4.84a4.14 4.14 0 0 1-1.8 2.72v2.26h2.92c1.71-1.57 2.68-3.89 2.68-6.62Z"
            />
            <path
              fill="#fff"
              d="M9 18c2.43 0 4.47-.8 5.96-2.18l-2.92-2.26c-.8.54-1.84.86-3.04.86-2.34 0-4.32-1.58-5.03-3.7H.96v2.33A9 9 0 0 0 9 18Z"
              opacity=".7"
            />
            <path
              fill="#fff"
              d="M3.97 10.72A5.41 5.41 0 0 1 3.68 9c0-.6.1-1.18.28-1.72V4.95H.96A9 9 0 0 0 0 9c0 1.45.35 2.82.96 4.05l3.01-2.33Z"
              opacity=".5"
            />
            <path
              fill="#fff"
              d="M9 3.58c1.32 0 2.5.45 3.44 1.35l2.58-2.58C13.47.9 11.43 0 9 0A9 9 0 0 0 .96 4.95l3.01 2.33C4.68 5.16 6.66 3.58 9 3.58Z"
              opacity=".9"
            />
          </svg>
          Continue with Google
        </a>
        <p className="muted sm">
          Just exploring? <a href={SITE_URL}>Back to the site</a>
        </p>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Overview — usage analytics                                         */
/* ------------------------------------------------------------------ */

function OverviewPanel({
  token,
  onGoKeys,
}: {
  token: string;
  onGoKeys: () => void;
}) {
  const [data, setData] = useState<UsageData | null>(null);
  const [activeKeys, setActiveKeys] = useState<number | null>(null);

  useEffect(() => {
    fetch(`${API_URL}/v1/usage`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : null))
      .then(setData)
      .catch(() => {});
    fetch(`${API_URL}/v1/keys`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : []))
      .then((keys: KeyRow[]) =>
        setActiveKeys(keys.filter((k) => !k.revoked).length),
      )
      .catch(() => setActiveKeys(0));
  }, [token]);

  if (!data || activeKeys === null)
    return <p className="muted">Loading usage…</p>;

  if (activeKeys === 0) {
    return (
      <section className="panel">
        <div className="onboard">
          <h3>Welcome — let's make your first call</h3>
          <p className="muted">
            Everything in Àdírẹ́sì starts with an API key. Mint one, then try
            Resolve right here in the console before wiring it into your app.
          </p>
          <div className="form-row">
            <button className="btn-primary" onClick={onGoKeys}>
              Create your first key
            </button>
            <a
              className="btn-ghost-sm"
              href={`${API_URL}/docs`}
              target="_blank"
              rel="noreferrer"
            >
              API docs
            </a>
          </div>
          <ol className="onboard-steps">
            <li>Mint a key — it takes one click</li>
            <li>Paste it into the Resolve tab to try a live lookup</li>
            <li>Call it from your app with the <code>X-API-Key</code> header</li>
          </ol>
        </div>
      </section>
    );
  }

  const maxDay = Math.max(1, ...data.by_day.map((d) => d.count));

  return (
    <section className="panel">
      <div className="stat-row">
        <div className="stat-card">
          <span className="stat-num">{data.total_calls.toLocaleString()}</span>
          <span className="stat-label">API calls · last {data.days} days</span>
        </div>
        <div className="stat-card">
          <span className="stat-num">{data.by_endpoint.length}</span>
          <span className="stat-label">endpoints used</span>
        </div>
      </div>

      <h4 className="panel-h">Calls by endpoint</h4>
      {data.by_endpoint.length === 0 ? (
        <p className="muted">
          No calls yet — create a key on the API keys tab and make your first
          resolve.
        </p>
      ) : (
        <table className="cleanse-table">
          <thead>
            <tr>
              <th>Endpoint</th>
              <th>Calls</th>
            </tr>
          </thead>
          <tbody>
            {data.by_endpoint.map((e) => (
              <tr key={e.endpoint}>
                <td>
                  <code>{e.endpoint}</code>
                </td>
                <td>{e.count.toLocaleString()}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <h4 className="panel-h">Calls by day</h4>
      {data.by_day.length === 0 ? (
        <p className="muted">Nothing recorded in this window.</p>
      ) : (
        <div className="daybars">
          {data.by_day.map((d) => (
            <div className="daybar" key={d.day} title={`${d.day}: ${d.count}`}>
              <div
                className="bar"
                style={{ height: `${Math.max((d.count / maxDay) * 100, 4)}%` }}
              />
              <span>{d.day.slice(5)}</span>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

/* ------------------------------------------------------------------ */
/*  API keys — self-serve mint / revoke                                */
/* ------------------------------------------------------------------ */

function KeysPanel({
  token,
  onUseKey,
}: {
  token: string;
  onUseKey: (k: string) => void;
}) {
  const [keys, setKeys] = useState<KeyRow[] | null>(null);
  const [label, setLabel] = useState("");
  const [fresh, setFresh] = useState<KeyRow & { key: string } | null>(null);
  const [err, setErr] = useState("");

  const load = useCallback(() => {
    fetch(`${API_URL}/v1/keys`, { headers: { Authorization: `Bearer ${token}` } })
      .then((r) => (r.ok ? r.json() : []))
      .then(setKeys)
      .catch(() => {});
  }, [token]);
  useEffect(load, [load]);

  async function create() {
    setErr("");
    const r = await fetch(`${API_URL}/v1/keys`, {
      method: "POST",
      headers: {
        Authorization: `Bearer ${token}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ label: label || "default" }),
    });
    const d = await r.json();
    if (r.ok) {
      setFresh(d);
      setLabel("");
      load();
    } else {
      setErr(d.detail ?? "Couldn't create that key");
    }
  }

  async function revoke(id: string) {
    await fetch(`${API_URL}/v1/keys/${id}`, {
      method: "DELETE",
      headers: { Authorization: `Bearer ${token}` },
    });
    load();
  }

  return (
    <section className="panel">
      <p className="muted">
        Keys authenticate <code>X-API-Key</code> calls. Up to three active at a
        time — revoke one to mint another.
      </p>

      <div className="form-row">
        <input
          className="key-input"
          value={label}
          placeholder="Label — e.g. checkout, staging"
          onChange={(e) => setLabel(e.target.value)}
        />
        <button className="btn-primary" onClick={create}>
          Create key
        </button>
      </div>
      {err && <p className="gs-err">{err}</p>}

      {fresh && (
        <div className="fresh-key">
          <p>
            <strong>This is the only time you'll see this key — save it now.</strong>
          </p>
          <code>{fresh.key}</code>
          <div className="form-row">
            <button
              className="btn-ghost-sm"
              onClick={() => navigator.clipboard.writeText(fresh.key)}
            >
              Copy
            </button>
            <button
              className="btn-ghost-sm"
              onClick={() => {
                onUseKey(fresh.key);
                setFresh(null);
              }}
            >
              Use in playground
            </button>
            <button className="btn-ghost-sm" onClick={() => setFresh(null)}>
              Done
            </button>
          </div>
        </div>
      )}

      <table className="cleanse-table">
        <thead>
          <tr>
            <th>Label</th>
            <th>Prefix</th>
            <th>Daily limit</th>
            <th>Created</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {(keys ?? []).map((k) => (
            <tr key={k.id}>
              <td>{k.label}</td>
              <td>
                <code>{k.prefix}…</code>
              </td>
              <td>{k.daily_limit.toLocaleString()}</td>
              <td>{k.created_at?.slice(0, 10) ?? "—"}</td>
              <td>
                {k.revoked ? (
                  <span className="badge">revoked</span>
                ) : (
                  <button className="btn-ghost-sm" onClick={() => revoke(k.id)}>
                    Revoke
                  </button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  );
}

const STATUS_TONE: Record<string, string> = {
  resolved: "good",
  needs_pin: "warn",
  pending: "info",
  failed: "bad",
};

/* ------------------------------------------------------------------ */
/*  Resolve playground                                                 */
/* ------------------------------------------------------------------ */

function KeyNeeded() {
  return (
    <div className="panel gate">
      <h3>Paste your API key</h3>
      <p>
        This playground calls the live API as you. Mint a key on the{" "}
        <strong>API keys</strong> tab, then paste it in the box above.
      </p>
    </div>
  );
}

function ResolvePanel({ apiKey }: { apiKey: string }) {
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<Suggestion | null>(null);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [hl, setHl] = useState(0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ResolveResult | null>(null);
  const [exchange, setExchange] = useState<Exchange | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>(undefined);

  useEffect(() => {
    if (!query || picked) return;
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      try {
        const r = await fetch(`${API_URL}/v1/suggest?q=${encodeURIComponent(query)}`, {
          headers: { "X-API-Key": apiKey },
        });
        const data = await r.json();
        setSuggestions(data.suggestions ?? []);
        setOpen(true);
        setHl(0);
      } catch {
        setSuggestions([]);
      }
    }, 300);
    return () => clearTimeout(debounceRef.current);
  }, [query, picked, apiKey]);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (!boxRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  async function resolveNow(placeId?: string) {
    const body = placeId ? { place_id: placeId } : { text: query };
    setBusy(true);
    setResult(null);
    try {
      const r = await fetch(`${API_URL}/v1/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      setResult(r.ok ? data : null);
      setExchange({
        curl: `curl -X POST ${API_URL}/v1/resolve \\\n  -H "X-API-Key: $API_KEY" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(body)}'`,
        status: r.status,
        body: JSON.stringify(data, null, 2),
      });
    } finally {
      setBusy(false);
    }
  }

  function pick(s: Suggestion) {
    setPicked(s);
    setQuery(s.label);
    setOpen(false);
    resolveNow(s.id);
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHl((h) => (h + 1) % suggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHl((h) => (h - 1 + suggestions.length) % suggestions.length);
    } else if (e.key === "Enter" && open) {
      e.preventDefault();
      pick(suggestions[hl]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        Type how a Nigerian would describe an address — street, landmark, "opposite
        the big mosque". Pick a suggestion or hit <strong>Resolve</strong> to send
        raw text. This is the same call your checkout would make.
      </p>

      <div className="typeahead" ref={boxRef}>
        <input
          className="addr-input"
          value={query}
          placeholder="e.g. Allen Avenue, Ikeja"
          onChange={(e) => {
            setQuery(e.target.value);
            setPicked(null);
          }}
          onKeyDown={onKeyDown}
          onFocus={() => suggestions.length && setOpen(true)}
        />
        <button
          className="btn-primary"
          disabled={busy || !query.trim()}
          onClick={() => resolveNow()}
        >
          {busy ? "Resolving…" : "Resolve"}
        </button>
        {open && suggestions.length > 0 && (
          <ul className="suggest-list">
            {suggestions.map((s, i) => (
              <li
                key={s.id + i}
                className={i === hl ? "hl" : ""}
                onMouseEnter={() => setHl(i)}
                onClick={() => pick(s)}
              >
                <span className="s-label">{s.label}</span>
                {s.secondary && <span className="s-sec">{s.secondary}</span>}
              </li>
            ))}
          </ul>
        )}
      </div>

      {result && (
        <div className="result-card">
          <span className={`status ${STATUS_TONE[result.status] ?? "info"}`}>
            {result.status.replace("_", " ")}
          </span>
          {result.postcode_display && (
            <div className="postcode">{result.postcode_display}</div>
          )}
          <div className="result-meta">
            <span>
              method <code>{result.match_method}</code>
            </span>
            {result.confidence != null && (
              <span>
                confidence <code>{result.confidence.toFixed(2)}</code>
              </span>
            )}
            {result.coordinates && (
              <span>
                {result.coordinates.lat.toFixed(5)}, {result.coordinates.lng.toFixed(5)}
              </span>
            )}
          </div>
          {result.message && <p className="result-msg">{result.message}</p>}
        </div>
      )}

      {exchange && (
        <div className="exchange">
          <div className="ex-col">
            <div className="ex-head">Request</div>
            <pre className="ex-pre">
              <code>{exchange.curl}</code>
            </pre>
          </div>
          <div className="ex-col">
            <div className="ex-head">
              Response <span className="ex-status">{exchange.status}</span>
            </div>
            <pre className="ex-pre">
              <code>{exchange.body}</code>
            </pre>
          </div>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Shared exchange display + simple GET playground                    */
/* ------------------------------------------------------------------ */

function ExchangeView({ ex }: { ex: Exchange | null }) {
  if (!ex) return null;
  return (
    <div className="exchange">
      <div className="ex-col">
        <div className="ex-head">Request</div>
        <pre className="ex-pre">
          <code>{ex.curl}</code>
        </pre>
      </div>
      <div className="ex-col">
        <div className="ex-head">
          Response <span className="ex-status">{ex.status}</span>
        </div>
        <pre className="ex-pre">
          <code>{ex.body}</code>
        </pre>
      </div>
    </div>
  );
}

interface GetField {
  key: string;
  placeholder: string;
  options?: string[];
}

function GetPlayground({
  apiKey,
  title,
  copy,
  path,
  fields,
}: {
  apiKey: string;
  title: string;
  copy: string;
  path: string;
  fields: GetField[];
}) {
  const [vals, setVals] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [ex, setEx] = useState<Exchange | null>(null);

  async function run() {
    const qs = new URLSearchParams(
      fields
        .map((f): [string, string] => [f.key, vals[f.key] ?? f.options?.[0] ?? ""])
        .filter(([, v]) => v)
    ).toString();
    const url = `${API_URL}${path}?${qs}`;
    setBusy(true);
    try {
      const r = await fetch(url, { headers: { "X-API-Key": apiKey } });
      const d = await r.json();
      setEx({
        curl: `curl "${url}" \\\n  -H "X-API-Key: $API_KEY"`,
        status: r.status,
        body: JSON.stringify(d, null, 2),
      });
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="tool-block">
      <h4 className="panel-h">{title}</h4>
      <p className="panel-copy">{copy}</p>
      <div className="pg-row">
        {fields.map((f) =>
          f.options ? (
            <select
              key={f.key}
              value={vals[f.key] ?? f.options[0]}
              onChange={(e) => setVals((v) => ({ ...v, [f.key]: e.target.value }))}
            >
              {f.options.map((o) => (
                <option key={o}>{o}</option>
              ))}
            </select>
          ) : (
            <input
              key={f.key}
              placeholder={f.placeholder}
              value={vals[f.key] ?? ""}
              onChange={(e) => setVals((v) => ({ ...v, [f.key]: e.target.value }))}
            />
          )
        )}
        <button className="btn-primary" disabled={busy} onClick={run}>
          {busy ? "…" : "Run"}
        </button>
      </div>
      <ExchangeView ex={ex} />
    </div>
  );
}

function ToolsPanel({ apiKey }: { apiKey: string }) {
  return (
    <div className="panel">
      <p className="panel-copy">
        The supporting calls — distance, the verified-address vault and
        contact validation. Same key, same pattern as resolve.
      </p>

      <GetPlayground
        apiKey={apiKey}
        title="Distance + ETA"
        copy="Road distance and travel time between two points. Falls back to straight-line distance when the router is unavailable."
        path="/v1/geo/distance"
        fields={[
          { key: "from", placeholder: "from: 6.5244,3.3792" },
          { key: "to", placeholder: "to: 6.6018,3.3515" },
          { key: "mode", placeholder: "mode", options: ["driving", "two_wheeler", "walking", "bicycling", "transit"] },
        ]}
      />

      <GetPlayground
        apiKey={apiKey}
        title="Verified-address vault"
        copy="Look up a customer by phone or your customer ref — if they pin-confirmed once, reuse the record and skip the capture flow."
        path="/v1/vault/lookup"
        fields={[{ key: "handle", placeholder: "handle: 0803… or order-42" }]}
      />

      <GetPlayground
        apiKey={apiKey}
        title="Validate a phone number"
        copy="Normalises to +234 and detects the Nigerian carrier."
        path="/v1/validate/phone"
        fields={[{ key: "number", placeholder: "0803 123 4567" }]}
      />

      <GetPlayground
        apiKey={apiKey}
        title="Validate an email"
        copy="Syntax check plus an MX lookup on the domain."
        path="/v1/validate/email"
        fields={[{ key: "address", placeholder: "dev@example.com" }]}
      />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Geofences playground                                               */
/* ------------------------------------------------------------------ */

interface FenceRow {
  id: string;
  name: string;
  lat: number;
  lng: number;
  radius_m: number;
}

function GeofencesPanel({ apiKey }: { apiKey: string }) {
  const [fences, setFences] = useState<FenceRow[]>([]);
  const [form, setForm] = useState({ name: "", lat: "", lng: "", radius_m: "500" });
  const [ping, setPing] = useState({ asset_id: "", lat: "", lng: "" });
  const [ex, setEx] = useState<Exchange | null>(null);
  const [busy, setBusy] = useState(false);

  async function refresh() {
    const r = await fetch(`${API_URL}/v1/geofences`, {
      headers: { "X-API-Key": apiKey },
    });
    if (r.ok) setFences(await r.json());
  }

  useEffect(() => {
    refresh().catch(() => {});
  }, [apiKey]);

  async function create(e: React.FormEvent) {
    e.preventDefault();
    const body = {
      name: form.name,
      lat: Number(form.lat),
      lng: Number(form.lng),
      radius_m: Number(form.radius_m),
    };
    setBusy(true);
    try {
      const r = await fetch(`${API_URL}/v1/geofences`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
        body: JSON.stringify(body),
      });
      const d = await r.json();
      setEx({
        curl: `curl -X POST ${API_URL}/v1/geofences \\\n  -H "X-API-Key: $API_KEY" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(body)}'`,
        status: r.status,
        body: JSON.stringify(d, null, 2),
      });
      await refresh();
    } finally {
      setBusy(false);
    }
  }

  async function sendPing(e: React.FormEvent) {
    e.preventDefault();
    const body = { asset_id: ping.asset_id, lat: Number(ping.lat), lng: Number(ping.lng) };
    setBusy(true);
    try {
      const r = await fetch(`${API_URL}/v1/geofences/ping`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
        body: JSON.stringify(body),
      });
      const d = await r.json();
      setEx({
        curl: `curl -X POST ${API_URL}/v1/geofences/ping \\\n  -H "X-API-Key: $API_KEY" \\\n  -H "Content-Type: application/json" \\\n  -d '${JSON.stringify(body)}'`,
        status: r.status,
        body: JSON.stringify(d, null, 2),
      });
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    await fetch(`${API_URL}/v1/geofences/${id}`, {
      method: "DELETE",
      headers: { "X-API-Key": apiKey },
    });
    await refresh();
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        Circular zones around a pin, depot or market. Ping an asset's
        position and crossings fire <code>geofence.enter</code> /{" "}
        <code>geofence.exit</code> webhooks — proof of delivery.
      </p>

      <div className="geo-panels">
        <form className="tool-block" onSubmit={create}>
          <h4 className="panel-h">Create a fence</h4>
          <div className="pg-col">
            <input placeholder="name, e.g. Customer — order 441" value={form.name}
              onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))} required />
            <input placeholder="lat, e.g. 6.4281" value={form.lat}
              onChange={(e) => setForm((f) => ({ ...f, lat: e.target.value }))} required />
            <input placeholder="lng, e.g. 3.4219" value={form.lng}
              onChange={(e) => setForm((f) => ({ ...f, lng: e.target.value }))} required />
            <input placeholder="radius in metres" value={form.radius_m}
              onChange={(e) => setForm((f) => ({ ...f, radius_m: e.target.value }))} required />
            <button className="btn-primary" disabled={busy}>Create fence</button>
          </div>
        </form>

        <form className="tool-block" onSubmit={sendPing}>
          <h4 className="panel-h">Ping a position</h4>
          <div className="pg-col">
            <input placeholder="asset, e.g. rider-12 or order-441" value={ping.asset_id}
              onChange={(e) => setPing((p) => ({ ...p, asset_id: e.target.value }))} required />
            <input placeholder="lat" value={ping.lat}
              onChange={(e) => setPing((p) => ({ ...p, lat: e.target.value }))} required />
            <input placeholder="lng" value={ping.lng}
              onChange={(e) => setPing((p) => ({ ...p, lng: e.target.value }))} required />
            <button className="btn-primary" disabled={busy}>Ping</button>
          </div>
        </form>
      </div>

      {fences.length > 0 && (
        <table className="cleanse-table">
          <thead>
            <tr><th>name</th><th>centre</th><th>radius</th><th /></tr>
          </thead>
          <tbody>
            {fences.map((f) => (
              <tr key={f.id}>
                <td>{f.name}</td>
                <td>{f.lat.toFixed(4)}, {f.lng.toFixed(4)}</td>
                <td>{f.radius_m} m</td>
                <td><button className="btn-ghost-sm" onClick={() => remove(f.id)}>delete</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      <ExchangeView ex={ex} />
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Capture playground                                                 */
/* ------------------------------------------------------------------ */

function CapturePanel({ apiKey }: { apiKey: string }) {
  const [phone, setPhone] = useState("");
  const [channel, setChannel] = useState<"link" | "sms">("link");
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<CaptureResult | null>(null);
  const [err, setErr] = useState("");

  async function create() {
    setBusy(true);
    setErr("");
    setResult(null);
    try {
      const r = await fetch(`${API_URL}/v1/capture`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
        body: JSON.stringify({
          send_via: channel,
          phone: channel === "sms" ? phone : undefined,
        }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail ?? `HTTP ${r.status}`);
      setResult(data);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        For customers who aren't in your app — phone orders, WhatsApp chats, a
        driver at the gate. Creates a pin-confirm link you can send by SMS, QR or
        paste anywhere. They confirm, you get a webhook.
      </p>
      <div className="form-row">
        <input
          value={phone}
          onChange={(e) => setPhone(e.target.value)}
          placeholder="Phone e.g. 2348012345678 (SMS only)"
        />
        <select
          value={channel}
          onChange={(e) => setChannel(e.target.value as "link" | "sms")}
        >
          <option value="link">Just the link</option>
          <option value="sms">Send via SMS</option>
        </select>
        <button className="btn-primary" disabled={busy} onClick={create}>
          {busy ? "Creating…" : "Create link"}
        </button>
      </div>
      {err && <p className="err">{err}</p>}
      {result && (
        <div className="result-card">
          <div className="cap-line">
            <a href={result.url} target="_blank" rel="noreferrer">
              {result.url}
            </a>
            <span className="badge">via {result.delivery}</span>
          </div>
          <img
            className="qr"
            src={`${API_URL}${result.qr_url}`}
            alt="Capture link QR code"
            width={120}
            height={120}
          />
          <p className="muted">
            Expires {new Date(result.expires_at).toLocaleString()}
          </p>
        </div>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Webhooks                                                           */
/* ------------------------------------------------------------------ */

function WebhooksPanel({ apiKey, ownKey }: { apiKey: string; ownKey: boolean }) {
  const [webhooks, setWebhooks] = useState<Webhook[]>([]);
  const [url, setUrl] = useState("");
  const [err, setErr] = useState("");
  const [newSecret, setNewSecret] = useState("");

  const load = useCallback(() => {
    fetch(`${API_URL}/v1/webhooks`, { headers: { "X-API-Key": apiKey } })
      .then((r) => (r.ok ? r.json() : []))
      .then(setWebhooks)
      .catch(() => {});
  }, [apiKey]);

  useEffect(() => {
    if (ownKey) load();
  }, [ownKey, load]);

  async function add() {
    const r = await fetch(`${API_URL}/v1/webhooks`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify({ url }),
    });
    const data = await r.json();
    if (!r.ok) return setErr(data.detail ?? `HTTP ${r.status}`);
    setErr("");
    setUrl("");
    if (data.secret) setNewSecret(data.secret);
    load();
  }

  async function remove(id: string) {
    await fetch(`${API_URL}/v1/webhooks/${id}`, {
      method: "DELETE",
      headers: { "X-API-Key": apiKey },
    });
    load();
  }

  if (!ownKey) {
    return (
      <div className="panel gate">
        <h3>Webhooks need your own key</h3>
        <p>
          Webhooks are per-organisation. Mint a key on the{" "}
          <strong>API keys</strong> tab, then paste it in the box above.
        </p>
      </div>
    );
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        Register an HTTPS endpoint and we'll POST signed events —{" "}
        <code>resolution.completed</code>, <code>pending.resolved</code> — the
        moment they happen. Verify <code>X-Adiresi-Signature</code> with the
        secret shown once on create.
      </p>
      <div className="form-row">
        <input
          value={url}
          onChange={(e) => setUrl(e.target.value)}
          placeholder="https://yourapp.com/hooks/adiresi"
        />
        <button className="btn-primary" onClick={add} disabled={!url.trim()}>
          Register
        </button>
      </div>
      {newSecret && (
        <p className="secret-note">
          Signing secret (shown once): <code>{newSecret}</code>
        </p>
      )}
      {err && <p className="err">{err}</p>}
      <ul className="hook-list">
        {webhooks.map((w) => (
          <li key={w.id}>
            <code>{w.url}</code>
            <span className="hook-events">{w.events.join(", ")}</span>
            <button className="btn-ghost-sm" onClick={() => remove(w.id)}>
              Delete
            </button>
          </li>
        ))}
        {webhooks.length === 0 && <li className="muted">No endpoints yet.</li>}
      </ul>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Bulk cleanse                                                       */
/* ------------------------------------------------------------------ */

interface CleanseJob {
  job_id: string;
  status: string;
  total: number;
  done: number;
  results:
    | {
        input: string;
        status: string;
        postcode_display: string | null;
        confidence: number | null;
        message: string | null;
      }[]
    | null;
}

function CleansePanel({ apiKey }: { apiKey: string }) {
  const [input, setInput] = useState(
    "4 Adeola Odeku, Victoria Island, Lagos\n12 Allen Avenue, Ikeja\nOpposite NNPC station, Gwagwalada",
  );
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const [job, setJob] = useState<CleanseJob | null>(null);

  useEffect(() => {
    if (!job || job.status === "done" || job.status === "failed") return;
    const t = setTimeout(async () => {
      const r = await fetch(`${API_URL}/v1/cleanse/${job.job_id}`, {
        headers: { "X-API-Key": apiKey },
      });
      if (r.ok) setJob(await r.json());
    }, 1500);
    return () => clearTimeout(t);
  }, [job, apiKey]);

  async function run() {
    const addresses = input
      .split("\n")
      .map((l) => l.trim())
      .filter(Boolean);
    if (addresses.length === 0) return;
    setBusy(true);
    setErr("");
    setJob(null);
    try {
      const r = await fetch(`${API_URL}/v1/cleanse`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
        body: JSON.stringify({ addresses: addresses.slice(0, 50) }),
      });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail ?? `HTTP ${r.status}`);
      setJob(data);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        Paste addresses exactly as your customers wrote them — one per line.
        We resolve each through the full pipeline and give you postcodes,
        coordinates and confidence back, as JSON or CSV. (Up to 50 rows here;
        the API takes 500.)
      </p>
      <textarea
        className="cleanse-input"
        rows={6}
        value={input}
        onChange={(e) => setInput(e.target.value)}
      />
      <div className="form-row">
        <button className="btn-primary" disabled={busy} onClick={run}>
          {busy ? "Queueing…" : "Cleanse"}
        </button>
        {job && (
          <span className="badge">
            {job.status} · {job.done}/{job.total}
          </span>
        )}
        {job?.status === "done" && (
          <a
            className="btn-ghost-sm"
            href={`${API_URL}/v1/cleanse/${job.job_id}/csv`}
            target="_blank"
            rel="noreferrer"
          >
            Download CSV
          </a>
        )}
      </div>
      {err && <p className="err">{err}</p>}
      {job?.results && (
        <table className="cleanse-table">
          <thead>
            <tr>
              <th>Input</th>
              <th>Status</th>
              <th>Postcode</th>
              <th>Confidence</th>
            </tr>
          </thead>
          <tbody>
            {job.results.map((r, i) => (
              <tr key={i}>
                <td>{r.input}</td>
                <td>
                  <span className={`status sm ${STATUS_TONE[r.status] ?? "info"}`}>
                    {r.status}
                  </span>
                </td>
                <td>
                  <code>{r.postcode_display ?? "—"}</code>
                </td>
                <td>{r.confidence != null ? r.confidence.toFixed(2) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Leads                                                              */
/* ------------------------------------------------------------------ */

interface Lead {
  id: string;
  email: string;
  company: string | null;
  use_case: string | null;
  created_at: string;
}

function LeadsPanel({ apiKey, ownKey }: { apiKey: string; ownKey: boolean }) {
  const [leads, setLeads] = useState<Lead[]>([]);
  const [err, setErr] = useState("");

  useEffect(() => {
    if (!ownKey) return;
    fetch(`${API_URL}/v1/leads`, { headers: { "X-API-Key": apiKey } })
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
      .then(setLeads)
      .catch((e) => setErr(e.message));
  }, [apiKey, ownKey]);

  if (!ownKey) {
    return (
      <div className="panel gate">
        <h3>Leads need an admin key</h3>
        <p>
          <code>GET /v1/leads</code> returns the platform's early-access signups
          — gated to admin orgs. Paste your admin key in the box above.
        </p>
      </div>
    );
  }

  return (
    <div className="panel">
      <p className="panel-copy">
        Early-access signups collected by <code>POST /v1/early-access</code> —
        your customer pipeline before a full dashboard exists.
      </p>
      {err && <p className="err">{err}</p>}
      <table className="cleanse-table">
        <thead>
          <tr>
            <th>Email</th>
            <th>Company</th>
            <th>Use case</th>
            <th>When</th>
          </tr>
        </thead>
        <tbody>
          {leads.map((l) => (
            <tr key={l.id}>
              <td>{l.email}</td>
              <td>{l.company ?? "—"}</td>
              <td>{l.use_case ?? "—"}</td>
              <td>{new Date(l.created_at).toLocaleString()}</td>
            </tr>
          ))}
          {leads.length === 0 && !err && (
            <tr>
              <td colSpan={4} className="muted">
                No leads yet.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/*  Docs                                                               */
/* ------------------------------------------------------------------ */

const ENDPOINTS = [
  {
    m: "POST",
    p: "/v1/resolve",
    d: "Resolve free text, a Maps link, a place_id or a pin into a NIPOST building postcode.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/suggest?q=",
    d: "Typeahead suggestions for the address dropdown — debounce ~300ms, min 3 chars.",
    auth: true,
  },
  {
    m: "POST",
    p: "/v1/capture",
    d: "Create a pin-confirm capture link; deliver via SMS (send_via + phone) or copy the URL.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/capture/{token}/qr.png",
    d: "QR code PNG for a capture link — print on delivery notes or show on an agent's phone.",
    auth: true,
  },
  {
    m: "GET / POST / DELETE",
    p: "/v1/webhooks",
    d: "Manage event endpoints. Events: resolution.completed, pending.resolved, capture.confirmed, geofence.enter, geofence.exit.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/vault/lookup?handle=",
    d: "Has this customer already pin-confirmed an address? Returns postcode + coordinates so repeat orders skip the capture flow.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/geo/distance?from=&to=&mode=",
    d: "Road distance and ETA between two points (driving, two_wheeler, walking, bicycling, transit). Straight-line fallback if the router is unavailable.",
    auth: true,
  },
  {
    m: "GET / POST / PATCH / DELETE",
    p: "/v1/geofences",
    d: "Circular zones around a pin, depot or market. POST /v1/geofences/ping evaluates an asset's position and fires geofence.enter / geofence.exit webhooks on crossings.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/validate/phone?number=",
    d: "Normalise a Nigerian number to +234 and detect the carrier (mtn, airtel, glo, 9mobile, ntel).",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/validate/email?address=",
    d: "Email syntax check plus MX lookup on the domain.",
    auth: true,
  },
  {
    m: "POST / GET",
    p: "/v1/cleanse",
    d: "Bulk-resolve a list of free-form addresses; poll the job, download results as JSON or /csv.",
    auth: true,
  },
  {
    m: "POST",
    p: "/v1/watch",
    d: "Public: leave coordinates + phone → SMS the day the building gets a postcode.",
    auth: false,
  },
  {
    m: "GET",
    p: "/v1/leads",
    d: "Early-access signups your org collected — the customer pipeline.",
    auth: true,
  },
  {
    m: "GET",
    p: "/v1/legacy-zip/{code}",
    d: "What a legacy 6-digit zip covered (locality, LGA, state). Resolve also returns legacy_postcode; cleanse flags typed zips that contradict the location.",
    auth: false,
  },
  {
    m: "GET",
    p: "/v1/widget.js",
    d: "The embeddable widget bundle — pair with a <div data-adiresi> tag.",
    auth: false,
  },
  {
    m: "GET",
    p: "/healthz",
    d: "Liveness + whether NIPOST is running mock or live.",
    auth: false,
  },
];

const CURL = `# resolve a free-form Nigerian address
curl -X POST ${API_URL}/v1/resolve \\
  -H "X-API-Key: adr_..." \\
  -H "Content-Type: application/json" \\
  -d '{"text": "opposite Mobil, after the second gate, Lekki"}'`;

const STATUSES = [
  { s: "resolved", d: "Postcode returned, confidence high enough to trust" },
  { s: "needs_pin", d: "We have a candidate — show the map, let the human confirm" },
  { s: "pending", d: "Building has no NIPOST code yet — tracked, pushed via webhook when assigned" },
  { s: "failed", d: "Input couldn't be interpreted — collect more detail" },
];

function Docs() {
  return (
    <section className="docs" id="docs">
      <h2 className="docs-title">API reference</h2>
      <p className="docs-sub">
        Base URL <code>{API_URL}</code> · authenticate with{" "}
        <code>X-API-Key: adr_…</code> on every call. Interactive explorer at{" "}
        <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer">
          {API_URL}/docs
        </a>
        .
      </p>

      <div className="docs-grid">
        <table className="docs-table">
          <tbody>
            {ENDPOINTS.map((e) => (
              <tr key={e.p}>
                <td>
                  <code className="method">{e.m}</code>
                  <code className="path">{e.p}</code>
                </td>
                <td>{e.d}</td>
                <td>{e.auth ? "key" : "open"}</td>
              </tr>
            ))}
          </tbody>
        </table>

        <div className="docs-side">
          <h4>Quick start</h4>
          <pre className="ex-pre">
            <code>{CURL}</code>
          </pre>
          <h4>Resolution statuses</h4>
          <ul className="status-list">
            {STATUSES.map((s) => (
              <li key={s.s}>
                <span className={`status sm ${STATUS_TONE[s.s]}`}>{s.s}</span>
                <span>{s.d}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

/* ------------------------------------------------------------------ */
/*  App                                                                */
/* ------------------------------------------------------------------ */

export default function App() {
  const [tab, setTab] = useState<Tab>("Overview");
  const [session, setSession] = useState("");
  const [user, setUser] = useState<SessionUser | null>(null);
  const [authReady, setAuthReady] = useState(false);
  const [ownKey, setOwnKey] = useState(() => localStorage.getItem("adr_key") ?? "");
  const [health, setHealth] = useState("connecting…");

  const apiKey = ownKey;

  // Bootstrap: exchange a Google callback code, then validate the session.
  useEffect(() => {
    const code = window.location.hash.match(/code=([\w-]+)/)?.[1];
    (async () => {
      let tok = localStorage.getItem(SESSION_KEY) ?? "";
      if (code) {
        history.replaceState(null, "", window.location.pathname);
        try {
          const r = await fetch(`${API_URL}/v1/auth/exchange`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ code }),
          });
          if (r.ok) {
            tok = (await r.json()).session_token;
            localStorage.setItem(SESSION_KEY, tok);
          }
        } catch {
          /* fall through — treat as signed out */
        }
      }
      if (tok) {
        try {
          const me = await fetch(`${API_URL}/v1/auth/me`, {
            headers: { Authorization: `Bearer ${tok}` },
          });
          if (me.ok) {
            setUser(await me.json());
            setSession(tok);
            setSignedInFlag(true);
          } else {
            localStorage.removeItem(SESSION_KEY);
            setSignedInFlag(false);
          }
        } catch {
          localStorage.removeItem(SESSION_KEY);
          setSignedInFlag(false);
        }
      }
      setAuthReady(true);
    })();
  }, []);

  useEffect(() => {
    fetch(`${API_URL}/healthz`)
      .then((r) => r.json())
      .then((h) => setHealth(`api ok · nipost ${h.nipost}`))
      .catch(() => setHealth("api unreachable"));
  }, []);

  function saveOwnKey(k: string) {
    setOwnKey(k);
    localStorage.setItem("adr_key", k);
  }

  async function signOut() {
    await fetch(`${API_URL}/v1/auth/logout`, {
      method: "POST",
      headers: { Authorization: `Bearer ${session}` },
    }).catch(() => {});
    localStorage.removeItem(SESSION_KEY);
    setSignedInFlag(false);
    setSession("");
    setUser(null);
  }

  if (!authReady) return <div className="pg"><p className="muted">Loading…</p></div>;
  if (!session || !user) return <LoginScreen />;

  return (
    <div className="pg">
      <nav className="nav">
        <a href={SITE_URL} className="brand">
          {LOGO}
          Àdírẹ́sì<span className="brand-dot">.</span>
          <span className="brand-tag">Dashboard</span>
          <span className="brand-tag beta">beta</span>
        </a>
        <div className="nav-links">
          <a href="#docs">Docs</a>
          <a href={`${API_URL}/docs`} target="_blank" rel="noreferrer">
            API explorer
          </a>
          <a href={SITE_URL}>Site</a>
          <span className="user-chip">
            {user.avatar_url ? <img src={user.avatar_url} alt="" /> : null}
            {user.name ?? user.email}
          </span>
          <button className="btn-ghost-sm" onClick={signOut}>
            Sign out
          </button>
        </div>
      </nav>

      <header className="pg-head">
        <div>
          <p className="eyebrow">Dashboard</p>
          <h1>
            Welcome back, <em>{user.name?.split(" ")[0] ?? user.email}</em>.
          </h1>
          <p className="sub">
            Keys, usage and the playground — everything in one place.
          </p>
        </div>
        <div className="key-box">
          <span className="health">
            <span className="health-dot" /> {health}
          </span>
          <div className="key-mode">
            <span className="badge">{ownKey ? "your key" : "playground key"}</span>
          </div>
          <input
            className="key-input"
            type="password"
            value={ownKey}
            placeholder="adr_… paste your key"
            onChange={(e) => saveOwnKey(e.target.value)}
          />
          {!ownKey && (
            <p className="muted sm">
              Mint a key on the API keys tab, paste it here to use the playground.
            </p>
          )}
        </div>
      </header>

      <div className="tabs">
        {(user.is_admin ? TABS : TABS.filter((t) => t !== "Leads")).map((t) => (
          <button key={t} className={t === tab ? "tab active" : "tab"} onClick={() => setTab(t)}>
            {t}
          </button>
        ))}
      </div>

      {tab === "Overview" && (
        <OverviewPanel token={session} onGoKeys={() => setTab("API keys")} />
      )}
      {tab === "API keys" && <KeysPanel token={session} onUseKey={saveOwnKey} />}
      {tab === "Resolve" && (apiKey ? <ResolvePanel apiKey={apiKey} /> : <KeyNeeded />)}
      {tab === "Capture link" && (apiKey ? <CapturePanel apiKey={apiKey} /> : <KeyNeeded />)}
      {tab === "Tools" && (apiKey ? <ToolsPanel apiKey={apiKey} /> : <KeyNeeded />)}
      {tab === "Geofences" && (apiKey ? <GeofencesPanel apiKey={apiKey} /> : <KeyNeeded />)}
      {tab === "Cleanse" && (apiKey ? <CleansePanel apiKey={apiKey} /> : <KeyNeeded />)}
      {tab === "Webhooks" && <WebhooksPanel apiKey={apiKey} ownKey={Boolean(ownKey)} />}
      {tab === "Leads" && <LeadsPanel apiKey={apiKey} ownKey={Boolean(ownKey)} />}

      <Docs />

      <footer className="footer">
        <span>
          © 2026 Àdírẹ́sì. The address layer for Nigeria.
        </span>
      </footer>
    </div>
  );
}
