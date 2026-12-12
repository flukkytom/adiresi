import { useEffect, useRef, useState } from "react";
import L from "leaflet";

interface Session {
  token: string;
  status: string;
  postcode: string | null;
  coordinates: { lat: number; lng: number } | null;
}

// Empty in dev — the vite proxy forwards /v1 to localhost:8000.
// Set VITE_API_URL when the API lives on another origin.
const API_URL = import.meta.env.VITE_API_URL ?? "";

const DEFAULT_CENTER: [number, number] = [6.5244, 3.3792]; // Lagos

const Brand = (
  <header className="cap-brand">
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
    <span>Àdírẹ́sì</span>
    <span className="cap-beta">beta</span>
  </header>
);

function tokenFromPath(): string | null {
  const m = window.location.pathname.match(/^\/capture\/([A-Za-z0-9_-]+)/);
  return m ? m[1] : null;
}

export default function App() {
  const token = tokenFromPath();
  const [session, setSession] = useState<Session | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [locating, setLocating] = useState(false);
  const mapRef = useRef<HTMLDivElement>(null);
  const mapObjRef = useRef<L.Map | null>(null);
  const markerRef = useRef<L.Marker | null>(null);

  useEffect(() => {
    if (!token) {
      setError("Invalid capture link.");
      return;
    }
    fetch(`${API_URL}/v1/capture/${token}`)
      .then(async (r) => {
        if (!r.ok) throw new Error(r.status === 410 ? "This link has expired." : "Link not found.");
        return r.json() as Promise<Session>;
      })
      .then(setSession)
      .catch((e) => setError(e.message));
  }, [token]);

  useEffect(() => {
    if (!session || session.status === "confirmed" || !mapRef.current) return;
    const map = L.map(mapRef.current).setView(DEFAULT_CENTER, 15);
    mapObjRef.current = map;
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 19,
    }).addTo(map);
    markerRef.current = L.marker(DEFAULT_CENTER, { draggable: true }).addTo(map);
    map.on("click", (e) => markerRef.current?.setLatLng(e.latlng));
    return () => {
      map.remove();
      mapObjRef.current = null;
    };
  }, [session]);

  function useMyLocation() {
    if (!navigator.geolocation) {
      setError("Location isn't available on this device — drag the pin instead.");
      return;
    }
    setLocating(true);
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setLocating(false);
        const ll = L.latLng(pos.coords.latitude, pos.coords.longitude);
        markerRef.current?.setLatLng(ll);
        mapObjRef.current?.setView(ll, 19);
      },
      () => {
        setLocating(false);
        setError("Couldn't get your location — drag the pin to your building instead.");
      },
      { enableHighAccuracy: true, timeout: 15000 },
    );
  }

  async function confirm() {
    if (!token || !markerRef.current) return;
    setSubmitting(true);
    const { lat, lng } = markerRef.current.getLatLng();
    try {
      const resp = await fetch(`${API_URL}/v1/capture/${token}/confirm`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ coordinates: { lat, lng } }),
      });
      if (!resp.ok) throw new Error("Confirmation failed — please try again.");
      setSession(await resp.json());
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong.");
    } finally {
      setSubmitting(false);
    }
  }

  if (error) return <main className="card">{Brand}<p className="err">{error}</p></main>;
  if (!session) return <main className="card">{Brand}<p>Loading…</p></main>;

  if (session.status === "confirmed") {
    return (
      <main className="card">
        {Brand}
        <h1>Address confirmed</h1>
        {session.postcode ? (
          <>
            <p>Your building postcode is:</p>
            <p className="code">{session.postcode}</p>
          </>
        ) : (
          <p>
            Your exact address is saved and shared — that's enough for the
            business to find you. If NIPOST assigns this building a postcode,
            we'll add it to your record.
          </p>
        )}
      </main>
    );
  }

  return (
    <main className="card">
      {Brand}
      <h1>Confirm your address</h1>
      <p className="hint">
        If you're at the building, use your GPS — otherwise drag the pin or tap the map
        to place it on the exact building.
      </p>
      <button className="gps" onClick={useMyLocation} disabled={locating}>
        {locating ? "Locating…" : "Use my current location"}
      </button>
      <div ref={mapRef} className="map" />
      <button className="cta" onClick={confirm} disabled={submitting}>
        {submitting ? "Confirming…" : "Confirm this building"}
      </button>
    </main>
  );
}
