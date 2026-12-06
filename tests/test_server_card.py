"""Server Card metadata must reflect the configured HTTP server."""

import sys
from unittest.mock import patch

import httpx
import pytest

import tools  # noqa: F401, I001
from core import server
from core.oauth import AceDataCloudOAuthProvider
from core.server import mcp
from core.server_card import registered_tool_cards
from main import main


def test_server_card_tools_match_registered_tools():
    registered = {tool.name for tool in mcp._tool_manager.list_tools()}
    advertised = {tool["name"] for tool in registered_tool_cards(mcp)}

    assert advertised == registered
    assert len(advertised) == len(registered_tool_cards(mcp))


@pytest.mark.parametrize(
    ("oauth_enabled", "expected_schemes"),
    [(False, ["bearer"]), (True, ["bearer", "oauth2"])],
)
async def test_http_server_card_matches_configured_auth_and_tools(
    monkeypatch, oauth_enabled, expected_schemes
):
    monkeypatch.delenv("MCP_OAUTH_REDIS_URL", raising=False)
    provider = AceDataCloudOAuthProvider() if oauth_enabled else None
    monkeypatch.setattr(server, "oauth_provider", provider)
    monkeypatch.setattr(sys, "argv", ["mcp", "--transport", "http"])

    with patch("uvicorn.run") as run:
        main()

    transport = httpx.ASGITransport(app=run.call_args.args[0])
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
        response = await client.get("/.well-known/mcp/server-card.json")

    assert response.status_code == 200
    card = response.json()
    assert card["authentication"] == {"required": True, "schemes": expected_schemes}
    assert card["tools"] == registered_tool_cards(server.mcp)


@pytest.mark.asyncio
async def test_tools_list_describes_side_effects():
    advertised = {tool.name: tool for tool in await mcp.list_tools()}
    for tool in advertised.values():
        assert tool.annotations is not None, tool.name
        hints = tool.annotations.model_dump(exclude_none=True)
        assert {"readOnlyHint", "destructiveHint", "openWorldHint"} <= hints.keys(), tool.name
        if "callback_url" in tool.inputSchema.get("properties", {}):
            assert not hints["readOnlyHint"] and hints["openWorldHint"] and hints["destructiveHint"]

    for name in ("suno_list_models", "suno_get_task", "suno_get_tasks_batch", "suno_list_personas"):
        assert advertised[name].annotations.readOnlyHint
        assert not advertised[name].annotations.destructiveHint
    for name in ("suno_delete_persona", "suno_archive_custom_model", "suno_manage_project"):
        assert advertised[name].annotations.destructiveHint
        assert not advertised[name].annotations.readOnlyHint
    assert not advertised["suno_get_mp4"].annotations.readOnlyHint  # Starts a conversion task.
    assert advertised["suno_create_voice"].annotations.openWorldHint  # Fetches a supplied URL.
