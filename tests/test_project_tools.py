"""Project contracts: action schemas, request dispatch and version preservation."""

import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest
import respx
from pydantic import TypeAdapter, ValidationError

from core.client import SunoClient
from core.project_types import SunoProjectRequest
from core.server import mcp
from tools import project_tools  # noqa: F401
from tools.project_tools import suno_manage_project

PROJECT = {"id": "project-1", "version_id": "version-2"}
SECTION = {
    **PROJECT,
    "source_audio_id": "audio",
    "model": "chirp-v6",
    "start_seconds": 0,
    "end_seconds": 10,
}
CASES = [
    {"action": "create", "title": "Project"},
    {"action": "retrieve", "id": "project-1"},
    {"action": "save", **PROJECT, "state": {"tracks": [], "custom_metadata": {"keep": True}}},
    {"action": "upload", **PROJECT, "audio_url": "https://example.com/audio.wav"},
    {"action": "add_track", **PROJECT, "audio_id": "audio", "gain": 0, "start_beats": 0},
    {
        "action": "generate_track",
        **SECTION,
        "render_audio_id": "render",
        "stem_control_tags": "add Piano",
        "instrumental": False,
        "vocal_gender": "f",
    },
    {"action": "replace_section", **SECTION, "replacement_lyrics": "new words", "fixed": False},
    {
        "action": "commit_candidate",
        **PROJECT,
        "operation_id": "operation",
        "candidate_id": "candidate",
        "track_id": "track",
        "gain": 0,
    },
    {"action": "remove_track", **PROJECT, "track_id": "track"},
    {"action": "render", **PROJECT, "title": "Mix", "lyrics": "[Instrumental]"},
]


@pytest.mark.parametrize("case", CASES)
async def test_all_project_actions_dispatch_without_losing_public_fields(case):
    arguments = {"request": case}
    with patch(
        "tools.project_tools.client.manage_project", new=AsyncMock(return_value={"task_id": "task"})
    ) as call:
        await mcp.call_tool("suno_manage_project", arguments)
    payload = call.await_args.kwargs
    assert all(payload[k] == v for k, v in case.items())
    assert "idempotency_key" not in payload
    assert "async_" not in payload
    if "async" in payload:
        assert payload["async"] is True


async def test_project_schema_does_not_advertise_retry_key():
    tools = await mcp.list_tools()
    tool = next(tool for tool in tools if tool.name == "suno_manage_project")
    assert set(tool.inputSchema["properties"]) == {"request"}


@pytest.mark.parametrize(
    "case",
    [
        {"action": "render", "id": "project", "title": "Missing version"},
        {
            "action": "generate_track",
            **SECTION,
            "render_audio_id": "render",
            "stem_control_tags": "add Piano",
            "end_seconds": 0,
        },
        {"action": "replace_section", **SECTION, "fixed": True, "end_seconds": 26},
    ],
)
def test_invalid_version_or_source_range_rejected(case):
    with pytest.raises(ValidationError):
        TypeAdapter(SunoProjectRequest).validate_python(case)


async def test_completed_project_response_is_not_labeled_as_a_new_async_submission():
    request = TypeAdapter(SunoProjectRequest).validate_python(CASES[1])
    response = {
        "success": True,
        "task_id": "completed",
        "data": {"id": "project", "version_id": "latest"},
    }
    with patch("tools.project_tools.client.manage_project", new=AsyncMock(return_value=response)):
        result = json.loads(await suno_manage_project(request))
    assert result == response


@respx.mock
async def test_client_sends_project_version_without_retry_header():
    route = respx.post("https://api.test.com/suno/projects").mock(
        return_value=httpx.Response(202, json={"task_id": "task"})
    )
    client = SunoClient(api_token="test-token", base_url="https://api.test.com")
    await client.manage_project(action="render", **PROJECT, title="Mix", **{"async": True})
    assert route.call_count == 1
    request = route.calls[0].request
    assert "Idempotency-Key" not in request.headers
    assert json.loads(request.content) == {
        "action": "render",
        **PROJECT,
        "title": "Mix",
        "async": True,
    }
