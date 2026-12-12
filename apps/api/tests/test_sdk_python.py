"""Python SDK contract — drives the published client over real HTTP against
the real app (a uvicorn subprocess on the test DB). A renamed response field
or changed endpoint fails here, before it reaches a customer's code."""

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / "sdks" / "python"))

from adiresi import Adiresi, AdiresiError  # noqa: E402

PORT = 45678
BASE = f"http://127.0.0.1:{PORT}"
VI = (6.4281, 3.4219)  # mock-seeded unit LA-11-W06-TC-10


@pytest.fixture(scope="module")
def live_app():
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app",
         "--host", "127.0.0.1", "--port", str(PORT)],
        cwd=REPO / "apps" / "api",
        env=os.environ,  # test env (mock NIPOST, test DB) set by conftest
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        deadline = time.time() + 30
        while time.time() < deadline:
            try:
                if urllib.request.urlopen(f"{BASE}/healthz", timeout=2).status == 200:
                    break
            except OSError:
                time.sleep(0.5)
        else:
            pytest.fail("test app did not come up within 30s")
        yield BASE
    finally:
        proc.terminate()
        proc.wait(timeout=10)


def test_resolve_returns_postcode(live_app, api_key):
    sdk = Adiresi(api_key, base_url=live_app)
    try:
        r = sdk.resolve(coordinates=VI)
        assert r["status"] == "resolved"
        assert r["postcode"] == "LA-11-W06-TC-10"
        assert r["postcode_display"]
        assert "confidence" in r
    finally:
        sdk.close()


def test_suggest_shape(live_app, api_key):
    sdk = Adiresi(api_key, base_url=live_app)
    try:
        r = sdk.suggest("eko hotel")
        assert "suggestions" in r or isinstance(r, list)
    finally:
        sdk.close()


def test_distance_and_validation(live_app, api_key):
    sdk = Adiresi(api_key, base_url=live_app)
    try:
        d = sdk.distance(VI, (6.6018, 3.3515))
        assert d["distance_m"] > 0
        v = sdk.vault_lookup("08031234567")
        assert v["found"] is False
    finally:
        sdk.close()


def test_bad_key_raises_adiresi_error(live_app):
    sdk = Adiresi("adr_bogus", base_url=live_app)
    try:
        with pytest.raises(AdiresiError) as exc:
            sdk.resolve(coordinates=VI)
        assert exc.value.status == 401
    finally:
        sdk.close()
