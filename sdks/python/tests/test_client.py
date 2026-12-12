"""SDK unit tests — request construction, field access and error mapping,
against an httpx.MockTransport. (Real response-shape drift is covered by
apps/api/tests/test_sdk_python.py, which runs this client against the app.)"""

import httpx
import pytest

from adiresi import Adiresi, AdiresiError


def _sdk(handler):
    transport = httpx.MockTransport(handler)
    return Adiresi("adr_test", client=httpx.Client(
        transport=transport, base_url="https://api.test"
    ))


def test_sends_key_header():
    def handler(request):
        assert request.headers["x-api-key"] == "adr_test"
        return httpx.Response(200, json={"found": False})

    assert _sdk(handler).vault_lookup("08031234567") == {"found": False}


def test_resolve_posts_body_and_returns_fields():
    def handler(request):
        import json

        body = json.loads(request.content)
        assert body["coordinates"] == {"lat": 6.4, "lng": 3.4}
        return httpx.Response(
            200,
            json={
                "status": "resolved",
                "postcode": "LA-11-W06-TC-10",
                "postcode_display": "LA 11 W06 TC 10",
                "confidence": 0.95,
            },
        )

    r = _sdk(handler).resolve(coordinates=(6.4, 3.4))
    assert r["postcode"] == "LA-11-W06-TC-10"
    assert r["status"] == "resolved"


def test_distance_formats_tuples():
    def handler(request):
        assert request.url.params["from"] == "6.4,3.4"
        assert request.url.params["to"] == "6.6,3.3"
        assert request.url.params["mode"] == "driving"
        return httpx.Response(200, json={"distance_m": 12000})

    _sdk(handler).distance((6.4, 3.4), (6.6, 3.3), mode="driving")


def test_error_raises_with_detail():
    def handler(request):
        return httpx.Response(401, json={"detail": "Invalid API key"})

    with pytest.raises(AdiresiError) as exc:
        _sdk(handler).vault_lookup("x")
    assert exc.value.status == 401
    assert "Invalid API key" in str(exc.value.detail)
