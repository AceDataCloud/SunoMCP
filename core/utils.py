"""Utility functions for MCP Suno server."""

import json
from typing import Any


def _with_submission_guidance(
    data: dict[str, Any], poll_tool: str, batch_poll_tool: str | None = None
) -> dict[str, Any]:
    """Attach MCP polling guidance to async submission responses."""
    payload = dict(data)
    task_id = payload.get("task_id")
    if not task_id or payload.get("success") is False:
        return payload

    payload["mcp_async_submission"] = {
        "task_id": task_id,
        "poll_tool": poll_tool,
        "batch_poll_tool": batch_poll_tool,
        "recommended_action": "poll",
        "should_poll": True,
        "terminal_state_reached": False,
        "polling_interval_seconds": 15,
        "max_poll_attempts": 100,
        "expected_wait_seconds": 600,
        "next_step": (
            f'Call {poll_tool}(task_id="{task_id}") to poll until the task completes '
            f"and the final media URLs are available. "
            f"IMPORTANT: Media generation typically takes 1-5 minutes. "
            f"Wait at least 15 seconds between each poll. "
            f"Keep polling for up to 100 attempts. Do NOT stop early — the task is still running."
        ),
    }
    return payload


def _label_all_stem_sets(data: dict[str, Any]) -> dict[str, Any]:
    """Label the two distinct 12-stem candidates returned by all_stems."""
    payload = dict(data)
    if payload.get("request", {}).get("action") != "all_stems":
        return payload

    response = payload.get("response")
    if not isinstance(response, dict):
        return payload
    items = response.get("data")
    if not isinstance(items, list) or len(items) != 24:
        return payload

    def stem_name(item: Any) -> str:
        title = str(item.get("title", "")) if isinstance(item, dict) else ""
        return title.rsplit(" (", 1)[-1].removesuffix(")")

    if [stem_name(item) for item in items[:12]] != [stem_name(item) for item in items[12:]]:
        return payload

    labeled = [dict(item, stem_set=index // 12 + 1) for index, item in enumerate(items)]
    payload["response"] = dict(response, data=labeled)
    return payload


def _with_task_guidance(
    data: dict[str, Any], poll_tool: str, batch_poll_tool: str | None = None
) -> dict[str, Any]:
    """Attach MCP polling guidance to task lookup responses."""
    payload = dict(data)
    task_id = payload.get("id") or payload.get("task_id")
    if not task_id:
        return payload

    response = payload.get("response")
    success = response.get("success") if isinstance(response, dict) else None
    # The Tasks API may omit finished_at altogether while progress is available.
    finished = payload.get("finished_at") is not None
    state = str(payload.get("state") or "").lower()
    failure_states = {"failed", "error", "cancelled", "canceled"}
    # Older flat records can carry an explicit failure without a Tasks API envelope.
    flat_failure = (
        "finished_at" not in payload and "response" not in payload and state in failure_states
    )
    is_failed = flat_failure or (finished and (success is False or state in failure_states))
    if finished and success is True and not is_failed:
        payload["mcp_task_polling"] = {
            "task_id": task_id,
            "state": "complete",
            "is_complete": True,
            "is_failed": False,
            "should_poll": False,
            "terminal_state_reached": True,
            "recommended_action": "stop",
            "note": "Task is complete. The final result is available in response; preserve its endpoint-specific fields.",
        }
    else:
        if is_failed:
            effective_state = state if state in failure_states else "failed"
        else:
            effective_state = state if state in {"queued", "processing", "running"} else "pending"
        payload["mcp_task_polling"] = {
            "task_id": task_id,
            "poll_tool": poll_tool,
            "batch_poll_tool": batch_poll_tool,
            "state": effective_state,
            "is_complete": False,
            "is_failed": is_failed,
            "should_poll": not is_failed,
            "terminal_state_reached": is_failed,
            "recommended_action": "stop" if is_failed else "poll",
            "polling_interval_seconds": 15,
            "max_poll_attempts": 100,
            "next_step": (
                "Task failed. Inspect response.error for details and do not poll again."
                if is_failed
                else (
                    f'Task is NOT complete yet (state: "{effective_state}"). '
                    f'IMPORTANT: Only state="complete" with success=true means the task is finished. '
                    f"Ignore any intermediate audio_url values — these are streaming previews, NOT final results. "
                    f'Wait 15 seconds, then call {poll_tool}(task_id="{task_id}") again. '
                    f"Media generation typically takes 1-5 minutes. Keep polling for up to 100 attempts."
                )
            ),
        }
    return payload


def format_audio_result(data: dict[str, Any]) -> str:
    """Format audio generation result as JSON.

    Args:
        data: API response dictionary

    Returns:
        JSON string representation of the result
    """
    return json.dumps(
        _with_submission_guidance(data, "suno_get_task", "suno_get_tasks_batch"),
        ensure_ascii=False,
        indent=2,
    )


def format_lyrics_result(data: dict[str, Any]) -> str:
    """Format lyrics generation result as JSON.

    Args:
        data: API response dictionary

    Returns:
        JSON string representation of the result
    """
    return json.dumps(
        _with_submission_guidance(data, "suno_get_task", "suno_get_tasks_batch"),
        ensure_ascii=False,
        indent=2,
    )


def task_result_with_guidance(data: dict[str, Any]) -> dict[str, Any]:
    return _with_task_guidance(_label_all_stem_sets(data), "suno_get_task", "suno_get_tasks_batch")


def format_task_result(data: dict[str, Any]) -> str:
    """Format a single task lookup, retaining the original response and derived guidance."""
    return json.dumps(task_result_with_guidance(data), ensure_ascii=False, indent=2)


def format_persona_result(data: dict[str, Any]) -> str:
    """Format persona creation result as JSON.

    Args:
        data: API response dictionary

    Returns:
        JSON string representation of the result
    """
    return json.dumps(
        _with_submission_guidance(data, "suno_get_task", "suno_get_tasks_batch"),
        ensure_ascii=False,
        indent=2,
    )
