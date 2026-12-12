const GMAPS_KEY = import.meta.env.VITE_GOOGLE_MAPS_KEY ?? "";

declare global {
  interface Window {
    google?: any;
  }
}

let gmapsPromise: Promise<void> | null = null;
export function loadGmaps(): Promise<void> {
  if (!gmapsPromise) {
    // v=weekly ships the full library: google.maps.Map exists as soon as the
    // script's load event fires — no async-module handshake to race.
    gmapsPromise = new Promise<void>((resolve, reject) => {
      const s = document.createElement("script");
      s.src = `https://maps.googleapis.com/maps/api/js?key=${GMAPS_KEY}&v=weekly`;
      s.async = true;
      s.onload = () => resolve();
      s.onerror = () => reject(new Error("Google Maps failed to load"));
      document.head.appendChild(s);
    });
    gmapsPromise.catch(() => {
      gmapsPromise = null;
    });
  }
  return gmapsPromise;
}
