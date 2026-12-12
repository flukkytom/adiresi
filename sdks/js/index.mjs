const DEFAULT_BASE_URL = "https://api.adiresi.com.ng";

export class AdiresiError extends Error {
  constructor(status, detail) {
    super(`HTTP ${status}: ${typeof detail === "string" ? detail : JSON.stringify(detail)}`);
    this.status = status;
    this.detail = detail;
  }
}

const latlng = (v) => (Array.isArray(v) ? v.join(",") : v);

/**
 * Adiresi API client — Nigerian address resolution, NIPOST postcodes,
 * geofencing and validation. Node 18+ or browsers (global fetch).
 */
export class Adiresi {
  constructor(apiKey, { baseUrl = DEFAULT_BASE_URL } = {}) {
    this.baseUrl = baseUrl.replace(/\/$/, "");
    this.headers = { "X-API-Key": apiKey };
  }

  async _req(method, path, { params, body } = {}) {
    const url = new URL(this.baseUrl + path);
    for (const [k, v] of Object.entries(params ?? {}))
      if (v != null) url.searchParams.set(k, v);
    const r = await fetch(url, {
      method,
      headers: body
        ? { ...this.headers, "Content-Type": "application/json" }
        : this.headers,
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = r.status === 204 ? null : await r.json().catch(() => null);
    if (!r.ok) throw new AdiresiError(r.status, data?.detail ?? r.statusText);
    return data;
  }

  // Resolve free text, a Maps link, a place_id or a pin into a postcode.
  resolve({ text, place_id, maps_link, coordinates, session_token } = {}) {
    const body = Object.fromEntries(
      Object.entries({ text, place_id, maps_link, session_token, coordinates }).filter(
        ([, v]) => v != null
      )
    );
    return this._req("POST", "/v1/resolve", { body });
  }

  suggest(q) {
    return this._req("GET", "/v1/suggest", { params: { q } });
  }

  createCapture({ customer_ref, send_via, phone } = {}) {
    const body = Object.fromEntries(
      Object.entries({ customer_ref, send_via, phone }).filter(([, v]) => v != null)
    );
    return this._req("POST", "/v1/capture", { body });
  }

  vaultLookup(handle) {
    return this._req("GET", "/v1/vault/lookup", { params: { handle } });
  }

  // from/to accept "lat,lng" or [lat, lng]; mode: driving | two_wheeler |
  // walking | bicycling | transit
  distance(from, to, mode = "driving") {
    return this._req("GET", "/v1/geo/distance", {
      params: { from: latlng(from), to: latlng(to), mode },
    });
  }

  nearby(lat, lng, radius = 500) {
    return this._req("GET", "/v1/geo/nearby", { params: { lat, lng, radius } });
  }

  geoLookup(code) {
    return this._req("GET", `/v1/geo/lookup/${encodeURIComponent(code)}`);
  }

  geofences() {
    return this._req("GET", "/v1/geofences");
  }

  createGeofence({ name, lat, lng, radius_m }) {
    return this._req("POST", "/v1/geofences", { body: { name, lat, lng, radius_m } });
  }

  deleteGeofence(id) {
    return this._req("DELETE", `/v1/geofences/${id}`);
  }

  ping({ asset_id, lat, lng }) {
    return this._req("POST", "/v1/geofences/ping", { body: { asset_id, lat, lng } });
  }

  validatePhone(number) {
    return this._req("GET", "/v1/validate/phone", { params: { number } });
  }

  validateEmail(address) {
    return this._req("GET", "/v1/validate/email", { params: { address } });
  }

  cleanse(addresses) {
    return this._req("POST", "/v1/cleanse", { body: { addresses } });
  }

  cleanseStatus(jobId) {
    return this._req("GET", `/v1/cleanse/${jobId}`);
  }

  webhooks() {
    return this._req("GET", "/v1/webhooks");
  }

  createWebhook({ url, events = [] }) {
    return this._req("POST", "/v1/webhooks", { body: { url, events } });
  }

  deleteWebhook(id) {
    return this._req("DELETE", `/v1/webhooks/${id}`);
  }
}

export default Adiresi;
