export interface Coordinates {
  lat: number;
  lng: number;
}

export interface ResolveResult {
  resolution_id: string;
  status: "resolved" | "needs_pin" | "pending" | "failed";
  postcode: string | null;
  postcode_display: string | null;
  coordinates: Coordinates | null;
  confidence: number | null;
  match_method: string;
  matched_label: string | null;
  nearest_coded_m: number | null;
  legacy_postcode: string | null;
  legacy_locality: string | null;
  message: string | null;
}

export interface Suggestion {
  id: string;
  label: string;
  secondary: string;
  source: string;
}

export interface NearbyUnit {
  postcode: string;
  postcode_display: string | null;
  distance_m: number | null;
  lat: number | null;
  lng: number | null;
}

export class AdiresiClient {
  constructor(
    private apiUrl: string,
    private apiKey: string,
  ) {}

  async resolve(input: {
    text?: string;
    mapsLink?: string;
    placeId?: string;
    coordinates?: Coordinates;
    sessionToken?: string;
  }): Promise<ResolveResult> {
    const resp = await fetch(`${this.apiUrl}/v1/resolve`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": this.apiKey },
      body: JSON.stringify({
        text: input.text,
        maps_link: input.mapsLink,
        place_id: input.placeId,
        coordinates: input.coordinates,
        session_token: input.sessionToken,
      }),
    });
    if (!resp.ok) throw new Error(`Resolve failed: HTTP ${resp.status}`);
    return resp.json();
  }

  async suggest(q: string, session?: string): Promise<Suggestion[]> {
    const params = new URLSearchParams({ q });
    if (session) params.set("session", session);
    const resp = await fetch(`${this.apiUrl}/v1/suggest?${params}`, {
      headers: { "X-API-Key": this.apiKey },
    });
    if (!resp.ok) return [];
    const data = (await resp.json()) as { suggestions: Suggestion[] };
    return data.suggestions;
  }

  async nearby(c: Coordinates, radius = 500): Promise<NearbyUnit[]> {
    const resp = await fetch(
      `${this.apiUrl}/v1/geo/nearby?lat=${c.lat}&lng=${c.lng}&radius=${radius}`,
      { headers: { "X-API-Key": this.apiKey } },
    );
    if (!resp.ok) return [];
    const data = (await resp.json()) as { units?: NearbyUnit[] };
    return data.units ?? [];
  }

  async watch(coords: Coordinates, contact: string): Promise<{ status: string; postcode?: string | null; postcode_display?: string | null }> {
    const resp = await fetch(`${this.apiUrl}/v1/watch`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": this.apiKey },
      body: JSON.stringify({ coordinates: coords, contact }),
    });
    if (!resp.ok) throw new Error(`Watch failed: HTTP ${resp.status}`);
    return resp.json();
  }
}
