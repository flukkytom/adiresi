import L from "leaflet";
import leafletCss from "leaflet/dist/leaflet.css?inline";
import { AdiresiClient, type Coordinates, type ResolveResult } from "./client";
import css from "./styles.css?inline";

export interface WidgetOptions {
  apiUrl: string;
  apiKey: string;
  center?: Coordinates;
  onResolved?: (result: ResolveResult) => void;
  onError?: (err: Error) => void;
}

const DEFAULT_CENTER: Coordinates = { lat: 6.5244, lng: 3.3792 }; // Lagos
const DEBOUNCE_MS = 250;

export function mount(
  el: HTMLElement,
  opts: WidgetOptions,
): { destroy(): void; setValue(v: string): void } {
  const client = new AdiresiClient(opts.apiUrl, opts.apiKey);
  const root = el.attachShadow({ mode: "open" });

  const fontLink = document.createElement("link");
  fontLink.rel = "stylesheet";
  fontLink.href =
    "https://fonts.googleapis.com/css2?family=Sora:wght@400;500;600;700&display=swap";
  root.appendChild(fontLink);

  const style = document.createElement("style");
  style.textContent = css;
  root.appendChild(style);

  const container = document.createElement("div");
  container.className = "adr";
  root.appendChild(container);

  container.innerHTML = `
    <div class="adr-step adr-step-input">
      <div class="adr-field">
        <input class="adr-input" type="text" autocomplete="off"
          placeholder="Type your address — street, landmark, area…" />
        <ul class="adr-suggestions" hidden></ul>
      </div>
      <div class="adr-step adr-step-map" hidden>
        <p class="adr-hint">Tap the map on the exact building, then confirm.</p>
        <p class="adr-hint adr-hint-coded" hidden></p>
        <button class="adr-gps" type="button">Use my current location</button>
        <div class="adr-map"></div>
        <button class="adr-btn adr-confirm">Confirm this building</button>
      </div>
      <div class="adr-result" hidden></div>
      <div class="adr-status" role="status"></div>
    </div>
  `;

  const input = container.querySelector<HTMLInputElement>(".adr-input")!;
  const list = container.querySelector<HTMLUListElement>(".adr-suggestions")!;
  const mapStep = container.querySelector<HTMLElement>(".adr-step-map")!;
  const mapEl = container.querySelector<HTMLElement>(".adr-map")!;
  const gpsBtn = container.querySelector<HTMLButtonElement>(".adr-gps")!;
  const codedHint = container.querySelector<HTMLElement>(".adr-hint-coded")!;
  const confirmBtn = container.querySelector<HTMLButtonElement>(".adr-confirm")!;
  const resultEl = container.querySelector<HTMLElement>(".adr-result")!;
  const statusEl = container.querySelector<HTMLElement>(".adr-status")!;

  let marker: L.Marker | null = null;
  let map: L.Map | null = null;
  let codedLayer: L.LayerGroup | null = null;
  let suggestions: { id: string; label: string; secondary: string }[] = [];
  let activeIndex = -1;
  let debounceTimer: ReturnType<typeof setTimeout> | null = null;
  let searchSeq = 0;
  // Places autocomplete session — one billed session per typing run.
  let placeSession =
    typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : null;

  const setStatus = (msg: string) => (statusEl.textContent = msg);
  const fail = (err: unknown) => {
    setStatus("Something went wrong — please try again.");
    opts.onError?.(err instanceof Error ? err : new Error(String(err)));
  };

  function hideSuggestions() {
    list.hidden = true;
    activeIndex = -1;
  }

  function renderSuggestions() {
    list.innerHTML = suggestions
      .map(
        (s, i) => `<li data-i="${i}" class="${i === activeIndex ? "active" : ""}">
          <span class="adr-sug-main">${s.label}</span>
          <span class="adr-sug-sub">${s.secondary}</span>
        </li>`,
      )
      .join("");
    list.hidden = suggestions.length === 0;
    list.querySelectorAll("li").forEach((li) =>
      li.addEventListener("mousedown", (e) => {
        e.preventDefault(); // keep input focus
        pick(Number(li.dataset.i));
      }),
    );
  }

  function pick(i: number) {
    const s = suggestions[i];
    if (!s) return;
    input.value = s.secondary ? `${s.label}, ${s.secondary}` : s.label;
    hideSuggestions();
    void runResolve({ placeId: s.id });
  }

  input.addEventListener("input", () => {
    if (debounceTimer) clearTimeout(debounceTimer);
    const q = input.value.trim();
    if (q.length < 3) return hideSuggestions();
    debounceTimer = setTimeout(async () => {
      const seq = ++searchSeq;
      try {
        const items = await client.suggest(q, placeSession ?? undefined);
        if (seq !== searchSeq) return; // stale
        suggestions = items;
        activeIndex = -1;
        renderSuggestions();
      } catch {
        /* suggestions are best-effort */
      }
    }, DEBOUNCE_MS);
  });

  input.addEventListener("keydown", (e) => {
    if (list.hidden) {
      if (e.key === "Enter") {
        const text = input.value.trim();
        if (text) {
          resultEl.hidden = true;
          void runResolve({ text });
        }
      }
      return;
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      activeIndex = Math.min(activeIndex + 1, suggestions.length - 1);
      renderSuggestions();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      activeIndex = Math.max(activeIndex - 1, -1);
      renderSuggestions();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (activeIndex >= 0) pick(activeIndex);
      else {
        hideSuggestions();
        const text = input.value.trim();
        if (text) void runResolve({ text });
      }
    } else if (e.key === "Escape") {
      hideSuggestions();
    }
  });

  input.addEventListener("blur", () => setTimeout(hideSuggestions, 150));

  const fmtDist = (m: number) =>
    m >= 1000 ? `${(m / 1000).toFixed(1)}km` : `${Math.round(m)}m`;

  function showResult(r: ResolveResult) {
    resultEl.hidden = false;
    if (r.postcode) {
      resultEl.innerHTML = `
        <span class="adr-result-label">Your building postcode</span>
        <span class="adr-code">${r.postcode_display ?? r.postcode}</span>
        ${r.matched_label ? `<span class="adr-meta">${r.matched_label}</span>` : ""}
        ${r.legacy_postcode ? `<span class="adr-meta">Old 6-digit code for this area: ${r.legacy_postcode}${r.legacy_locality ? ` (${r.legacy_locality})` : ""}</span>` : ""}`;
    } else if (r.status === "pending") {
      const placed = r.matched_label ? `We placed this near ${r.matched_label}. ` : "";
      const gap =
        r.nearest_coded_m != null
          ? `Nearest coded building is ${fmtDist(r.nearest_coded_m)} away.`
          : "No coded buildings within 2km yet.";
      resultEl.innerHTML = `
        <span class="adr-pending">No postcode on record for this building yet.</span>
        <span class="adr-meta">${placed}${gap}</span>
        ${
          r.coordinates
            ? `<form class="adr-watch">
                <input class="adr-watch-input" type="email" inputmode="email"
                  placeholder="Email e.g. you@example.com" required />
                <button class="adr-watch-btn" type="submit">Email me the code</button>
              </form>`
            : ""
        }`;
      const form = resultEl.querySelector<HTMLFormElement>(".adr-watch");
      const watchInput = resultEl.querySelector<HTMLInputElement>(".adr-watch-input");
      form?.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (!r.coordinates || !watchInput) return;
        const btn = form.querySelector<HTMLButtonElement>(".adr-watch-btn")!;
        btn.disabled = true;
        btn.textContent = "Saving…";
        try {
          const w = await client.watch(r.coordinates, watchInput.value.trim());
          resultEl.innerHTML =
            w.status === "resolved" && w.postcode
              ? `<span class="adr-result-label">Your building postcode</span>
                 <span class="adr-code">${w.postcode_display ?? w.postcode}</span>`
              : `<span class="adr-pending">Done — we're watching it. If a code is assigned, you'll get an email.</span>`;
        } catch {
          btn.disabled = false;
          btn.textContent = "Email me the code";
          setStatus("Couldn't save that email — try again.");
        }
      });
    }
    opts.onResolved?.(r);
  }

  function placePin(ll: Coordinates) {
    if (!map) return;
    if (!marker) {
      marker = L.marker([ll.lat, ll.lng], { draggable: true }).addTo(map);
    } else {
      marker.setLatLng(ll);
    }
    confirmBtn.disabled = false;
  }

  // Coded buildings around the map centre — tapping one is a user saying
  // "that's my building", which resolves at its position and hands back its
  // official code.
  async function drawCoded(center: Coordinates) {
    codedLayer?.clearLayers();
    codedLayer = codedLayer ?? L.layerGroup().addTo(map!);
    codedHint.hidden = true;
    let shown = 0;
    try {
      const units = await client.nearby(center, 500);
      for (const u of units) {
        if (u.lat == null || u.lng == null || !map) continue;
        L.circleMarker([u.lat, u.lng], {
          radius: 8,
          color: "#0f2118",
          weight: 2,
          fillColor: "#00c46a",
          fillOpacity: 0.95,
        })
          .addTo(codedLayer!)
          .bindTooltip(
            `${u.postcode_display ?? u.postcode}. Tap if this is your building.`,
            { direction: "top" },
          )
          .on("click", () => {
            mapStep.hidden = true;
            void runResolve({ coordinates: { lat: u.lat!, lng: u.lng! } });
          });
        shown++;
      }
    } catch {
      /* coded overlay is best-effort — the pin flow still works */
    }
    if (shown > 0) {
      codedHint.textContent =
        "Green dots are buildings that already have a postcode. Tap yours if it is coded.";
      codedHint.hidden = false;
    }
  }

  async function showPinMap(center?: Coordinates, coarse = false) {
    mapStep.hidden = false;
    style.textContent = `${css}\n${leafletCss}`;
    if (!map) {
      map = L.map(mapEl).setView(
        [center?.lat ?? DEFAULT_CENTER.lat, center?.lng ?? DEFAULT_CENTER.lng],
        coarse ? 14 : center ? 17 : 13,
      );
      L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
        attribution: "&copy; OpenStreetMap contributors",
        maxZoom: 19,
      }).addTo(map);
      // A pin asserts "it's here" — we never pre-drop one. The user places it
      // with a tap or the GPS button, so a coarse area guess can't masquerade
      // as a building.
      map.on("click", (e) => placePin({ lat: e.latlng.lat, lng: e.latlng.lng }));
      confirmBtn.disabled = true;
    } else if (center) {
      map.setView([center.lat, center.lng], coarse ? 14 : 17);
    }
    void drawCoded({
      lat: center?.lat ?? DEFAULT_CENTER.lat,
      lng: center?.lng ?? DEFAULT_CENTER.lng,
    });
  }

  gpsBtn.addEventListener("click", () => {
    navigator.geolocation?.getCurrentPosition(
      (pos) => {
        const ll = { lat: pos.coords.latitude, lng: pos.coords.longitude };
        placePin(ll);
        map?.setView([ll.lat, ll.lng], 19);
      },
      () => setStatus("Couldn't get your location — tap the map instead."),
      { enableHighAccuracy: true, timeout: 15000 },
    );
  });

  async function runResolve(payload: Parameters<AdiresiClient["resolve"]>[0]) {
    // a resolve ends the autocomplete session — start a fresh one
    placeSession =
      typeof crypto !== "undefined" && crypto.randomUUID ? crypto.randomUUID() : null;
    setStatus("Resolving…");
    try {
      const r = await client.resolve(payload);
      setStatus(r.message ?? "");
      if (r.status === "needs_pin") {
        // coordinates + a matched label means the input only geocoded to an
        // area, not a building — show the area, don't assert a point.
        await showPinMap(
          r.coordinates ?? undefined,
          !!(r.coordinates && r.matched_label),
        );
      } else {
        showResult(r);
      }
      return r;
    } catch (err) {
      fail(err);
      return null;
    }
  }

  confirmBtn.addEventListener("click", () => {
    if (!marker) return;
    const { lat, lng } = marker.getLatLng();
    mapStep.hidden = true;
    void runResolve({ coordinates: { lat, lng } });
  });

  return {
    destroy: () => root.replaceChildren(),
    setValue: (v: string) => {
      input.value = v;
      input.focus();
      input.dispatchEvent(new Event("input", { bubbles: true }));
    },
  };
}

// Auto-mount: <div data-adiresi data-api-url="…" data-api-key="…"></div>
function autoMount() {
  document.querySelectorAll<HTMLElement>("[data-adiresi]").forEach((el) => {
    if (el.shadowRoot) return;
    mount(el, {
      apiUrl: el.dataset.apiUrl ?? "",
      apiKey: el.dataset.apiKey ?? "",
    });
  });
}

if (typeof window !== "undefined") {
  (window as unknown as Record<string, unknown>).Adiresi = { mount };
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", autoMount);
  } else {
    autoMount();
  }
}
