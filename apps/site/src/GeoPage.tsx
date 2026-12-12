import { useEffect, useRef, useState } from "react";
import { SiteFooter, SiteNav } from "./chrome";
import { CodeAnatomy, STATES } from "./codeAnatomy";
import { loadGmaps } from "./gmaps";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const NATIONAL_THEATRE = { lat: 6.4764, lng: 3.3693, label: "National Theatre, Lagos" };

// Coverage is Nigeria-only, so a granted location outside the country is no
// more useful than a denied one — fall back to Lagos either way.
const NIGERIA = { minLat: 3.9, maxLat: 14.2, minLng: 2.5, maxLng: 15.0 };

function homePosition(): Promise<GeoPlace & { own: boolean; abroad?: boolean }> {
  const fallback = { ...NATIONAL_THEATRE, own: false };
  if (!("geolocation" in navigator)) return Promise.resolve(fallback);
  return new Promise((resolve) => {
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        const { latitude: lat, longitude: lng } = pos.coords;
        const here =
          lat >= NIGERIA.minLat &&
          lat <= NIGERIA.maxLat &&
          lng >= NIGERIA.minLng &&
          lng <= NIGERIA.maxLng;
        resolve(
          here
            ? { lat, lng, label: "Your location", own: true }
            : { ...fallback, abroad: true }
        );
      },
      () => resolve(fallback),
      { timeout: 6000, maximumAge: 600000 }
    );
  });
}

interface GeoPlace {
  label: string;
  lat: number;
  lng: number;
}

interface GeoUnit {
  postcode: string;
  postcode_display: string | null;
  distance_m: number | null;
}

const RADIUS_M = 1000;

// State codes to names so a unit reads "Lagos · cluster CG · unit 02",
// not just letters and numbers.
function describeUnit(postcode: string): string | null {
  const seg = postcode.replace(/-/g, " ").trim().split(/\s+/);
  if (seg.length < 5) return null;
  const [state, , district, cluster, unit] = seg;
  const where = STATES[state] ?? "Nigeria";
  return `${where} · district ${district} · cluster ${cluster} · unit ${unit}`;
}

export default function GeoPage() {
  const [q, setQ] = useState("");
  const [places, setPlaces] = useState<GeoPlace[]>([]);
  const [picked, setPicked] = useState<GeoPlace | null>(null);
  const [units, setUnits] = useState<GeoUnit[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [code, setCode] = useState("");
  const [lookup, setLookup] = useState<{ ok: boolean; msg: string } | null>(null);
  const [mapFailed, setMapFailed] = useState(false);
  const [mapNote, setMapNote] = useState<string | null>(null);

  const mapRef = useRef<HTMLDivElement>(null);
  const cardRef = useRef<HTMLDivElement>(null);
  const mapObj = useRef<any>(null);
  const markerRef = useRef<any>(null);
  const circleRef = useRef<any>(null);

  useEffect(() => {
    let alive = true;
    (async () => {
      try {
        await loadGmaps();
        const home = await homePosition();
        if (!alive || !mapRef.current || mapObj.current) return;
        const g = window.google.maps;
        const map = new g.Map(mapRef.current, {
          center: { lat: home.lat, lng: home.lng },
          zoom: home.own ? 15 : 14,
          disableDefaultUI: true,
          zoomControl: true,
          zoomControlOptions: { position: g.ControlPosition.RIGHT_CENTER },
          clickableIcons: false,
        });
        mapObj.current = map;
        map.addListener("click", (e: any) =>
          explore({
            label: "Dropped pin",
            lat: e.latLng.lat(),
            lng: e.latLng.lng(),
          })
        );
        if (!home.own)
          setMapNote(
            home.abroad
              ? "Coverage is Nigeria-only for now. Showing National Theatre, Lagos."
              : "Location off. Showing National Theatre, Lagos."
          );
        explore(home).catch(() => {});
      } catch {
        if (alive) setMapFailed(true);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  async function search(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setUnits(null);
    setPicked(null);
    try {
      const r = await fetch(`${API_URL}/v1/geo/search?q=${encodeURIComponent(q)}`);
      const d = await r.json();
      setPlaces(d.results ?? []);
    } finally {
      setBusy(false);
    }
  }

  async function explore(p: GeoPlace) {
    setPicked(p);
    setPlaces([]);
    setBusy(true);
    if (p.label === "Dropped pin" || p.label === "Your location") {
      fetch(`${API_URL}/v1/geo/reverse?lat=${p.lat}&lng=${p.lng}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d?.label) setPicked({ ...p, label: d.label });
        })
        .catch(() => {});
    }
    mapObj.current?.setCenter({ lat: p.lat, lng: p.lng });
    mapObj.current?.setZoom(15);
    if (window.google) {
      const g = window.google.maps;
      markerRef.current?.setMap(null);
      circleRef.current?.setMap(null);
      markerRef.current = new g.Marker({
        position: { lat: p.lat, lng: p.lng },
        map: mapObj.current,
        label: { text: "★", color: "#00c46a", fontSize: "26px" },
        icon: { path: g.SymbolPath.CIRCLE, scale: 0 },
      });
      // NIPOST's public gateway returns unit codes + distances but no geometry,
      // so coverage is drawn as the search circle — the list carries the codes.
      circleRef.current = new g.Circle({
        center: { lat: p.lat, lng: p.lng },
        radius: RADIUS_M,
        strokeColor: "#00c46a",
        strokeWeight: 2,
        fillColor: "#00c46a",
        fillOpacity: 0.07,
        map: mapObj.current,
      });
    }
    try {
      const r = await fetch(
        `${API_URL}/v1/geo/nearby?lat=${p.lat}&lng=${p.lng}&radius=${RADIUS_M}`
      );
      const d = await r.json();
      setUnits(d.units ?? []);
    } finally {
      setBusy(false);
    }
  }

  async function lookupCode(e: React.FormEvent) {
    e.preventDefault();
    runLookup(code.trim());
  }

  async function runLookup(c: string) {
    if (!c) return;
    const r = await fetch(
      `${API_URL}/v1/geo/lookup/${encodeURIComponent(c)}`
    );
    const d = await r.json();
    setLookup(
      r.ok
        ? { ok: true, msg: d.message }
        : { ok: false, msg: d.detail ?? "Not a known code." }
    );
  }

  function inspectUnit(postcode: string) {
    setCode(postcode);
    runLookup(postcode);
    cardRef.current?.scrollIntoView({ behavior: "smooth", block: "center" });
  }

  return (
    <div className="page">
      <SiteNav />
      <section className="tool band band-light">
        <p className="eyebrow">Explorer</p>
        <h1 className="tool-title">
          Which buildings already <em>have a postcode</em>?
        </h1>
        <p className="sub">
          Search a place or click anywhere on the map and see the buildings
          NIPOST has already assigned postcodes to, and what a code points at.
        </p>

        <div className="geo-map-wrap">
          <div ref={mapRef} className="geo-map">
            {mapFailed && (
              <p className="geo-map-fallback muted">
                Map couldn't load. Search a place above instead.
              </p>
            )}
          </div>
          <div className="geo-overlay">
            <form className="watch-form geo-search" onSubmit={search}>
              <input
                value={q}
                onChange={(e) => setQ(e.target.value)}
                placeholder="Search a place, e.g. Eko Hotel, Victoria Island"
                required
              />
              <button className="btn-primary" disabled={busy}>
                {busy ? "…" : "Go"}
              </button>
            </form>
            {mapNote && <span className="geo-hint">{mapNote}</span>}

            {places.length > 0 && (
              <ul className="suggest-list static">
                {places.map((p, i) => (
                  <li key={i} onClick={() => explore(p)}>
                    <span className="s-label">{p.label}</span>
                    <span className="s-sec">
                      {p.lat.toFixed(4)}, {p.lng.toFixed(4)}
                    </span>
                  </li>
                ))}
              </ul>
            )}

            {picked && units && (
              <div className="geo-result-float">
                <p className="muted">
                  Buildings with postcodes within 1 km of{" "}
                  <strong>{picked.label.split(",")[0]}</strong>:{" "}
                  {units.length === 0
                    ? "none yet"
                    : `${units.length} found`}
                </p>
                <ul className="geo-units">
                  {units.map((u, i) => (
                    <li
                      key={u.postcode}
                      className="geo-unit"
                      onClick={() => inspectUnit(u.postcode)}
                      title="Look this code up"
                    >
                      <span className="geo-unit-top">
                        <code className="geo-code">
                          {u.postcode_display ?? u.postcode}
                        </code>
                        {i === 0 && <span className="geo-near">nearest</span>}
                        <span className="geo-dist">
                          {u.distance_m != null ? `${Math.round(u.distance_m)} m` : ""}
                        </span>
                      </span>
                      {describeUnit(u.postcode) && (
                        <span className="geo-decode">
                          {describeUnit(u.postcode)}
                        </span>
                      )}
                    </li>
                  ))}
                </ul>
                <button className="geo-clear" onClick={() => { setPicked(null); setUnits(null); markerRef.current?.setMap(null); circleRef.current?.setMap(null); }}>
                  Clear
                </button>
              </div>
            )}
          </div>
        </div>

        <div className="tool-card" ref={cardRef}>
          <h3 className="geo-sub">Check a code</h3>
          <form className="watch-form" onSubmit={lookupCode}>
            <input
              value={code}
              onChange={(e) => setCode(e.target.value)}
              placeholder="LA-08-A13-CN-04 or an old 6-digit zip"
              required
            />
            <button className="btn-primary">Look up</button>
          </form>
          {lookup && (
            <p className={lookup.ok ? "watch-done" : "gs-err"}>{lookup.msg}</p>
          )}
          {lookup?.ok && <CodeAnatomy code={code} />}
        </div>

        <p className="tool-foot muted">
          Powered by <code>GET /v1/geo/search</code>, <code>/nearby</code> and{" "}
          <code>/lookup</code>. These are the same calls you get on your own key.
        </p>
      </section>
      <SiteFooter />
    </div>
  );
}
