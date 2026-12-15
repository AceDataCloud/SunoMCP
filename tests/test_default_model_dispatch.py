"""Verify environment-selected defaults through the actual MCP schema and dispatch."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROBE = """
import asyncio, json
from unittest.mock import AsyncMock, patch
from core.config import settings
from core.server import mcp
from tools import audio_tools

async def main():
    tools = await mcp.list_tools()
    tool = next(t for t in tools if t.name == 'suno_generate_music')
    remaster = next(t for t in tools if t.name == 'suno_remaster_music')
    with patch.object(audio_tools.client, 'generate_audio', new=AsyncMock(return_value={'task_id': 'fixture'})) as call:
        await mcp.call_tool('suno_generate_music', {'prompt': 'fixture'})
        await mcp.call_tool('suno_generate_music', {'prompt': 'fixture', 'model': 'chirp-v6-mini'})
        await mcp.call_tool('suno_remaster_music', {'audio_id': 'fixture'})
        await mcp.call_tool('suno_remaster_music', {'audio_id': 'fixture', 'model': 'chirp-v3-0', 'variation_category': 'high'})
    print(json.dumps({'configured': settings.default_model, 'schema_default': tool.inputSchema['properties']['model']['default'],
                      'default_payload': call.await_args_list[0].kwargs,
                      'explicit_payload': call.await_args_list[1].kwargs,
                      'remaster_payload': call.await_args_list[2].kwargs,
                      'explicit_remaster_payload': call.await_args_list[3].kwargs,
                      'remaster_schema': remaster.inputSchema}))

asyncio.run(main())
"""


@pytest.mark.parametrize(
    "model", ["chirp-v6", "chirp-v6-wild", "chirp-v6.1", "chirp-v6.1-wild", "chirp-v5-5"]
)
def test_configured_default_reaches_schema_and_request_without_affecting_explicit_model(model):
    env = dict(os.environ, SUNO_DEFAULT_MODEL=model)
    env.pop("ACEDATACLOUD_API_TOKEN", None)
    result = subprocess.run(
        [sys.executable, "-c", PROBE], cwd=ROOT, env=env, capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert (
        payload["configured"]
        == payload["schema_default"]
        == payload["default_payload"]["model"]
        == model
    )
    assert payload["explicit_payload"]["model"] == "chirp-v6-mini"
    assert (
        payload["remaster_payload"]["action"] == "remaster"
        and "model" not in payload["remaster_payload"]
    )
    assert payload["remaster_payload"]["variation_category"] == "normal"
    assert payload["explicit_remaster_payload"]["model"] == "chirp-v3-0"
    assert payload["explicit_remaster_payload"]["variation_category"] == "high"
    schema = payload["remaster_schema"]
    assert schema["required"] == ["audio_id"]
    assert schema["properties"]["variation_category"]["default"] == "normal"
    assert schema["properties"]["model"]["default"] is None


@pytest.mark.parametrize("model", ["", "unsupported-model"])
def test_invalid_configured_default_fails_without_silent_substitution(model):
    env = dict(os.environ, SUNO_DEFAULT_MODEL=model)
    env.pop("ACEDATACLOUD_API_TOKEN", None)
    result = subprocess.run(
        [sys.executable, "-c", "import core.types"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
    assert "SUNO_DEFAULT_MODEL" in result.stderr
