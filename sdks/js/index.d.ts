declare module "adiresi" {
  export class AdiresiError extends Error {
    status: number;
    detail: unknown;
  }

  export interface LatLng {
    lat: number;
    lng: number;
  }

  export interface ResolveRequest {
    text?: string;
    place_id?: string;
    maps_link?: string;
    coordinates?: LatLng;
    session_token?: string;
  }

  export interface CaptureRequest {
    customer_ref?: string;
    send_via?: "sms" | "link";
    phone?: string;
  }

  export interface GeofenceRequest {
    name: string;
    lat: number;
    lng: number;
    radius_m: number;
  }

  export interface PingRequest {
    asset_id: string;
    lat: number;
    lng: number;
  }

  export type TravelMode =
    | "driving"
    | "two_wheeler"
    | "walking"
    | "bicycling"
    | "transit";

  export class Adiresi {
    constructor(apiKey: string, options?: { baseUrl?: string });
    resolve(req?: ResolveRequest): Promise<any>;
    suggest(q: string): Promise<any>;
    createCapture(req?: CaptureRequest): Promise<any>;
    vaultLookup(handle: string): Promise<any>;
    distance(
      from: string | [number, number],
      to: string | [number, number],
      mode?: TravelMode
    ): Promise<any>;
    nearby(lat: number, lng: number, radius?: number): Promise<any>;
    geoLookup(code: string): Promise<any>;
    geofences(): Promise<any[]>;
    createGeofence(req: GeofenceRequest): Promise<any>;
    deleteGeofence(id: string): Promise<void>;
    ping(req: PingRequest): Promise<any>;
    validatePhone(number: string): Promise<any>;
    validateEmail(address: string): Promise<any>;
    cleanse(addresses: string[]): Promise<any>;
    cleanseStatus(jobId: string): Promise<any>;
    webhooks(): Promise<any[]>;
    createWebhook(req: { url: string; events?: string[] }): Promise<any>;
    deleteWebhook(id: string): Promise<void>;
  }

  export default Adiresi;
}
