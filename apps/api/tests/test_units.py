"""Unit tests for pure pieces of the pipeline — no DB or network needed."""

import pytest

from app.integrations.google_maps import coords_from_maps_link
from app.integrations.nipost import MockNipostClient, _haversine_m
from app.integrations.parser import _heuristic, parse_address
from app.integrations.sms import MockSmsClient, capture_message
from app.services import confidence


class TestConfidence:
    def test_confirmed_pin_scores_high(self):
        conf = confidence.score("pin_confirm", 5.0, "high")
        assert confidence.auto_accept("high", conf)

    def test_medium_grade_passes_by_default(self):
        conf = confidence.score("pin", 51.9, "medium")
        assert confidence.auto_accept("medium", conf)

    def test_low_grade_goes_to_pin(self):
        assert not confidence.auto_accept("low", 0.95)

    def test_below_floor_goes_to_pin(self):
        conf = confidence.score("text_geocode", 200.0, "medium")
        assert not confidence.auto_accept("medium", conf)

    def test_stricter_grade_gate(self):
        conf = confidence.score("pin", 51.9, "medium")
        assert not confidence.auto_accept("medium", conf, min_grade="high")

    def test_far_building_scores_lower(self):
        near = confidence.score("pin", 10.0, "high")
        far = confidence.score("pin", 240.0, "low")
        assert far < near

    def test_ambiguity_penalty(self):
        clear = confidence.score("pin", 20.0, "high")
        ambiguous = confidence.score("pin", 20.0, "high", candidate_margin_m=10.0)
        assert ambiguous == pytest.approx(clear - 0.1)


class TestMapsLinkParsing:
    @pytest.mark.parametrize(
        "link,expected",
        [
            ("https://www.google.com/maps/@6.4281,3.4219,17z", (6.4281, 3.4219)),
            ("https://maps.google.com/?q=6.4281,3.4219", (6.4281, 3.4219)),
            ("https://www.google.com/maps/place/x/data=!3d6.4281!4d3.4219", (6.4281, 3.4219)),
        ],
    )
    async def test_coordinate_patterns(self, link, expected):
        coords = await coords_from_maps_link(link)
        assert coords == pytest.approx(expected)

    async def test_non_maps_url_returns_none(self):
        assert await coords_from_maps_link("https://example.com/foo") is None


class TestParserHeuristic:
    def test_appends_country(self):
        assert _heuristic("5 Adeola Odeku, VI").query.endswith(", Nigeria")

    def test_lagos_hint(self):
        assert "Lagos" in _heuristic("opposite Mobil, Lekki").query

    def test_no_double_country(self):
        assert _heuristic("Abuja, Nigeria").query.count("Nigeria") == 1


class TestParserFallback:
    async def test_dead_anthropic_key_degrades_to_heuristic(self, monkeypatch):
        # A revoked/expired Anthropic key must not 500 every text resolve —
        # the parser degrades to the heuristic path instead.
        from app.config import get_settings

        settings = get_settings()
        monkeypatch.setattr(settings, "anthropic_api_key", "sk-ant-dead")

        class _DeadMessages:
            async def create(self, **kw):
                raise RuntimeError("401 invalid x-api-key")

        class _DeadClient:
            def __init__(self, **kw):
                self.messages = _DeadMessages()

        import anthropic

        monkeypatch.setattr(anthropic, "AsyncAnthropic", _DeadClient)
        parsed = await parse_address("12 Allen Avenue, Ikeja", settings)
        assert parsed.query.endswith("Nigeria")


class TestMockNipost:
    async def test_reverse_finds_seeded_unit(self):
        rev = await MockNipostClient().reverse(6.4281, 3.4219)  # VI seed point
        assert rev.found and rev.postcode == "LA-11-W06-TC-10"
        assert rev.confidence == "high"

    async def test_reverse_misses_far_point(self):
        rev = await MockNipostClient().reverse(9.0765, 7.3986)  # Abuja — no seeds
        assert not rev.found

    async def test_nearby_sorted_by_distance(self):
        units = await MockNipostClient().nearby(6.4281, 3.4219, radius=2000)
        assert units[0].postcode == "LA-11-W06-TC-10"
        assert [u.distance_m for u in units] == sorted(u.distance_m for u in units)

    def test_haversine_reasonable(self):
        # ~111 km per degree latitude
        assert _haversine_m(6.0, 3.0, 7.0, 3.0) == pytest.approx(111_000, rel=0.01)


class TestSms:
    async def test_mock_records_messages(self):
        client = MockSmsClient()
        msg = capture_message("https://x.test/capture/abc", "Jumia")
        await client.send("+2348012345678", msg)
        assert client.sent == [("+2348012345678", msg)]

    def test_capture_message_includes_url_and_business(self):
        msg = capture_message("https://x.test/capture/abc", "Jumia")
        assert msg.startswith("Jumia:") and "capture/abc" in msg

    def test_capture_message_no_business(self):
        assert capture_message("https://x.test/capture/abc").startswith("Confirm")
