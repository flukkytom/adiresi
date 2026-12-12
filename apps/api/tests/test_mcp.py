"""MCP server contract — tool names are the public surface an agent builds
against, so a rename or a dropped tool must fail here, not in production."""

import json

import pytest
from mcp.server.mcpserver.exceptions import ToolError

from app import mcp_server

EXPECTED_TOOLS = {
    "resolve_address",
    "suggest_addresses",
    "search_places",
    "reverse_geocode",
    "nearby_postcodes",
    "lookup_postcode",
    "explain_postcode",
    "lookup_legacy_zip",
    "create_capture_link",
    "get_capture_status",
    "watch_building",
    "vault_lookup",
    "distance",
    "create_geofence",
    "list_geofences",
    "delete_geofence",
    "ping_geofences",
    "validate_phone",
    "validate_email",
}

VI = {"lat": 6.4281, "lng": 3.4219}  # mock-seeded unit LA-11-W06-TC-10


def _payload(result):
    """Tool results arrive as structuredContent or JSON text content."""
    structured = getattr(result, "structuredContent", None)
    if structured is not None:
        return structured
    return json.loads(result.content[0].text)


async def test_tools_list_matches_public_surface():
    tools = await mcp_server.mcp.list_tools()
    assert {t.name for t in tools} == EXPECTED_TOOLS


async def test_tool_call_requires_key():
    mcp_server._api_key.set(None)
    with pytest.raises(ToolError, match="API key"):
        await mcp_server.mcp.call_tool(
            "resolve_address", {"lat": VI["lat"], "lng": VI["lng"]}
        )


async def test_tool_call_rejects_bad_key():
    mcp_server._api_key.set("adr_not_a_real_key")
    with pytest.raises(ToolError, match="Invalid"):
        await mcp_server.mcp.call_tool("validate_phone", {"number": "08031234567"})


async def test_resolve_address_tool(api_key):
    tok = mcp_server._api_key.set(api_key)
    try:
        result = await mcp_server.mcp.call_tool(
            "resolve_address", {"lat": VI["lat"], "lng": VI["lng"]}
        )
    finally:
        mcp_server._api_key.reset(tok)
    data = _payload(result)
    assert data["status"] == "resolved"
    assert data["postcode"] == "LA-11-W06-TC-10"


async def test_resolve_address_tool_rejects_empty_input(api_key):
    mcp_server._api_key.set(api_key)
    with pytest.raises(ToolError, match="Provide"):
        await mcp_server.mcp.call_tool("resolve_address", {})


async def test_validate_phone_tool(api_key):
    tok = mcp_server._api_key.set(api_key)
    try:
        result = await mcp_server.mcp.call_tool(
            "validate_phone", {"number": "08031234567"}
        )
    finally:
        mcp_server._api_key.reset(tok)
    data = _payload(result)
    assert data["valid"] is True
    assert data["normalized"] == "+2348031234567"
    assert data["carrier"] == "mtn"


async def test_explain_postcode_tool(api_key):
    tok = mcp_server._api_key.set(api_key)
    try:
        result = await mcp_server.mcp.call_tool(
            "explain_postcode", {"code": "LA-11-W06-TC-10"}
        )
    finally:
        mcp_server._api_key.reset(tok)
    assert _payload(result)  # decoded segments


async def test_unknown_postcode_is_a_tool_error(api_key):
    mcp_server._api_key.set(api_key)
    with pytest.raises(ToolError, match="not a known postcode"):
        await mcp_server.mcp.call_tool(
            "lookup_postcode", {"code": "ZZ-99-ZZZ-ZZ-99"}
        )
