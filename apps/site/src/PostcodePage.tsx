import { useEffect, useRef, useState } from "react";
import { SiteFooter, SiteNav } from "./chrome";
import { CodeAnatomy } from "./codeAnatomy";
import { loadGmaps } from "./gmaps";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const DEMO_KEY = import.meta.env.VITE_DEMO_KEY ?? "";

interface Suggestion {
  id: string;
  label: string;
  secondary: string;
}

interface ResolveResult {
  status: string;
  postcode: string | null;
  postcode_display: string | null;
  legacy_locality: string | null;
  coordinates: { lat: number; lng: number } | null;
  confidence: number | null;
  nearest_coded_m: number | null;
  matched_label: string | null;
  message: string | null;
}

export default function PostcodePage() {
  const [query, setQuery] = useState(
    () => new URLSearchParams(window.location.search).get("q") ?? ""
  );
  const [picked, setPicked] = useState<Suggestion | null>(null);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [open, setOpen] = useState(false);
  const [hl, setHl] = useState(0);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<ResolveResult | null>(null);
  const [resolveErr, setResolveErr] = useState<string | null>(null);
  const [email, setEmail] = useState("");
  const [watchState, setWatchState] = useState<"idle" | "busy" | "done" | "err">("idle");
  const [copied, setCopied] = useState(false);
  const [sendOpen, setSendOpen] = useState(false);
  const [sendEmail, setSendEmail] = useState("");
  const [sendState, setSendState] = useState<"idle" | "busy" | "done" | "err">("idle");
  const [shareOpen, setShareOpen] = useState(false);
  const [pinOpen, setPinOpen] = useState(false);
  const [pinErr, setPinErr] = useState<string | null>(null);
  const [pinPlaced, setPinPlaced] = useState(false);
  const [codedCount, setCodedCount] = useState(0);
  const pinMapRef = useRef<HTMLDivElement>(null);
  const pinPosRef = useRef<{ lat: number; lng: number } | null>(null);
  const boxRef = useRef<HTMLDivElement>(null);
  const debounceRef = useRef<ReturnType<typeof setTimeout>>(undefined);
  // Places autocomplete session — one billed session per typing run.
  const sessionRef = useRef(crypto.randomUUID());

  useEffect(() => {
    if (!query || picked) return;
    clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(async () => {
      try {
        const r = await fetch(
          `${API_URL}/v1/suggest?q=${encodeURIComponent(query)}&session=${sessionRef.current}`,
          { headers: { "X-API-Key": DEMO_KEY } },
        );
        const data = await r.json();
        setSuggestions(data.suggestions ?? []);
        setOpen(true);
        setHl(0);
      } catch {
        setSuggestions([]);
      }
    }, 300);
    return () => clearTimeout(debounceRef.current);
  }, [query, picked]);

  useEffect(() => {
    const onClick = (e: MouseEvent) => {
      if (!boxRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", onClick);
    return () => document.removeEventListener("mousedown", onClick);
  }, []);

  // Draggable-pin fallback map — mounted only when the user asks for it.
  useEffect(() => {
    if (!pinOpen) return;
    setPinPlaced(false);
    setCodedCount(0);
    let alive = true;
    (async () => {
      try {
        await loadGmaps();
      } catch {
        if (alive) setPinErr("The map didn't load. Check your connection and try again.");
        return;
      }
      if (!alive || !pinMapRef.current) return;
      const g = window.google.maps;
      const center = result?.coordinates ?? { lat: 6.5244, lng: 3.3792 };
      // coordinates + a matched label means the input only geocoded to an
      // area — centre the map on it but don't drop a pin that asserts a spot.
      const coarse =
        result?.status === "needs_pin" && !!result?.matched_label;
      const map = new g.Map(pinMapRef.current, {
        center,
        zoom: coarse ? 14 : 16,
        disableDefaultUI: true,
        zoomControl: true,
        clickableIcons: false,
      });
      let marker: any = null;
      const place = (ll: { lat: number; lng: number }) => {
        if (!marker) {
          marker = new g.Marker({ map, position: ll, draggable: true });
          marker.addListener("dragend", () => {
            const p = marker.getPosition();
            pinPosRef.current = { lat: p.lat(), lng: p.lng() };
          });
        } else {
          marker.setPosition(ll);
        }
        pinPosRef.current = ll;
        setPinPlaced(true);
      };
      map.addListener("click", (e: any) => {
        place({ lat: e.latLng.lat(), lng: e.latLng.lng() });
      });
      if (!coarse) place({ ...center });
      // Coded buildings nearby — tapping one is the user saying "that's my
      // building", which resolves at its position and hands back its code.
      try {
        const r = await fetch(
          `${API_URL}/v1/geo/nearby?lat=${center.lat}&lng=${center.lng}&radius=500`,
          { headers: { "X-API-Key": DEMO_KEY } },
        );
        const data = await r.json();
        const units = ((data.units ?? []) as any[]).filter(
          (u) => u.lat != null && u.lng != null,
        );
        if (!alive) return;
        units.forEach((u) => {
          const m = new g.Marker({
            map,
            position: { lat: u.lat, lng: u.lng },
            title: u.postcode_display ?? u.postcode,
            icon: {
              url: "https://maps.google.com/mapfiles/ms/icons/green-dot.png",
            },
          });
          m.addListener("click", () =>
            resolveNow({ coords: { lat: u.lat, lng: u.lng } }),
          );
        });
        if (units.length > 0) setCodedCount(units.length);
      } catch {
        /* coded overlay is best-effort — the pin flow still works */
      }
    })();
    return () => {
      alive = false;
    };
  }, [pinOpen]); // eslint-disable-line react-hooks/exhaustive-deps

  function usePin() {
    const pos = pinPosRef.current;
    if (!pos) return;
    resolveNow({ coords: pos });
  }

  async function resolveNow(opts?: {
    placeId?: string;
    coords?: { lat: number; lng: number };
  }) {
    sessionRef.current = crypto.randomUUID(); // a resolve ends the autocomplete session
    setBusy(true);
    setResult(null);
    setResolveErr(null);
    setWatchState("idle");
    setPinOpen(false);
    const body = opts?.placeId
      ? { place_id: opts.placeId }
      : opts?.coords
        ? { coordinates: opts.coords }
        : { text: query };
    try {
      const r = await fetch(`${API_URL}/v1/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-API-Key": DEMO_KEY },
        body: JSON.stringify(body),
      });
      const data = await r.json();
      if (r.ok) {
        setResult(data);
      } else if (r.status === 401 || r.status === 403 || r.status >= 500) {
        setResolveErr(
          "Something's wrong on our end. Try again in a moment."
        );
      } else {
        setResolveErr(
          "Something went wrong looking that up. Try again, or describe it a little differently."
        );
      }
    } catch {
      setResolveErr("Couldn't reach the service. Check your connection.");
    } finally {
      setBusy(false);
    }
  }

  function pick(s: Suggestion) {
    setPicked(s);
    setQuery(s.label);
    setOpen(false);
    resolveNow({ placeId: s.id });
  }

  function onKeyDown(e: React.KeyboardEvent) {
    if (!open || suggestions.length === 0) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      setHl((h) => (h + 1) % suggestions.length);
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      setHl((h) => (h - 1 + suggestions.length) % suggestions.length);
    } else if (e.key === "Enter") {
      e.preventDefault();
      pick(suggestions[hl]);
    } else if (e.key === "Escape") {
      setOpen(false);
    }
  }

  async function watch(e: React.FormEvent) {
    e.preventDefault();
    if (!result?.coordinates) return;
    setWatchState("busy");
    try {
      const r = await fetch(`${API_URL}/v1/watch`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ coordinates: result.coordinates, contact: email }),
      });
      if (!r.ok) throw new Error();
      setWatchState("done");
    } catch {
      setWatchState("err");
    }
  }

  async function copyCode() {
    if (!result?.postcode_display) return;
    try {
      await navigator.clipboard.writeText(result.postcode_display);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      /* clipboard unavailable — the code is right there to select */
    }
  }

  async function sendToMe(e: React.FormEvent) {
    e.preventDefault();
    if (!result?.postcode) return;
    setSendState("busy");
    try {
      const r = await fetch(`${API_URL}/v1/send`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: sendEmail,
          postcode: result.postcode,
          locality: result.legacy_locality,
          address: (picked?.label ?? query).slice(0, 200) || undefined,
        }),
      });
      if (!r.ok) throw new Error();
      setSendState("done");
    } catch {
      setSendState("err");
    }
  }

  const cardAddr = (picked?.label ?? query).slice(0, 200);
  const cardParams = result?.postcode
    ? `code=${encodeURIComponent(result.postcode)}` +
      (cardAddr ? `&address=${encodeURIComponent(cardAddr)}` : "") +
      (result.legacy_locality ? `&locality=${encodeURIComponent(result.legacy_locality)}` : "")
    : null;
  const pdfUrl = cardParams ? `${API_URL}/v1/postcode-card.pdf?${cardParams}&src=site` : null;

  const shareText = result?.postcode_display
    ? `Just found my building's official postcode on Adiresi: ${result.postcode_display}. Find yours too:`
    : "";
  const shareUrl = `${window.location.origin}/postcode`;
  const SHARE_LINKS = [
    {
      label: "X",
      href: `https://twitter.com/intent/tweet?text=${encodeURIComponent(shareText)}&url=${encodeURIComponent(shareUrl)}`,
    },
    {
      label: "WhatsApp",
      href: `https://wa.me/?text=${encodeURIComponent(`${shareText} ${shareUrl}`)}`,
    },
    {
      label: "Facebook",
      href: `https://www.facebook.com/sharer/sharer.php?u=${encodeURIComponent(shareUrl)}&quote=${encodeURIComponent(shareText)}`,
    },
    {
      label: "LinkedIn",
      href: `https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(shareUrl)}`,
    },
    {
      label: "Telegram",
      href: `https://t.me/share/url?url=${encodeURIComponent(shareUrl)}&text=${encodeURIComponent(shareText)}`,
    },
  ];

  async function share() {
    if (navigator.share) {
      try {
        await navigator.share({ title: "My Adiresi postcode", text: shareText, url: shareUrl });
        return;
      } catch {
        /* user dismissed or share unavailable — fall through to the social row */
      }
    }
    setShareOpen((o) => !o);
  }

  return (
    <div className="page">
      <SiteNav />

      <section className="tool band band-light">
        <p className="eyebrow">Free tool</p>
        <h1 className="tool-title">
          Find your building's <em>official postcode</em>.
        </h1>
        <p className="sub">
          Describe where you live the way you'd describe it to a driver: street,
          landmark, "opposite the big gate". We'll find the building on the NIPOST
          grid and give you its code.
        </p>
        <p className="env-note">
          <strong>We're on NIPOST's test environment.</strong> Better results
          come when we switch to NIPOST Live.
        </p>

        <div className="tool-body">
          <div className="tool-card">
            <div className="typeahead" ref={boxRef}>
            <input
              className="addr-input"
              value={query}
              placeholder="e.g. 12 Allen Avenue, Ikeja"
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
              {busy ? "Looking…" : "Find my postcode"}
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

          {resolveErr && (
            <div className="tool-result">
              <span className="status warn">couldn't resolve</span>
              <p className="gs-err">{resolveErr}</p>
            </div>
          )}
          {result && (
            <div className="tool-result">
              {result.status === "resolved" && result.postcode_display ? (
                <>
                  <span className="status good">found</span>
                  <div className="tool-code">{result.postcode_display}</div>
                  <p className="muted">
                    That's your building's official NIPOST digital postcode.
                    Share it with anyone who needs to find you.
                  </p>
                  <div className="code-actions">
                    <button className="btn-ghost-sm" onClick={copyCode}>
                      {copied ? "✓ Copied" : "Copy"}
                    </button>
                    <button className="btn-ghost-sm" onClick={() => setSendOpen((o) => !o)}>
                      Send to me
                    </button>
                    <button className="btn-ghost-sm" onClick={share}>
                      Share
                    </button>
                  </div>
                  {pdfUrl && (
                    <a className="btn-card" href={pdfUrl} target="_blank" rel="noreferrer">
                      Download my address card
                      <span className="btn-card-sub">PDF · with scannable barcode</span>
                    </a>
                  )}
                  <p className="tool-disclaimer">
                    Codes come from NIPOST's official system. We're on their
                    test environment at the moment, so some areas aren't coded yet.
                  </p>
                  {shareOpen && (
                    <div className="share-row">
                      {SHARE_LINKS.map((l) => (
                        <a
                          key={l.label}
                          className="btn-ghost-sm"
                          href={l.href}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {l.label}
                        </a>
                      ))}
                      <button
                        className="btn-ghost-sm"
                        onClick={() => {
                          navigator.clipboard.writeText(
                            `${shareText} ${shareUrl}`
                          );
                          setShareOpen(false);
                        }}
                      >
                        Copy link
                      </button>
                    </div>
                  )}
                  {sendOpen && sendState !== "done" && (
                    <form className="watch-form" onSubmit={sendToMe}>
                      <input
                        type="email"
                        value={sendEmail}
                        onChange={(e) => setSendEmail(e.target.value)}
                        placeholder="you@example.com"
                        required
                      />
                      <button className="btn-primary" disabled={sendState === "busy"}>
                        {sendState === "busy" ? "Sending…" : "Email me my code"}
                      </button>
                    </form>
                  )}
                  {sendState === "done" && (
                    <p className="watch-done">Sent. Check your inbox.</p>
                  )}
                  {sendState === "err" && (
                    <p className="gs-err">Couldn't send that. Try again.</p>
                  )}
                </>
              ) : result.status === "pending" ? (
                <>
                  <span className="status info">not coded yet</span>
                  <p>
                    Your building is located, but there's no postcode on record
                    for it yet.{" "}
                    {result.nearest_coded_m != null
                      ? `The nearest coded building is ${
                          result.nearest_coded_m >= 1000
                            ? `${(result.nearest_coded_m / 1000).toFixed(1)}km`
                            : `${Math.round(result.nearest_coded_m)}m`
                        } away.`
                      : "No buildings within 2km have a code on record."}
                  </p>
                  {watchState === "done" ? (
                    <p className="watch-done">
                      Done. We're watching it — you'll get an email if a code
                      is assigned.
                    </p>
                  ) : (
                    <>
                      <p className="watch-lead">
                        Leave your email — we'll let you know if a code is
                        assigned.
                      </p>
                      <form className="watch-form" onSubmit={watch}>
                        <input
                          type="email"
                          value={email}
                          onChange={(e) => setEmail(e.target.value)}
                          placeholder="Email e.g. you@example.com"
                          required
                        />
                        <button className="btn-primary" disabled={watchState === "busy"}>
                          {watchState === "busy" ? "Saving…" : "Email me the code"}
                        </button>
                      </form>
                    </>
                  )}
                  {watchState === "err" && (
                    <p className="gs-err">Couldn't save that. Try again.</p>
                  )}
                </>
              ) : (
                <>
                  <span className="status warn">needs a pin</span>
                  <p>
                    {result.message ??
                      (result.coordinates
                        ? "We found a match but the confidence is low. Nudge the pin onto your exact doorstep and we'll check again."
                        : "We couldn't place that address on the map. Drop a pin where it actually is and we'll check again.")}
                  </p>
                </>
              )}
              {(result.status === "pending" || result.status === "needs_pin") && (
                <>
                  {result.matched_label ? (
                    <p className="matched-note">
                      We placed this near {result.matched_label}.{" "}
                      <button
                        className="linklike"
                        onClick={() => setPinOpen((o) => !o)}
                      >
                        {pinOpen ? "Hide the map" : "Wrong area? Pin it yourself"}
                      </button>
                    </p>
                  ) : (
                    <button
                      className="btn-ghost-sm"
                      onClick={() => setPinOpen((o) => !o)}
                    >
                      {pinOpen ? "Hide the map" : "Drop a pin instead"}
                    </button>
                  )}
                  {pinOpen &&
                    (pinErr ? (
                      <p className="gs-err">{pinErr}</p>
                    ) : (
                      <div className="pin-box">
                        <div className="pin-map" ref={pinMapRef} />
                        <p className="muted pin-hint">
                          {pinPlaced
                            ? "Drag the marker or tap the map onto your doorstep."
                            : "Tap the map on your doorstep to place the pin."}
                          {codedCount > 0 &&
                            " Green markers already have postcodes. Tap yours if it's coded."}
                        </p>
                        <button
                          className="btn-primary"
                          onClick={usePin}
                          disabled={busy || !pinPlaced}
                        >
                          {busy ? "Checking…" : "Use this spot"}
                        </button>
                      </div>
                    ))}
                </>
              )}
            </div>
          )}
          </div>

          <aside className="tool-aside">
            <img
              className="card-img"
              src={`${API_URL}/v1/postcode-card.svg?code=FC-02-C40-EY-24&address=12%20Aminu%20Kano%20Crescent%2C%20Wuse%20II&locality=Abuja%20FCT&src=aside`}
              alt="Example Adiresi address card: address, official postcode and scannable barcode"
            />
            <p>
              Every lookup comes with a card like this: your address, the code
              and a scannable barcode. Download the PDF, keep it, share it with
              anyone who needs to find you.
            </p>
          </aside>
        </div>

        <p className="tool-foot muted">
          Building this into a product? It's one POST:{" "}
          <a href="/features">see the API</a> or grab a test key below.
        </p>
      </section>

      <section className="band band-dark">
        <p className="eyebrow">Anatomy</p>
        <h2 className="section-title">How to read your postcode</h2>
        <div className="code-edu">
          <p>
            The new postcode is five short parts, each one narrowing down from
            your state to your building.
          </p>
          <CodeAnatomy code="FC-02-C40-EY-24" />
          <p>
            The old six-digit zip pointed at a delivery office. This one points
            at your building.
          </p>
        </div>
      </section>

      <SiteFooter />
    </div>
  );
}
