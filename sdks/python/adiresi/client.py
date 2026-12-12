"""Adiresi API client — Nigerian address resolution, postcodes and delivery
infrastructure. One dependency: httpx."""

from __future__ import annotations

from typing import Any

import httpx

DEFAULT_BASE_URL = "https://api.adiresi.com.ng"


class AdiresiError(Exception):
    def __init__(self, status: int, detail: Any):
        self.status = status
        self.detail = detail
        super().__init__(f"HTTP {status}: {detail}")


def _latlng(v: str | tuple[float, float]) -> str:
    return f"{v[0]},{v[1]}" if isinstance(v, tuple) else v


class Adiresi:
    def __init__(
        self,
        api_key: str,
        base_url: str = DEFAULT_BASE_URL,
        timeout: float = 15.0,
        client: httpx.Client | None = None,
    ):
        if client is None:
            client = httpx.Client(base_url=base_url.rstrip("/"), timeout=timeout)
        client.headers["X-API-Key"] = api_key
        self._h = client

    def close(self) -> None:
        self._h.close()

    def __enter__(self) -> "Adiresi":
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # -- internals -------------------------------------------------------

    def _get(self, path: str, **params) -> dict:
        r = self._h.get(path, params={k: v for k, v in params.items() if v is not None})
        if r.status_code >= 400:
            raise AdiresiError(r.status_code, r.json().get("detail", r.text))
        return r.json()

    def _post(self, path: str, body: dict) -> dict:
        r = self._h.post(path, json=body)
        if r.status_code >= 400:
            raise AdiresiError(r.status_code, r.json().get("detail", r.text))
        return r.json()

    def _delete(self, path: str) -> None:
        r = self._h.delete(path)
        if r.status_code >= 400:
            raise AdiresiError(r.status_code, r.json().get("detail", r.text))

    # -- resolve & suggest ------------------------------------------------

    def resolve(
        self,
        text: str | None = None,
        *,
        place_id: str | None = None,
        maps_link: str | None = None,
        coordinates: tuple[float, float] | None = None,
        session_token: str | None = None,
    ) -> dict:
        body = {
            k: v
            for k, v in {
                "text": text,
                "place_id": place_id,
                "maps_link": maps_link,
                "session_token": session_token,
                "coordinates": (
                    {"lat": coordinates[0], "lng": coordinates[1]}
                    if coordinates
                    else None
                ),
            }.items()
            if v is not None
        }
        return self._post("/v1/resolve", body)

    def suggest(self, q: str) -> dict:
        return self._get("/v1/suggest", q=q)

    # -- capture ----------------------------------------------------------

    def create_capture(
        self,
        *,
        customer_ref: str | None = None,
        send_via: str | None = None,
        phone: str | None = None,
    ) -> dict:
        body = {
            k: v
            for k, v in {
                "customer_ref": customer_ref,
                "send_via": send_via,
                "phone": phone,
            }.items()
            if v is not None
        }
        return self._post("/v1/capture", body)

    # -- vault ------------------------------------------------------------

    def vault_lookup(self, handle: str) -> dict:
        return self._get("/v1/vault/lookup", handle=handle)

    # -- distance & geo ---------------------------------------------------

    def distance(
        self,
        from_: str | tuple[float, float],
        to: str | tuple[float, float],
        mode: str = "driving",
    ) -> dict:
        return self._get(
            "/v1/geo/distance", **{"from": _latlng(from_), "to": _latlng(to), "mode": mode}
        )

    def nearby(self, lat: float, lng: float, radius: int = 500) -> dict:
        return self._get("/v1/geo/nearby", lat=lat, lng=lng, radius=radius)

    def geo_lookup(self, code: str) -> dict:
        return self._get(f"/v1/geo/lookup/{code}")

    # -- geofences --------------------------------------------------------

    def geofences(self) -> list[dict]:
        return self._get("/v1/geofences")

    def create_geofence(self, name: str, lat: float, lng: float, radius_m: int) -> dict:
        return self._post(
            "/v1/geofences", {"name": name, "lat": lat, "lng": lng, "radius_m": radius_m}
        )

    def delete_geofence(self, fence_id: str) -> None:
        self._delete(f"/v1/geofences/{fence_id}")

    def ping(self, asset_id: str, lat: float, lng: float) -> dict:
        return self._post(
            "/v1/geofences/ping", {"asset_id": asset_id, "lat": lat, "lng": lng}
        )

    # -- validation -------------------------------------------------------

    def validate_phone(self, number: str) -> dict:
        return self._get("/v1/validate/phone", number=number)

    def validate_email(self, address: str) -> dict:
        return self._get("/v1/validate/email", address=address)

    # -- cleanse ------------------------------------------------------------

    def cleanse(self, addresses: list[str]) -> dict:
        return self._post("/v1/cleanse", {"addresses": addresses})

    def cleanse_status(self, job_id: str) -> dict:
        return self._get(f"/v1/cleanse/{job_id}")

    # -- webhooks -----------------------------------------------------------

    def webhooks(self) -> list[dict]:
        return self._get("/v1/webhooks")

    def create_webhook(self, url: str, events: list[str] | None = None) -> dict:
        return self._post("/v1/webhooks", {"url": url, "events": events or []})

    def delete_webhook(self, endpoint_id: str) -> None:
        self._delete(f"/v1/webhooks/{endpoint_id}")
