"""Run the published component entry points with a deterministic transport."""

import asyncio

import pytest
from lfx_acedatacloud_suno.components import base
from lfx_acedatacloud_suno.components.acedatacloud.suno import SunoGenerateComponent
from lfx_acedatacloud_suno.components.acedatacloud.suno_task import SunoRetrieveTaskComponent


def test_submit_once_and_retrieve_original_task(monkeypatch):
    calls = []
    replies = iter(
        [
            {"task_id": "song-test"},
            {"id": "song-test", "finished_at": None, "response": {}},
            {
                "id": "song-test",
                "finished_at": "2026-12-08T00:00:00Z",
                "response": {
                    "data": [{"state": "succeeded", "audio_url": "https://example.org/song.mp3"}]
                },
            },
        ]
    )

    async def transport(path, key, body, **_kwargs):
        assert key == "fixture"
        calls.append((path, dict(body)))
        return next(replies)

    monkeypatch.setattr(base, "post_json", transport)
    submit = SunoGenerateComponent()
    submit.api_key = "fixture"
    submit.prompt = "A quiet piano piece"
    submit.extra_parameters = {"async": True}
    pending = asyncio.run(submit.run())
    assert pending.data["task_id"] == "song-test"
    assert pending.data["status"] == "pending"
    lookup = SunoRetrieveTaskComponent()
    lookup.api_key = "fixture"
    lookup.submitted_task = pending
    lookup.wait_seconds = 0
    assert asyncio.run(lookup.run()).data["status"] == "pending"
    result = asyncio.run(lookup.run()).data
    assert result["status"] == "succeeded"
    assert result["media_urls"] == ["https://example.org/song.mp3"]
    assert [p for p, _ in calls] == ["/suno/audios", "/suno/tasks", "/suno/tasks"]
    assert calls[1][1] == calls[2][1] == {"action": "retrieve", "id": "song-test"}


def test_rejects_another_tasks_response(monkeypatch):
    async def transport(*_args, **_kwargs):
        return {"id": "a-different-task"}

    monkeypatch.setattr(base, "post_json", transport)
    lookup = SunoRetrieveTaskComponent()
    lookup.api_key = "fixture"
    lookup.task_id = "song-test"
    lookup.wait_seconds = 0
    with pytest.raises(ValueError, match="different task ID"):
        asyncio.run(lookup.run())
