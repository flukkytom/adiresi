// JS SDK tests — request construction, parsing and error mapping with a
// stubbed fetch. (The live sweep in scripts/smoke.py exercises the real
// endpoints this client wraps.)
import assert from "node:assert/strict";
import { test } from "node:test";
import { Adiresi, AdiresiError } from "../index.mjs";

function stubFetch(status, body) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url: url.toString(), init });
    return new Response(JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  };
  return calls;
}

test("resolve posts coordinates and returns the postcode fields", async () => {
  const calls = stubFetch(200, {
    status: "resolved",
    postcode: "LA-11-W06-TC-10",
    postcode_display: "LA 11 W06 TC 10",
    confidence: 0.95,
  });
  const sdk = new Adiresi("adr_test", { baseUrl: "https://api.test" });
  const r = await sdk.resolve({ coordinates: { lat: 6.4, lng: 3.4 } });
  assert.equal(r.postcode, "LA-11-W06-TC-10");
  assert.equal(calls[0].url, "https://api.test/v1/resolve");
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.headers["X-API-Key"], "adr_test");
  assert.deepEqual(JSON.parse(calls[0].init.body).coordinates, { lat: 6.4, lng: 3.4 });
});

test("suggest builds query params", async () => {
  const calls = stubFetch(200, { suggestions: [] });
  const sdk = new Adiresi("adr_test", { baseUrl: "https://api.test" });
  await sdk.suggest("eko hotel");
  assert.ok(calls[0].url.startsWith("https://api.test/v1/suggest?"));
  assert.equal(new URL(calls[0].url).searchParams.get("q"), "eko hotel");
});

test("distance formats array coordinates", async () => {
  const calls = stubFetch(200, { distance_m: 12000 });
  const sdk = new Adiresi("adr_test", { baseUrl: "https://api.test" });
  const r = await sdk.distance([6.4, 3.4], [6.6, 3.3]);
  const params = new URL(calls[0].url).searchParams;
  assert.equal(params.get("from"), "6.4,3.4");
  assert.equal(params.get("to"), "6.6,3.3");
  assert.equal(r.distance_m, 12000);
});

test("API errors raise AdiresiError with status and detail", async () => {
  stubFetch(401, { detail: "Invalid API key" });
  const sdk = new Adiresi("adr_bad", { baseUrl: "https://api.test" });
  await assert.rejects(sdk.suggest("x"), (err) => {
    assert.ok(err instanceof AdiresiError);
    assert.equal(err.status, 401);
    assert.equal(err.detail, "Invalid API key");
    return true;
  });
});
