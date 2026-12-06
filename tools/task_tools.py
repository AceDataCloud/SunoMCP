"""Task query tools for Suno API."""

import asyncio
import json
from typing import Annotated
from uuid import UUID

from pydantic import Field

from core.client import client
from core.server import mcp
from core.tool_annotations import READ
from core.utils import format_task_result


def _task_key(value: str) -> str:
    """Normalize UUIDs while preserving other task IDs exactly."""
    try:
        return str(UUID(value))
    except ValueError:
        return value


@mcp.tool(annotations=READ)
async def suno_get_task(
    task_id: Annotated[
        str,
        Field(
            description="The task ID returned from a generation request. This is the 'task_id' field from any suno_generate_*, suno_extend_*, suno_cover_*, or suno_concat_* tool response."
        ),
    ],
) -> str:
    """Query the status and result of a music generation task.

    Use this to check if a generation is complete and retrieve the resulting
    audio URLs, titles, lyrics, and other metadata.

    Use this when:
    - You want to check if a generation has completed
    - You need to retrieve audio URLs from a previous generation
    - You want to get the full details of a generated song

    Task states:
    - 'pending': Generation is still in progress — KEEP POLLING
    - 'processing': Generation is being processed — KEEP POLLING
    - 'complete': Generation finished successfully
    - 'failed': Generation failed (check error message)

    The API may omit its top-level state. The MCP normalizes response.success=true to
    complete and response.success=false to failed; responses without a success field
    remain pending.

    Returns:
        Task status and generated audio information including URLs, title, lyrics, and task timing metadata.
    """
    result = await client.query_task(
        id=task_id,
        action="retrieve",
    )
    if not result:
        return json.dumps(
            {
                "error": "task_not_returned",
                "task_id": task_id,
                "message": "No task was returned. Check the original ID and application access before retrying.",
            }
        )
    # Throttle polling: sleep 5s for incomplete tasks so LLM clients
    # don't burn through poll attempts in seconds.
    raw_response = result.get("response")
    response = raw_response if isinstance(raw_response, dict) else {}
    unfinished = "finished_at" in result and result["finished_at"] is None
    is_complete = not unfinished and response.get("success") is True
    is_failed = not unfinished and (
        response.get("success") is False
        or str(result.get("state", "")).lower()
        in {
            "failed",
            "error",
            "cancelled",
            "canceled",
        }
    )
    if not is_complete and not is_failed:
        await asyncio.sleep(5)
    return format_task_result(result)


@mcp.tool(annotations=READ)
async def suno_get_tasks_batch(
    task_ids: Annotated[
        list[str],
        Field(description="List of task IDs to query. Maximum recommended batch size is 50 tasks."),
    ],
) -> str:
    """Query multiple music generation tasks at once.

    Efficiently check the status of multiple tasks in a single request.
    More efficient than calling suno_get_task multiple times.

    Use this when:
    - You have multiple pending generations to check
    - You want to get status of several songs at once
    - You're tracking a batch of generations

    The MCP treats response.success=true as complete and response.success=false as
    failed when the API omits its top-level state.
    IDs not returned by the API are listed separately when returned records can
    be identified. Otherwise unmatched IDs are reported without claiming failure.

    Returns:
        Status and audio information for all queried tasks.
    """
    result = await client.query_task(
        ids=task_ids,
        action="retrieve_batch",
    )

    # Keep every result shape: projects and trained models return objects, while
    # music/MIDI/media tasks return lists or other endpoint-specific fields.
    payload = dict(result)
    items = result.get("items", [])
    if not isinstance(items, list):
        return json.dumps(payload, ensure_ascii=False, indent=2)
    payload["items"] = [
        json.loads(format_task_result(item)) if isinstance(item, dict) else item for item in items
    ]
    if "items" in result and not result.get("error") and result.get("success") is not False:
        # Null and empty objects are placeholders for missing tasks. Any other
        # item without an ID may still be a task, so do not claim IDs are missing.
        nonempty = [item for item in items if item is not None and item != {}]
        returned = [
            item.get("id") or item.get("task_id") for item in nonempty if isinstance(item, dict)
        ]
        returned_keys = {_task_key(value) for value in returned if isinstance(value, str) and value}
        unmatched = []
        seen = set()
        for value in task_ids:
            key = _task_key(value)
            if key not in returned_keys and key not in seen:
                unmatched.append(value)
                seen.add(key)
        if unmatched:
            if len(returned) == len(nonempty) and all(
                isinstance(value, str) and value for value in returned
            ):
                payload["mcp_task_lookup"] = {
                    "not_returned_task_ids": unmatched,
                    "message": "The API did not return these IDs; check the IDs and application access.",
                }
            else:
                payload["mcp_task_lookup"] = {
                    "unmatched_task_ids": unmatched,
                    "message": "Some returned records lack IDs, so these tasks could not be matched. Check the IDs and application access.",
                }
    return json.dumps(payload, ensure_ascii=False, indent=2)
