"""HTTP-level tests — the real FastAPI app against a test Postgres DB.

NIPOST is the seeded mock, SMS records instead of sending, and Google/Anthropic
keys are empty so no external calls are made (geocode-dependent paths stub
`geocode_candidates` directly).
"""

import os
from datetime import UTC, datetime
from typing import ClassVar

import pytest
from sqlalchemy import select

from app.db import SessionLocal
from app.integrations import email as email_integration
from app.integrations import google_maps
from app.integrations import sms as sms_integration
from app.integrations.google_maps import Candidate
from app.integrations.nipost import ReverseResult
from app.models import AddressWatch, Lead, PendingCode, Resolution

VI = {"lat": 6.4281, "lng": 3.4219}  # mock-seeded unit LA-11-W06-TC-10
NOWHERE = {"lat": 9.0765, "lng": 7.3986}  # Abuja — outside every mock radius
VI_POSTCODE = "LA-11-W06-TC-10"


@pytest.fixture
def fake_geocode(monkeypatch):
    """Text input → a Victoria Island geocode candidate, no Google call."""

    async def _fake(query: str, api_key: str | None):
        return [Candidate(lat=VI["lat"], lng=VI["lng"],
                          label="Victoria Island, Lagos", source="geocode")]

    monkeypatch.setattr(google_maps, "geocode_candidates", _fake)


@pytest.fixture
def recording_sms(monkeypatch):
    client = sms_integration.MockSmsClient()
    monkeypatch.setattr(sms_integration, "get_sms", lambda settings=None: client)
    return client


@pytest.fixture
def recording_mailer(monkeypatch):
    mailer = email_integration.MockMailer()
    monkeypatch.setattr(email_integration, "get_mailer", lambda settings=None: mailer)
    return mailer


class TestHealthAndAuth:
    async def test_healthz_reports_mock_nipost(self, client):
        r = await client.get("/healthz")
        assert r.status_code == 200
        assert r.json() == {"status": "ok", "nipost": "mock"}

    async def test_resolve_requires_key(self, client):
        r = await client.post("/v1/resolve", json={"coordinates": VI})
        assert r.status_code == 401

    async def test_resolve_rejects_bad_key(self, client):
        r = await client.post(
            "/v1/resolve",
            json={"coordinates": VI},
            headers={"X-API-Key": "adr_deadbeef"},
        )
        assert r.status_code == 401

    async def test_leads_requires_key(self, client):
        assert (await client.get("/v1/leads")).status_code == 401


class TestResolve:
    async def test_pin_resolves_to_mock_unit(self, client, auth):
        r = await client.post("/v1/resolve", json={"coordinates": VI}, headers=auth)
        assert r.status_code == 200
        body = r.json()
        assert body["status"] == "resolved"
        assert body["postcode"] == VI_POSTCODE
        assert body["postcode_display"] == "LA 11 W06 TC 10"
        assert body["match_method"] == "pin"
        assert body["confidence"] > 0

    async def test_pin_outside_coverage_goes_pending(self, client, auth):
        r = await client.post("/v1/resolve", json={"coordinates": NOWHERE}, headers=auth)
        assert r.status_code == 200
        assert r.json()["status"] == "pending"
        async with SessionLocal() as db:
            pending = (await db.execute(select(PendingCode))).scalars().all()
        assert len(pending) == 1
        assert pending[0].status == "pending"
        assert pending[0].lat == pytest.approx(NOWHERE["lat"])

    async def test_places_session_token_is_not_a_capture_link(self, client, auth):
        """Clients send the Places autocomplete session id as `session_token`;
        it must not be written to the capture-session FK (used to 500)."""
        r = await client.post(
            "/v1/resolve",
            json={"coordinates": VI, "session_token": "3f1c2a2e-7b1e-4b9a-9d3c-1a2b3c4d5e6f"},
            headers=auth,
        )
        assert r.status_code == 200
        assert r.json()["status"] == "resolved"
        async with SessionLocal() as db:
            res = (await db.execute(select(Resolution))).scalar_one()
        assert res.capture_session_id is None

    async def test_pending_reports_nearest_coded_building(self, client, auth):
        # ~500m from the VI seed unit: outside the 250m reverse radius
        # but inside the 2km nearby probe, so a distance is reported.
        near = {"lat": VI["lat"] + 0.0045, "lng": VI["lng"]}
        r = await client.post("/v1/resolve", json={"coordinates": near}, headers=auth)
        body = r.json()
        assert body["status"] == "pending"
        assert body["nearest_coded_m"] == pytest.approx(500, abs=60)
        assert "Nearest coded building" in body["message"]

    async def test_pending_carries_matched_label(
        self, client, auth, fake_geocode, monkeypatch
    ):
        # Geocode to nowhere: pending, but the response must still say where
        # the machine thinks it landed so users can flag a wrong area.
        async def _nowhere(query, api_key):
            return [Candidate(lat=NOWHERE["lat"], lng=NOWHERE["lng"],
                              label="Mafoluku, Oshodi", source="geocode")]

        monkeypatch.setattr(google_maps, "geocode_candidates", _nowhere)
        r = await client.post(
            "/v1/resolve", json={"text": "6 Abayomi Raji St"}, headers=auth
        )
        body = r.json()
        assert body["status"] == "pending"
        assert body["matched_label"] == "Mafoluku, Oshodi"

    async def test_coarse_input_is_asked_for_more_detail(self, client, auth, monkeypatch):
        # "Nigeria" geocodes to the country centroid — a pending watch on a
        # container is meaningless, so it must come back needs_pin instead.
        from app.models import PendingCode

        async def _country(query, api_key):
            return [Candidate(lat=9.081999, lng=8.675277,
                              label="Nigeria", source="geocode",
                              types=["country", "political"])]

        monkeypatch.setattr(google_maps, "geocode_candidates", _country)
        r = await client.post("/v1/resolve", json={"text": "Nigeria"}, headers=auth)
        body = r.json()
        assert body["status"] == "needs_pin"
        assert "add a street" in body["message"]
        async with SessionLocal() as db:
            rows = (await db.execute(select(PendingCode))).scalars().all()
        assert rows == []

    async def test_poi_query_falls_back_to_places(self, client, auth, monkeypatch):
        # "Primary health centre ijegun" is an establishment, not an address —
        # the geocoder can only offer the Ijegun area centroid, so the resolver
        # must try Places before declaring the input too broad.
        async def _coarse(query, api_key):
            return [Candidate(lat=6.5, lng=3.3,
                              label="Ijegun, Lagos 102213", source="geocode",
                              types=["locality", "political"])]

        async def _places(query, api_key):
            return [Candidate(lat=VI["lat"], lng=VI["lng"],
                              label="Primary Health Centre, Ijegun",
                              source="place",
                              types=["health", "point_of_interest", "establishment"])]

        monkeypatch.setattr(google_maps, "geocode_candidates", _coarse)
        monkeypatch.setattr(google_maps, "places_text_search", _places)
        r = await client.post(
            "/v1/resolve",
            json={"text": "primary health center in ijegun"},
            headers=auth,
        )
        body = r.json()
        assert body["status"] == "resolved"
        assert body["postcode"] == VI_POSTCODE
        assert body["match_method"] == "place"
        assert body["matched_label"] == "Primary Health Centre, Ijegun"

    async def test_poi_fallback_keeps_coarse_when_places_empty(
        self, client, auth, monkeypatch
    ):
        # Places finding nothing must still surface the geocoder's area match —
        # needs_pin with the coarse label, never a silent drop.
        async def _coarse(query, api_key):
            return [Candidate(lat=6.5, lng=3.3,
                              label="Ijegun, Lagos", source="geocode",
                              types=["locality", "political"])]

        async def _none(query, api_key):
            return []

        monkeypatch.setattr(google_maps, "geocode_candidates", _coarse)
        monkeypatch.setattr(google_maps, "places_text_search", _none)
        r = await client.post(
            "/v1/resolve", json={"text": "some shed in ijegun"}, headers=auth
        )
        body = r.json()
        assert body["status"] == "needs_pin"
        assert body["matched_label"] == "Ijegun, Lagos"

    async def test_wrong_geocode_falls_back_to_places(self, client, auth, monkeypatch):
        # "Shoprite Ikeja" geocodes confidently to Festival Mall in Festac —
        # building-level but sharing no token with the query. The mismatch must
        # trigger Places, which knows the actual mall.
        async def _wrong(query, api_key):
            return [Candidate(lat=6.46, lng=3.28,
                              label="Festival Mall, Festac Town, Lagos",
                              source="geocode",
                              types=["shopping_mall", "establishment"])]

        async def _places(query, api_key):
            return [Candidate(lat=VI["lat"], lng=VI["lng"],
                              label="Shoprite, Ikeja City Mall",
                              source="place",
                              types=["shopping_mall", "point_of_interest", "establishment"])]

        monkeypatch.setattr(google_maps, "geocode_candidates", _wrong)
        monkeypatch.setattr(google_maps, "places_text_search", _places)
        r = await client.post(
            "/v1/resolve", json={"text": "Shoprite Ikeja"}, headers=auth
        )
        body = r.json()
        assert body["match_method"] == "place"
        assert "Shoprite" in body["matched_label"]

    async def test_pending_dedupes_the_same_point(self, client, auth):
        # The same building pended repeatedly is one demand signal — one watch
        # row, not a pile of duplicates.
        from app.models import PendingCode

        spot = {"lat": NOWHERE["lat"], "lng": NOWHERE["lng"]}
        for _ in range(3):
            r = await client.post(
                "/v1/resolve", json={"coordinates": spot}, headers=auth
            )
            assert r.json()["status"] == "pending"
        async with SessionLocal() as db:
            rows = (await db.execute(select(PendingCode))).scalars().all()
        assert len(rows) == 1

    async def test_text_without_geocoder_needs_pin(self, client, auth):
        r = await client.post(
            "/v1/resolve", json={"text": "12 Allen Avenue, Ikeja"}, headers=auth
        )
        assert r.status_code == 200
        assert r.json()["status"] == "needs_pin"

    async def test_text_resolve_persists_landmarks(
        self, client, auth, fake_geocode, monkeypatch
    ):
        from app.integrations import parser
        from app.models import LandmarkEvent

        async def _fake_parse(text, settings):
            return parser.ParsedAddress(
                query="Victoria Island, Lagos, Nigeria",
                landmarks=[
                    parser.Landmark(
                        name="Mobil", type="fuel_station", relation="opposite"
                    ),
                    parser.Landmark(name="second gate", relation="after"),
                ],
            )

        monkeypatch.setattr(parser, "parse_address", _fake_parse)
        r = await client.post(
            "/v1/resolve",
            json={"text": "opposite Mobil, after the second gate, VI"},
            headers=auth,
        )
        assert r.json()["status"] == "resolved"
        async with SessionLocal() as db:
            rows = (await db.execute(select(LandmarkEvent))).scalars().all()
        assert len(rows) == 2
        assert {row.normalized for row in rows} == {"mobil", "second gate"}
        assert rows[0].lat == pytest.approx(VI["lat"])

    async def test_text_resolve_attaches_legacy_zip(self, client, auth, fake_geocode):
        r = await client.post(
            "/v1/resolve",
            json={"text": "Eko Hotel, Victoria Island"},
            headers=auth,
        )
        body = r.json()
        assert body["status"] == "resolved"
        assert body["postcode"] == VI_POSTCODE
        assert body["matched_label"] == "Victoria Island, Lagos"
        assert body["legacy_postcode"] == "101241"
        assert body["legacy_locality"] == "Victoria Island"

    async def test_maps_link_resolves_offline(self, client, auth):
        r = await client.post(
            "/v1/resolve",
            json={"maps_link": "https://www.google.com/maps/@6.4281,3.4219,17z"},
            headers=auth,
        )
        body = r.json()
        assert body["status"] == "resolved"
        assert body["postcode"] == VI_POSTCODE
        assert body["match_method"] == "place"

    async def test_nipost_outage_returns_failed_not_500(
        self, client, auth, monkeypatch
    ):
        from app.integrations.nipost import NipostError
        from app.routers import resolve as resolve_router

        class DownNipost:
            async def reverse(self, *a, **k):
                raise NipostError(0, "network", "Gateway unreachable")

            async def close(self):
                return None

        monkeypatch.setattr(resolve_router, "get_nipost", lambda s: DownNipost())
        r = await client.post("/v1/resolve", json={"coordinates": VI}, headers=auth)
        assert r.status_code == 200
        assert r.json()["status"] == "failed"
        assert "NIPOST" in r.json()["message"]


class TestSuggest:
    async def test_requires_key(self, client):
        assert (await client.get("/v1/suggest?q=eko")).status_code == 401

    async def test_empty_without_google_key(self, client, auth):
        r = await client.get("/v1/suggest?q=eko", headers=auth)
        assert r.status_code == 200
        assert r.json() == {"suggestions": []}


class TestWatch:
    async def test_already_coded_returns_resolved(self, client):
        r = await client.post(
            "/v1/watch", json={"coordinates": VI, "contact": "+2348012345678"}
        )
        assert r.status_code == 201
        body = r.json()
        assert body["status"] == "resolved"
        assert body["postcode"] == VI_POSTCODE

    async def test_uncoded_creates_watch(self, client):
        r = await client.post(
            "/v1/watch", json={"coordinates": NOWHERE, "contact": "+2348012345678"}
        )
        assert r.status_code == 201
        body = r.json()
        assert body["status"] == "watching"
        assert body["watch_id"]
        async with SessionLocal() as db:
            assert (
                await db.get(AddressWatch, body["watch_id"])
            ).status == "watching"

    async def test_honeypot_fakes_success_but_stores_nothing(self, client):
        r = await client.post(
            "/v1/watch",
            json={
                "coordinates": NOWHERE,
                "contact": "+2348012345678",
                "website": "spam.example",
            },
        )
        assert r.status_code == 201
        assert r.json()["status"] == "watching"
        async with SessionLocal() as db:
            assert (await db.execute(select(AddressWatch))).scalars().all() == []

    async def test_duplicate_watch_same_contact_dedupes(self, client):
        first = (
            await client.post(
                "/v1/watch",
                json={
                    "coordinates": NOWHERE,
                    "contact": "watcher@example.com",
                },
            )
        ).json()
        second = (
            await client.post(
                "/v1/watch",
                json={
                    "coordinates": {"lat": NOWHERE["lat"] + 0.0004, "lng": NOWHERE["lng"]},
                    "contact": "watcher@example.com",
                },
            )
        ).json()
        assert second["status"] == "watching"
        assert second["watch_id"] == first["watch_id"]
        async with SessionLocal() as db:
            assert len((await db.execute(select(AddressWatch))).scalars().all()) == 1


class TestEarlyAccessAndLeads:
    async def test_lead_round_trip(self, client, admin_auth):
        r = await client.post(
            "/v1/early-access",
            json={"email": "Ops@Example.com", "company": "Acme", "use_case": "delivery"},
        )
        assert r.status_code == 201
        leads = (await client.get("/v1/leads", headers=admin_auth)).json()
        assert [lead["email"] for lead in leads] == ["ops@example.com"]
        assert leads[0]["company"] == "Acme"

    async def test_leads_forbidden_for_normal_org(self, client, auth):
        r = await client.get("/v1/leads", headers=auth)
        assert r.status_code == 403

    async def test_honeypot_stores_nothing(self, client, auth):
        r = await client.post(
            "/v1/early-access",
            json={"email": "bot@spam.example", "website": "spam.example"},
        )
        assert r.status_code == 201
        async with SessionLocal() as db:
            assert (await db.execute(select(Lead))).scalars().all() == []

    async def test_invalid_email_rejected(self, client):
        r = await client.post("/v1/early-access", json={"email": "not-an-email"})
        assert r.status_code == 422


class TestCapture:
    async def test_full_confirm_flow(self, client, auth):
        r = await client.post(
            "/v1/capture",
            json={"customer_ref": "order-42", "send_via": "link"},
            headers=auth,
        )
        assert r.status_code == 200
        created = r.json()
        token = created["token"]
        assert created["url"].endswith(f"/capture/{token}")
        assert created["qr_url"].endswith(f"/{token}/qr.png")

        pub = (await client.get(f"/v1/capture/{token}")).json()
        assert pub["status"] == "open"

        conf = await client.post(
            f"/v1/capture/{token}/confirm", json={"coordinates": VI}
        )
        assert conf.status_code == 200
        body = conf.json()
        assert body["status"] == "confirmed"
        assert body["postcode"] == VI_POSTCODE

        # Resolution is linked back to the session
        async with SessionLocal() as db:
            res = (await db.execute(select(Resolution))).scalars().all()
        assert len(res) == 1
        assert res[0].capture_session_id == token
        assert res[0].match_method == "pin_confirm"

        # Vault: the confirmed address is keyed by customer_ref for reuse
        v = await client.get("/v1/vault/lookup", params={"handle": "ORDER-42"}, headers=auth)
        assert v.status_code == 200
        vbody = v.json()
        assert vbody["found"] is True
        assert vbody["postcode"] == VI_POSTCODE
        assert vbody["handle"] == "order-42"

        miss = await client.get("/v1/vault/lookup", params={"handle": "nobody"}, headers=auth)
        assert miss.json()["found"] is False

    async def test_confirm_uncoded_leaves_session_open(self, client, auth):
        created = (
            await client.post("/v1/capture", json={}, headers=auth)
        ).json()
        conf = await client.post(
            f"/v1/capture/{created['token']}/confirm", json={"coordinates": NOWHERE}
        )
        assert conf.status_code == 200
        assert conf.json()["status"] == "open"

    async def test_sms_delivery_requires_phone(self, client, auth):
        r = await client.post("/v1/capture", json={"send_via": "sms"}, headers=auth)
        assert r.status_code == 422

    async def test_sms_failure_degrades_to_link(self, client, auth, monkeypatch):
        class BrokenSms:
            async def send(self, to, msg):
                raise sms_integration.SmsError("SENDER_ID_NOT_APPROVED")

            async def close(self):
                pass

        monkeypatch.setattr(
            sms_integration, "get_sms", lambda settings=None: BrokenSms()
        )
        r = await client.post(
            "/v1/capture",
            json={"send_via": "sms", "phone": "+2348012345678"},
            headers=auth,
        )
        assert r.status_code == 200
        body = r.json()
        assert body["delivery"] == "link"
        assert body["delivery_error"]
        assert body["url"]

    async def test_unknown_token_404s(self, client):
        assert (await client.get("/v1/capture/nope")).status_code == 404

    async def test_qr_png(self, client, auth):
        created = (
            await client.post("/v1/capture", json={}, headers=auth)
        ).json()
        r = await client.get(f"/v1/capture/{created['token']}/qr.png")
        assert r.status_code == 200
        assert r.headers["content-type"] == "image/png"
        assert r.content[:4] == b"\x89PNG"


class TestLegacyZip:
    async def test_known_code(self, client):
        r = await client.get("/v1/legacy-zip/101241")
        assert r.status_code == 200
        body = r.json()
        assert body["locality"] == "Victoria Island"
        assert body["state"] == "Lagos"

    async def test_unknown_code_404s(self, client):
        assert (await client.get("/v1/legacy-zip/999999")).status_code == 404


class TestWebhooks:
    async def test_crud(self, client, auth):
        r = await client.post(
            "/v1/webhooks", json={"url": "https://example.com/hook"}, headers=auth
        )
        assert r.status_code == 201
        ep = r.json()
        assert ep["secret"] and ep["active"]

        listed = (await client.get("/v1/webhooks", headers=auth)).json()
        assert [e["id"] for e in listed] == [ep["id"]]

        assert (
            await client.delete(f"/v1/webhooks/{ep['id']}", headers=auth)
        ).status_code == 204
        assert (await client.get("/v1/webhooks", headers=auth)).json() == []

    async def test_secret_only_shown_on_create(self, client, auth):
        created = (
            await client.post(
                "/v1/webhooks", json={"url": "https://example.com/hook"}, headers=auth
            )
        ).json()
        assert created["secret"]
        listed = (await client.get("/v1/webhooks", headers=auth)).json()
        assert len(listed) == 1
        # Field stays in the contract, but the once-shown secret is not re-served.
        assert "secret" in listed[0]
        assert listed[0]["secret"] is None
        assert listed[0]["url"] == "https://example.com/hook"

    async def test_rejects_unknown_event(self, client, auth):
        r = await client.post(
            "/v1/webhooks",
            json={"url": "https://example.com/hook", "events": ["resolution.completed", "nope"]},
            headers=auth,
        )
        assert r.status_code == 422
        assert "nope" in r.text
        r = await client.post(
            "/v1/webhooks", json={"url": "https://example.com/hook", "events": []}, headers=auth
        )
        assert r.status_code == 422

    async def test_accepts_every_known_event(self, client, auth):
        events = ["resolution.completed", "pending.resolved", "geofence.enter", "geofence.exit"]
        r = await client.post(
            "/v1/webhooks", json={"url": "https://example.com/hook", "events": events}, headers=auth
        )
        assert r.status_code == 201
        assert r.json()["events"] == events

    async def test_rejects_non_http_url(self, client, auth):
        r = await client.post(
            "/v1/webhooks", json={"url": "ftp://example.com"}, headers=auth
        )
        assert r.status_code == 422


class TestDeliver:
    async def test_card_svg(self, client):
        r = await client.get(
            "/v1/postcode-card.svg?code=LA-08-A13-CN-04&locality=Victoria%20Island"
        )
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("image/svg")
        body = r.text
        assert "<svg" in body
        assert "LA 08 A13 CN 04" in body
        assert "VICTORIA ISLAND" in body
        assert "Àdír" in body and "ẹ́" in body
        assert "adiresi.com.ng" in body
        assert body.count("<rect") > 200  # QR modules rendered

    async def test_card_svg_shows_address(self, client):
        r = await client.get(
            "/v1/postcode-card.svg",
            params={
                "code": "LA-08-A13-CN-04",
                "locality": "Victoria Island",
                "address": "12 Adeola Odeku Street",
            },
        )
        assert r.status_code == 200
        assert "12 Adeola Odeku Street" in r.text
        assert "VICTORIA ISLAND" in r.text

    async def test_card_rejects_oversized_code(self, client):
        r = await client.get(f"/v1/postcode-card.svg?code={'X' * 21}")
        assert r.status_code == 422

    async def test_card_escapes_svg_injection(self, client):
        r = await client.get(
            "/v1/postcode-card.svg",
            params={"code": "LA-01", "locality": "<script>alert(1)</script>"},
        )
        assert r.status_code == 200
        assert "<script>" not in r.text
        assert "&lt;SCRIPT&gt;" in r.text  # escaped — renders as text, not markup

    async def test_send_dispatches_email(self, client, recording_mailer):
        r = await client.post(
            "/v1/send",
            json={
                "email": "ada@example.com",
                "postcode": VI_POSTCODE,
                "locality": "Victoria Island",
            },
        )
        assert r.status_code == 202
        assert len(recording_mailer.sent) == 1
        to, subject, text, html = recording_mailer.sent[0]
        assert to == "ada@example.com"
        assert VI_POSTCODE in subject
        assert "postcode-card.svg" in text
        assert "postcode-card.pdf" in text
        assert html and VI_POSTCODE in html

    async def test_send_honeypot_sends_nothing(self, client, recording_mailer):
        r = await client.post(
            "/v1/send",
            json={
                "email": "ada@example.com",
                "postcode": VI_POSTCODE,
                "website": "spam.example",
            },
        )
        assert r.status_code == 202
        assert recording_mailer.sent == []

    async def test_send_rejects_unknown_postcode(self, client, recording_mailer):
        """Public endpoint — never mail an unverified string as an official code."""
        r = await client.post(
            "/v1/send", json={"email": "ada@example.com", "postcode": "LA-08-A13-CN-04"}
        )
        assert r.status_code == 422
        assert recording_mailer.sent == []

    async def test_send_accepts_spaced_code(self, client, recording_mailer):
        r = await client.post(
            "/v1/send",
            json={"email": "ada@example.com", "postcode": VI_POSTCODE.replace("-", " ")},
        )
        assert r.status_code == 202
        assert VI_POSTCODE in recording_mailer.sent[0][1]

    async def test_send_validates_email(self, client):
        r = await client.post(
            "/v1/send", json={"email": "not-an-email", "postcode": VI_POSTCODE}
        )
        assert r.status_code == 422


class _FakePool:
    def __init__(self):
        self.jobs: list[tuple[str, tuple]] = []

    async def enqueue_job(self, name, *args):
        self.jobs.append((name, args))


class TestCleanse:
    async def _create(self, client, auth, monkeypatch, addresses):
        from app.services import events

        pool = _FakePool()

        async def _get_pool(settings):
            return pool

        monkeypatch.setattr(events, "get_pool", _get_pool)
        r = await client.post("/v1/cleanse", json={"addresses": addresses}, headers=auth)
        return r, pool

    async def test_requires_key(self, client):
        r = await client.post("/v1/cleanse", json={"addresses": ["x"]})
        assert r.status_code == 401

    async def test_create_enqueues_job(self, client, auth, monkeypatch):
        r, pool = await self._create(client, auth, monkeypatch, ["a", "b"])
        assert r.status_code == 202
        body = r.json()
        assert body["status"] == "queued" and body["total"] == 2
        assert pool.jobs == [("process_cleanse", (body["job_id"],))]

    async def test_job_marked_failed_when_queue_down(
        self, client, auth, monkeypatch
    ):
        from app.services import events

        async def _no_pool(settings):
            return None

        monkeypatch.setattr(events, "get_pool", _no_pool)
        r = await client.post("/v1/cleanse", json={"addresses": ["a"]}, headers=auth)
        assert r.status_code == 503
        async with SessionLocal() as db:
            from app.models import CleanseJob

            job = (await db.execute(select(CleanseJob))).scalar_one()
            assert job.status == "failed"

    async def test_csv_blocked_until_done(self, client, auth, monkeypatch):
        r, _ = await self._create(client, auth, monkeypatch, ["a"])
        job_id = r.json()["job_id"]
        assert (
            await client.get(f"/v1/cleanse/{job_id}/csv", headers=auth)
        ).status_code == 409

    async def test_worker_processes_and_flags_zip_mismatch(
        self, client, auth, monkeypatch, fake_geocode
    ):
        from app.workers.jobs import process_cleanse

        r, _ = await self._create(
            client,
            auth,
            monkeypatch,
            [
                "Eko Hotel, Victoria Island, Lagos 900001",  # claims FCT — mismatch
                "Eko Hotel, Victoria Island, Lagos 101241",  # consistent
            ],
        )
        job_id = r.json()["job_id"]
        await process_cleanse({}, job_id)

        detail = (await client.get(f"/v1/cleanse/{job_id}", headers=auth)).json()
        assert detail["status"] == "done"
        assert detail["done"] == 2
        rows = {row["input"]: row for row in detail["results"]}
        bad = rows["Eko Hotel, Victoria Island, Lagos 900001"]
        assert bad["zip_mismatch"] is True
        assert bad["claimed_zip"] == "900001"
        assert bad["legacy_postcode"] == "101241"
        good = rows["Eko Hotel, Victoria Island, Lagos 101241"]
        assert good["zip_mismatch"] is False

        csv_resp = await client.get(f"/v1/cleanse/{job_id}/csv", headers=auth)
        assert csv_resp.status_code == 200
        assert "zip_mismatch" in csv_resp.text
        assert "True" in csv_resp.text


class FakeNipost:
    """NIPOST that always finds — used to flip pending rows in worker tests."""

    def __init__(self, postcode="LA-99-Z99-ZZ-99"):
        self.postcode = postcode

    async def reverse(self, lat, lng, max_distance_m=250):
        return ReverseResult(
            found=True,
            postcode=self.postcode,
            display=self.postcode.replace("-", " "),
            distance_m=1.0,
            confidence="high",
        )

    async def close(self):
        return None


class TestPendingPoll:
    async def test_pending_resolves_and_watch_notifies(
        self, client, auth, monkeypatch, recording_sms
    ):
        from app.workers import jobs

        # Seed: a pending resolution + a watch at the same uncoded point
        await client.post("/v1/resolve", json={"coordinates": NOWHERE}, headers=auth)
        await client.post(
            "/v1/watch", json={"coordinates": NOWHERE, "contact": "+2348012345678"}
        )

        async with SessionLocal() as db:
            for table in (PendingCode, AddressWatch):
                row = (await db.execute(select(table))).scalar_one()
                row.next_poll_at = datetime.now(UTC)
            await db.commit()

        monkeypatch.setattr(jobs, "get_nipost", lambda settings: FakeNipost())
        monkeypatch.setattr(jobs.settings, "nipost_live", True)
        resolved = await jobs.poll_pending_codes({})
        assert resolved == 1

        async with SessionLocal() as db:
            pending = (await db.execute(select(PendingCode))).scalar_one()
            assert pending.status == "resolved"
            assert pending.resolved_at is not None
            watch = (await db.execute(select(AddressWatch))).scalar_one()
            assert watch.status == "resolved"
            assert watch.postcode == "LA-99-Z99-ZZ-99"
            resolution = (await db.execute(select(Resolution))).scalar_one()
            assert resolution.status == "resolved"
            assert resolution.postcode == "LA-99-Z99-ZZ-99"

        # the watch notification SMS went out
        assert any("LA 99 Z99 ZZ 99" in m for _, m in recording_sms.sent)

    async def test_pending_capture_is_confirmed_and_vaulted(
        self, client, auth, monkeypatch
    ):
        """A pin-confirm that came back `pending` must flip the capture session
        to confirmed (with the code) and create the vault entry once NIPOST
        assigns the code — not just the resolution row."""
        from app.models import CaptureSession, VerifiedAddress
        from app.workers import jobs

        token = (
            await client.post(
                "/v1/capture", json={"customer_ref": "0803 123 4567"}, headers=auth
            )
        ).json()["token"]
        conf = await client.post(f"/v1/capture/{token}/confirm", json={"coordinates": NOWHERE})
        assert conf.json()["status"] == "open"
        assert conf.json()["postcode"] is None

        async with SessionLocal() as db:
            pending = (await db.execute(select(PendingCode))).scalar_one()
            pending.next_poll_at = datetime.now(UTC)
            await db.commit()

        monkeypatch.setattr(jobs, "get_nipost", lambda settings: FakeNipost())
        monkeypatch.setattr(jobs.settings, "nipost_live", True)
        assert await jobs.poll_pending_codes({}) == 1

        pub = (await client.get(f"/v1/capture/{token}")).json()
        assert pub["status"] == "confirmed"
        assert pub["postcode"] == "LA-99-Z99-ZZ-99"
        async with SessionLocal() as db:
            session = await db.get(CaptureSession, token)
            assert session.status == "confirmed"
            vault = (await db.execute(select(VerifiedAddress))).scalar_one()
            assert vault.handle == "2348031234567"
            assert vault.postcode == "LA-99-Z99-ZZ-99"
            assert vault.capture_token == token

        lookup = await client.get(
            "/v1/vault/lookup", params={"handle": "+234 803 123 4567"}, headers=auth
        )
        assert lookup.json()["found"] is True

    async def test_poller_skipped_on_test_account(self, client, auth, monkeypatch):
        """Test-account fixtures never gain codes — the poller must not burn
        gateway calls until NIPOST_LIVE flips with real access."""
        from app.workers import jobs

        def _boom(settings):
            raise AssertionError("poller touched NIPOST on a test account")

        monkeypatch.setattr(jobs, "get_nipost", _boom)
        monkeypatch.setattr(jobs.settings, "nipost_live", False)
        assert await jobs.poll_pending_codes({}) == 0


class TestAuthAndKeys:
    async def test_me_requires_session(self, client):
        assert (await client.get("/v1/auth/me")).status_code == 401

    async def test_me_with_session(self, client, bearer):
        r = await client.get("/v1/auth/me", headers=bearer)
        assert r.status_code == 200
        assert r.json()["email"] == "u@test.dev"

    async def test_exchange_rejects_bad_code(self, client):
        r = await client.post("/v1/auth/exchange", json={"code": "nope"})
        assert r.status_code == 401

    async def test_keys_need_session_not_api_key(self, client, api_key):
        r = await client.get("/v1/keys", headers={"X-API-Key": api_key})
        assert r.status_code == 401

    async def test_key_lifecycle(self, client, bearer):
        # create → raw key works on the API (session fixture already holds one)
        r = await client.post(
            "/v1/keys", json={"label": "checkout"}, headers=bearer
        )
        assert r.status_code == 201
        body = r.json()
        raw = body["key"]
        assert raw.startswith("adr_")
        assert body["prefix"] == raw[:16]

        listed = (await client.get("/v1/keys", headers=bearer)).json()
        assert len(listed) == 2
        assert all("key" not in k for k in listed)  # raw keys are never re-shown

        resolve = await client.post(
            "/v1/resolve",
            json={"coordinates": VI},
            headers={"X-API-Key": raw},
        )
        assert resolve.status_code == 200

        # revoke → key dies
        assert (
            await client.delete(f"/v1/keys/{body['id']}", headers=bearer)
        ).status_code == 204
        dead = await client.post(
            "/v1/resolve",
            json={"coordinates": VI},
            headers={"X-API-Key": raw},
        )
        assert dead.status_code == 401

    async def test_max_three_keys(self, client, bearer):
        # fixture key counts toward the cap — only two slots left
        for i in range(2):
            r = await client.post("/v1/keys", json={"label": f"k{i}"}, headers=bearer)
            assert r.status_code == 201
        r = await client.post("/v1/keys", json={"label": "over"}, headers=bearer)
        assert r.status_code == 409


class TestGeo:
    async def test_search_empty_without_google_key(self, client):
        r = await client.get("/v1/geo/search?q=eko")
        assert r.status_code == 200
        assert r.json() == {"results": []}

    async def test_nearby_returns_mock_units(self, client):
        r = await client.get(
            f"/v1/geo/nearby?lat={VI['lat']}&lng={VI['lng']}&radius=2000"
        )
        assert r.status_code == 200
        body = r.json()
        assert body["units"][0]["postcode"] == VI_POSTCODE
        assert body["units"][0]["distance_m"] == 0
        # units carry coordinates so maps can plot coded buildings
        assert body["units"][0]["lat"] == VI["lat"]
        assert body["units"][0]["lng"] == VI["lng"]

    async def test_lookup_valid_code(self, client):
        r = await client.get("/v1/geo/lookup/LA-11-W06-TC-10")
        assert r.status_code == 200
        assert r.json()["valid"] is True

    async def test_lookup_legacy_zip_explains(self, client):
        r = await client.get("/v1/geo/lookup/101241")
        assert r.status_code == 422
        assert "legacy postal code" in r.json()["detail"]

    async def test_lookup_unknown_404s(self, client):
        assert (await client.get("/v1/geo/lookup/ZZ-99-Z99-99")).status_code == 404

    async def test_distance_requires_key(self, client):
        r = await client.get("/v1/geo/distance?from=6.5,3.3&to=6.6,3.4")
        assert r.status_code == 401

    async def test_distance_straight_line_fallback(self, client, auth):
        # No Google key in tests → Routes API skipped → haversine fallback
        r = await client.get(
            "/v1/geo/distance?from=6.5244,3.3792&to=6.6018,3.3515&mode=driving",
            headers=auth,
        )
        assert r.status_code == 200
        body = r.json()
        assert body["fallback"] == "straight_line"
        assert body["distance_m"] > 0
        assert body["duration_s"] is None

    async def test_distance_bad_input(self, client, auth):
        r = await client.get("/v1/geo/distance?from=lagos&to=6.6,3.4", headers=auth)
        assert r.status_code == 422


class TestGeofences:
    FENCE: ClassVar = {"name": "Depot VI", "lat": 6.4281, "lng": 3.4219, "radius_m": 500}
    INSIDE: ClassVar = {"lat": 6.4285, "lng": 3.4222}  # ~50m from centre
    OUTSIDE: ClassVar = {"lat": 6.6018, "lng": 3.3515}  # Ikeja — ~20km away

    async def _fence(self, client, auth) -> str:
        r = await client.post("/v1/geofences", json=self.FENCE, headers=auth)
        assert r.status_code == 201
        return r.json()["id"]

    async def _ping(self, client, auth, lat: float, lng: float, asset="rider-1"):
        return await client.post(
            "/v1/geofences/ping",
            json={"asset_id": asset, "lat": lat, "lng": lng},
            headers=auth,
        )

    async def test_crud(self, client, auth):
        fid = await self._fence(client, auth)
        assert (await client.get("/v1/geofences", headers=auth)).json()[0]["id"] == fid
        patched = await client.patch(
            f"/v1/geofences/{fid}", json={"name": "Depot Lekki"}, headers=auth
        )
        assert patched.json()["name"] == "Depot Lekki"
        assert (await client.delete(f"/v1/geofences/{fid}", headers=auth)).status_code == 204
        assert (await client.get(f"/v1/geofences/{fid}", headers=auth)).status_code == 404

    async def test_enter_exit_transitions(self, client, auth):
        await self._fence(client, auth)
        body = (await self._ping(client, auth, **self.OUTSIDE)).json()
        assert body["fences"][0]["inside"] is False
        assert body["fences"][0]["transition"] is None
        body = (await self._ping(client, auth, **self.INSIDE)).json()
        assert body["fences"][0]["transition"] == "enter"
        body = (await self._ping(client, auth, **self.INSIDE)).json()
        assert body["fences"][0]["transition"] is None  # steady state is silent
        body = (await self._ping(client, auth, **self.OUTSIDE)).json()
        assert body["fences"][0]["transition"] == "exit"

    async def test_first_sighting_inside_is_enter(self, client, auth):
        await self._fence(client, auth)
        body = (await self._ping(client, auth, **self.INSIDE)).json()
        assert body["fences"][0]["transition"] == "enter"

    async def test_assets_tracked_independently(self, client, auth):
        await self._fence(client, auth)
        await self._ping(client, auth, **self.INSIDE, asset="rider-1")
        body = (await self._ping(client, auth, **self.INSIDE, asset="rider-2")).json()
        assert body["fences"][0]["transition"] == "enter"  # new asset, new enter

    async def test_cross_org_isolation(self, client, auth, other_auth):
        fid = await self._fence(client, auth)
        assert (
            await client.get(f"/v1/geofences/{fid}", headers=other_auth)
        ).status_code == 404

    async def test_ping_requires_key(self, client):
        r = await client.post(
            "/v1/geofences/ping", json={"asset_id": "x", "lat": 6.4, "lng": 3.4}
        )
        assert r.status_code == 401


class TestValidate:
    async def test_phone_mtn_0803(self, client, auth):
        r = await client.get("/v1/validate/phone?number=08031234567", headers=auth)
        assert r.status_code == 200
        body = r.json()
        assert body["valid"] is True
        assert body["normalized"] == "+2348031234567"
        assert body["carrier"] == "mtn"

    async def test_phone_international_format(self, client, auth):
        r = await client.get(
            "/v1/validate/phone?number=%2B2349081234567", headers=auth
        )
        assert r.json()["carrier"] == "9mobile"

    async def test_phone_invalid(self, client, auth):
        r = await client.get("/v1/validate/phone?number=1234567890", headers=auth)
        assert r.json()["valid"] is False

    async def test_phone_requires_key(self, client):
        assert (await client.get("/v1/validate/phone?number=08031234567")).status_code == 401

    async def test_email_valid(self, client, auth, monkeypatch):
        class _MX:
            pass

        monkeypatch.setattr(
            "app.routers.validate.dns.resolver.resolve", lambda d, t: [_MX()]
        )
        r = await client.get("/v1/validate/email?address=dev@adiresi.com.ng", headers=auth)
        assert r.status_code == 200
        body = r.json()
        assert body["valid"] is True
        assert body["domain"] == "adiresi.com.ng"
        assert body["mx"] is True

    async def test_email_bad_syntax(self, client, auth):
        r = await client.get("/v1/validate/email?address=not-an-email", headers=auth)
        assert r.json()["valid"] is False

    async def test_email_mx_failure_is_false_not_500(self, client, auth, monkeypatch):
        import dns.exception

        def _boom(domain, rtype):
            raise dns.exception.DNSException("servfail")

        monkeypatch.setattr("app.routers.validate.dns.resolver.resolve", _boom)
        r = await client.get("/v1/validate/email?address=x@y.co", headers=auth)
        assert r.status_code == 200
        assert r.json()["valid"] is True
        assert r.json()["mx"] is False


class TestComputeRoute:
    async def test_fractional_durations_parse(self, monkeypatch):
        class _Resp:
            status_code = 200

            def json(self):
                return {
                    "routes": [
                        {
                            "distanceMeters": 9134,
                            "duration": "35.6s",
                            "staticDuration": "30.2s",
                        }
                    ]
                }

        class _Http:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                return _Resp()

        monkeypatch.setattr(
            google_maps.httpx, "AsyncClient", lambda timeout: _Http()
        )
        r = await google_maps.compute_route(6.5, 3.3, 6.6, 3.4, "driving", "k")
        assert r["duration_s"] == 35
        assert r["static_duration_s"] == 30

    async def test_timeout_returns_none(self, monkeypatch):
        class _Http:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                raise google_maps.httpx.ReadTimeout("Routes API timed out")

        monkeypatch.setattr(google_maps.httpx, "AsyncClient", lambda timeout: _Http())
        assert await google_maps.compute_route(6.5, 3.3, 6.6, 3.4, "driving", "k") is None

    async def test_distance_falls_back_when_google_times_out(self, client, auth, monkeypatch):
        """A Google outage must degrade to the straight-line answer, not a 500."""
        from app.config import get_settings

        class _Http:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                raise google_maps.httpx.ConnectError("boom")

        monkeypatch.setattr(google_maps.httpx, "AsyncClient", lambda timeout: _Http())
        monkeypatch.setattr(get_settings(), "google_maps_api_key", "k")
        r = await client.get(
            "/v1/geo/distance?from=6.5244,3.3792&to=6.6018,3.3515&mode=driving",
            headers=auth,
        )
        assert r.status_code == 200
        assert r.json()["fallback"] == "straight_line"


class TestSingleProcessGuard:
    """Rate limiter + OAuth exchange codes are process-local; multi-worker runs warn."""

    def test_single_worker_is_quiet(self, monkeypatch, caplog):
        from app import main

        monkeypatch.delenv("WEB_CONCURRENCY", raising=False)
        monkeypatch.setattr(main.sys, "argv", ["uvicorn", "app.main:app"])
        assert main.configured_workers() == 1
        with caplog.at_level("WARNING", logger="app.main"):
            assert main.warn_if_multi_worker() is False
        assert "workers" not in caplog.text

    def test_workers_flag_warns(self, monkeypatch, caplog):
        from app import main

        monkeypatch.setattr(main.sys, "argv", ["uvicorn", "app.main:app", "--workers", "4"])
        assert main.configured_workers() == 4
        with caplog.at_level("WARNING", logger="app.main"):
            assert main.warn_if_multi_worker() is True
        assert "4 workers" in caplog.text
        assert "_exchange_codes" in caplog.text

    def test_web_concurrency_env_warns(self, monkeypatch, caplog):
        from app import main

        monkeypatch.setattr(main.sys, "argv", ["uvicorn", "app.main:app"])
        monkeypatch.setenv("WEB_CONCURRENCY", "2")
        with caplog.at_level("WARNING", logger="app.main"):
            assert main.warn_if_multi_worker() is True
        assert "2 workers" in caplog.text


class TestMigrations:
    """The Alembic baseline must build exactly the schema the models describe."""

    async def test_upgrade_head_matches_models(self):
        import subprocess
        import sys
        from pathlib import Path

        from alembic.autogenerate import compare_metadata
        from alembic.migration import MigrationContext
        from sqlalchemy import text as sa_text
        from sqlalchemy.ext.asyncio import create_async_engine

        from app.db import Base, engine

        scratch = "adiresi_alembic_check"
        scratch_url = engine.url.set(database=scratch).render_as_string(hide_password=False)

        async def admin(sql: str) -> None:  # CREATE/DROP DATABASE need autocommit
            async with engine.connect() as conn:
                conn = await conn.execution_options(isolation_level="AUTOCOMMIT")
                await conn.execute(sa_text(sql))

        await admin(f'DROP DATABASE IF EXISTS "{scratch}"')
        await admin(f'CREATE DATABASE "{scratch}"')
        try:
            api_dir = Path(__file__).resolve().parent.parent
            proc = subprocess.run(
                [sys.executable, "-m", "alembic", "upgrade", "head"],
                cwd=api_dir,
                env={**os.environ, "DATABASE_URL": scratch_url},
                capture_output=True,
                text=True,
                timeout=120,
            )
            assert proc.returncode == 0, proc.stderr

            scratch_engine = create_async_engine(scratch_url)
            try:
                async with scratch_engine.connect() as conn:
                    diff = await conn.run_sync(
                        lambda sync_conn: compare_metadata(
                            MigrationContext.configure(
                                sync_conn,
                                opts={"compare_type": True, "compare_server_default": True},
                            ),
                            Base.metadata,
                        )
                    )
                    head = (
                        await conn.execute(sa_text("SELECT version_num FROM alembic_version"))
                    ).scalar_one()
            finally:
                await scratch_engine.dispose()
            assert diff == [], f"models drifted from migrations: {diff}"
            assert head
        finally:
            await admin(f'DROP DATABASE IF EXISTS "{scratch}"')


class TestPlacesNew:
    def _http(self, post=None, get=None, status=200, body=None, captured=None):
        class _Resp:
            status_code = status

            def json(self):
                return body or {}

        class _Http:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, json=None, headers=None):
                if captured is not None:
                    captured["body"] = json
                    captured["headers"] = headers
                    captured["url"] = url
                return _Resp()

            async def get(self, url, params=None, headers=None):
                if captured is not None:
                    captured["url"] = url
                    captured["headers"] = headers
                return _Resp()

        return _Http()

    def _mount(self, monkeypatch, http):
        monkeypatch.setattr(google_maps.httpx, "AsyncClient", lambda timeout: http)

    async def test_text_search_parses_new_shape(self, monkeypatch):
        captured = {}
        body = {
            "places": [
                {
                    "displayName": {"text": "Primary Health Centre"},
                    "formattedAddress": "Ijegun, Lagos",
                    "location": {"latitude": 6.53, "longitude": 3.28},
                    "types": ["hospital", "point_of_interest"],
                }
            ]
        }
        self._mount(monkeypatch, self._http(body=body, captured=captured))
        results = await google_maps.places_text_search("health centre ijegun", "k")
        assert results[0].lat == 6.53
        assert results[0].label == "Primary Health Centre, Ijegun, Lagos"
        assert "hospital" in results[0].types
        assert captured["url"].endswith("places:searchText")
        assert captured["body"]["regionCode"] == "NG"
        assert "places.displayName" in captured["headers"]["X-Goog-FieldMask"]

    async def test_autocomplete_parses_predictions(self, monkeypatch):
        body = {
            "suggestions": [
                {
                    "placePrediction": {
                        "placeId": "ChIJX1",
                        "structuredFormat": {
                            "mainText": {"text": "Awolowo Road"},
                            "secondaryText": {"text": "Ikoyi, Lagos"},
                        },
                    }
                }
            ]
        }
        self._mount(monkeypatch, self._http(body=body))
        items = await google_maps.places_autocomplete("awolowo", "k")
        assert items[0].id == "ChIJX1"
        assert items[0].label == "Awolowo Road"
        assert items[0].secondary == "Ikoyi, Lagos"

    async def test_autocomplete_maps_any_token_to_uuid(self, monkeypatch):
        captured = {}
        body = {"suggestions": []}
        self._mount(monkeypatch, self._http(body=body, captured=captured))
        # Empty suggestions degrade to geocode; AsyncClient.get must also work.
        await google_maps.places_autocomplete("awolowo", "k", session_token="abc")
        import uuid

        uuid.UUID(captured["body"]["sessionToken"])  # raises if not a UUID

    async def test_details_get_new_endpoint(self, monkeypatch):
        captured = {}
        body = {
            "displayName": {"text": "Shoprite"},
            "formattedAddress": "Ikeja City Mall, Lagos",
            "location": {"latitude": 6.61, "longitude": 3.35},
            "types": ["shopping_mall", "point_of_interest"],
        }
        self._mount(monkeypatch, self._http(body=body, captured=captured))
        c = await google_maps.place_details("ChIJX9", "k")
        assert c.lat == 6.61 and "Shoprite" in c.label
        assert captured["url"].endswith("/places/ChIJX9")
        assert "location" in captured["headers"]["X-Goog-FieldMask"]

    async def test_http_errors_degrade_not_crash(self, monkeypatch):
        class _Down:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, *a, **kw):
                raise google_maps.httpx.ConnectError("down")

            async def get(self, *a, **kw):
                raise google_maps.httpx.ConnectError("down")

        self._mount(monkeypatch, _Down())
        assert await google_maps.places_text_search("x", "k") == []
        assert await google_maps.place_details("ChIJ", "k") is None
        # autocomplete degrades all the way to geocode (which also errors)
        assert await google_maps.places_autocomplete("abc", "k") == []


class TestNormalizeHandle:
    def test_phone_formats_collapse(self):
        from app.utils import normalize_handle

        assert normalize_handle("0803 123 4567") == "2348031234567"
        assert normalize_handle("+234 803-123 4567") == "2348031234567"
        assert normalize_handle("2348031234567") == "2348031234567"

    def test_email_untouched(self):
        from app.utils import normalize_handle

        assert normalize_handle("  Dev@X.COM ") == "dev@x.com"


class TestUsage:
    async def test_calls_are_recorded_and_counted(self, client, bearer, session_creds):
        await client.post(
            "/v1/resolve",
            json={"coordinates": VI},
            headers={"X-API-Key": session_creds["api_key"]},
        )

        usage = (await client.get("/v1/usage", headers=bearer)).json()
        assert usage["total_calls"] >= 1
        assert any(e["endpoint"] == "/v1/resolve" for e in usage["by_endpoint"])

        public = (await client.get("/v1/stats/public")).json()
        assert public["total_calls"] >= 1
        assert public["calls_today"] >= 1

    async def test_daily_quota_enforced(self, client, auth, api_key):
        from app.deps import hash_key
        from app.models import ApiKey

        async with SessionLocal() as db:
            key = (
                await db.execute(
                    select(ApiKey).where(ApiKey.key_hash == hash_key(api_key))
                )
            ).scalar_one()
            key.daily_limit = 1
            await db.commit()

        assert (
            await client.post("/v1/resolve", json={"coordinates": VI}, headers=auth)
        ).status_code == 200
        second = await client.post(
            "/v1/resolve", json={"coordinates": VI}, headers=auth
        )
        assert second.status_code == 429
        assert "quota" in second.json()["detail"].lower()


class TestRateLimit:
    async def test_limit_enforced(self, client):
        from app.main import _rate_hits

        _rate_hits.clear()
        try:
            statuses = [
                (await client.get("/v1/legacy-zip/101241")).status_code
                for _ in range(41)
            ]
            assert statuses[:40] == [200] * 40
            assert statuses[40] == 429
        finally:
            _rate_hits.clear()
