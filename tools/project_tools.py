"""Versioned Suno Studio project operations."""

import json

from core.client import client
from core.project_types import SunoProjectRequest
from core.server import mcp
from core.tool_annotations import WRITE_WITH_CALLBACK
from core.utils import format_audio_result


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Manage a music project"}))
async def suno_manage_project(
    request: SunoProjectRequest,
) -> str:
    """Create, retrieve, save, upload, add/generate/replace tracks, commit, remove, or render a project.

    Use the latest version_id for mutations. Seconds describe the source audio;
    beats describe the project timeline. Generation only creates candidates;
    commit_candidate explicitly adds one to the selected track. Preserve returned
    project/version/operation/candidate IDs. Poll accepted task_id with suno_get_task
    until finished_at is set, then inspect response.success. On timeout, check
    the original task or project before deciding what to do; do not resubmit automatically.
    """
    result = await client.manage_project(
        **request.model_dump(mode="json", by_alias=True, exclude_none=True),
    )
    # Synchronous reads/writes may also include task_id; they are already done.
    if "success" in result:
        return json.dumps(result, ensure_ascii=False, indent=2)
    return format_audio_result(result)
