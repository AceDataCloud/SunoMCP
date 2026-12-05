"""Task lookup must not silently hide IDs that the API did not return."""

import json
from unittest.mock import AsyncMock, patch

import httpx
import pytest

from tools import task_tools


@pytest.mark.parametrize("body", [None, {}])
@pytest.mark.asyncio
async def test_single_lookup_handles_empty_http_response_body(body):
    response = httpx.Response(
        200, content=json.dumps(body), headers={"Content-Type": "application/json"}
    )
    with (
        patch.object(task_tools.client, "api_token", "fixture"),
        patch("httpx.AsyncClient") as http_client,
        patch.object(task_tools.asyncio, "sleep", new=AsyncMock()) as sleep,
    ):
        http_client.return_value.__aenter__.return_value.post = AsyncMock(return_value=response)
        result = json.loads(await task_tools.suno_get_task("missing-id"))
    sleep.assert_not_awaited()
    assert result["error"] == "task_not_returned" and result["task_id"] == "missing-id"


@pytest.mark.asyncio
async def test_empty_single_lookup_explains_unavailable_task_without_polling():
    with (
        patch.object(task_tools.client, "query_task", new=AsyncMock(return_value={})) as query,
        patch.object(task_tools.asyncio, "sleep", new=AsyncMock()) as sleep,
    ):
        result = json.loads(await task_tools.suno_get_task("missing-id"))
    query.assert_awaited_once_with(id="missing-id", action="retrieve")
    sleep.assert_not_awaited()
    assert result["error"] == "task_not_returned" and result["task_id"] == "missing-id"
    assert "access" in result["message"].lower()


@pytest.mark.asyncio
async def test_batch_identifies_unreturned_ids_without_losing_results():
    returned = {
        "id": "found",
        "finished_at": 10,
        "response": {"success": True, "data": [{"id": "audio"}]},
    }
    with patch.object(
        task_tools.client,
        "query_task",
        new=AsyncMock(return_value={"items": [returned], "count": 1}),
    ):
        result = json.loads(await task_tools.suno_get_tasks_batch(["missing", "found", "missing"]))
    assert result["count"] == 1 and result["items"][0]["response"] == returned["response"]
    assert result["mcp_task_lookup"]["not_returned_task_ids"] == ["missing"]


@pytest.mark.asyncio
async def test_batch_preserves_null_and_empty_placeholders_and_identifies_missing_ids():
    returned = {"id": "found", "response": {"success": True, "data": [{"id": "audio"}]}}
    response = {"items": [None, returned, {}], "count": 3}
    with patch.object(task_tools.client, "query_task", new=AsyncMock(return_value=response)):
        result = json.loads(await task_tools.suno_get_tasks_batch(["missing", "found", "other"]))
    assert result["items"][0] is None
    assert result["items"][1]["response"] == returned["response"]
    assert result["items"][2] == {}
    assert result["mcp_task_lookup"]["not_returned_task_ids"] == ["missing", "other"]


@pytest.mark.asyncio
async def test_batch_does_not_claim_missing_if_a_result_cannot_be_identified():
    response = {"items": [None, {"response": {"success": True, "data": ["result"]}}]}
    with patch.object(task_tools.client, "query_task", new=AsyncMock(return_value=response)):
        result = json.loads(await task_tools.suno_get_tasks_batch(["one", "two"]))
    assert result["items"] == response["items"]
    assert "not_returned_task_ids" not in result.get("mcp_task_lookup", {})
    assert result["mcp_task_lookup"]["unmatched_task_ids"] == ["one", "two"]


@pytest.mark.asyncio
async def test_batch_preserves_unexpected_items_shape_without_claiming_missing():
    response = {"items": None, "count": 0}
    with patch.object(task_tools.client, "query_task", new=AsyncMock(return_value=response)):
        result = json.loads(await task_tools.suno_get_tasks_batch(["one"]))
    assert result == response


@pytest.mark.asyncio
async def test_batch_matches_uuid_case_but_preserves_non_uuid_case():
    upper = "A0A296F0-22DE-422B-943D-1C623A73B8DD"
    lower = upper.lower()
    response = {"items": [{"id": lower}, {"id": "Case-Sensitive"}], "count": 2}
    with patch.object(task_tools.client, "query_task", new=AsyncMock(return_value=response)):
        result = json.loads(
            await task_tools.suno_get_tasks_batch([upper, "case-sensitive", "Case-Sensitive"])
        )
    assert result["mcp_task_lookup"]["not_returned_task_ids"] == ["case-sensitive"]


@pytest.mark.asyncio
async def test_batch_all_returned_and_upstream_error_do_not_claim_missing():
    for response in (
        {"items": [{"id": "one"}], "count": 1},
        {"error": {"code": "fixture_error"}},
    ):
        with patch.object(task_tools.client, "query_task", new=AsyncMock(return_value=response)):
            result = json.loads(await task_tools.suno_get_tasks_batch(["one"]))
        assert "mcp_task_lookup" not in result


@pytest.mark.asyncio
async def test_mcp_protocol_returns_single_and_batch_lookup_gaps():
    from mcp.shared.memory import create_connected_server_and_client_session

    from core.server import mcp

    responses = [{}, {"items": [{"id": "found"}], "count": 1}]
    with patch.object(
        task_tools.client, "query_task", new=AsyncMock(side_effect=responses)
    ) as query:
        async with create_connected_server_and_client_session(mcp) as session:
            await session.initialize()
            single = await session.call_tool("suno_get_task", {"task_id": "missing"})
            batch = await session.call_tool(
                "suno_get_tasks_batch", {"task_ids": ["found", "missing"]}
            )
    assert json.loads(single.content[0].text)["error"] == "task_not_returned"
    assert json.loads(batch.content[0].text)["mcp_task_lookup"]["not_returned_task_ids"] == [
        "missing"
    ]
    assert query.await_count == 2
