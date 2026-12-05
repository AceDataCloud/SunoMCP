"""Unit tests for audio tools (mocked client, no network)."""

import json
from unittest.mock import AsyncMock, patch

import pytest
from mcp.server.fastmcp.exceptions import ToolError

from core.server import mcp
from tools.audio_tools import (
    suno_generate_custom_music,
    suno_generate_inspo,
    suno_mashup_music,
    suno_remaster_music,
    suno_replace_section,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("name", ["suno_extend_music", "suno_upload_extend"])
async def test_extension_preserves_fractional_boundary_and_rejects_zero(name, mock_audio_response):
    with patch(
        "tools.audio_tools.client.generate_audio", new=AsyncMock(return_value=mock_audio_response)
    ) as request:
        await mcp.call_tool(
            name, {"audio_id": "audio-1", "lyric": "new section", "continue_at": 30.792}
        )
        assert request.await_args.kwargs["continue_at"] == 30.792
        request.reset_mock()
        with pytest.raises(ToolError):
            await mcp.call_tool(
                name, {"audio_id": "audio-1", "lyric": "new section", "continue_at": 0}
            )
        request.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name,arguments",
    [
        ("suno_samples_music", {}),
        ("suno_samples_music", {"samples_start": -1, "samples_end": 2}),
        ("suno_samples_music", {"samples_start": 2, "samples_end": 2}),
        ("suno_replace_section", {"replace_section_start": -1, "replace_section_end": 2}),
        ("suno_replace_section", {"replace_section_start": 2, "replace_section_end": 1}),
    ],
)
async def test_invalid_intervals_never_submit(name, arguments):
    with patch("tools.audio_tools.client.generate_audio", new=AsyncMock()) as request:
        with pytest.raises(ToolError):
            await mcp.call_tool(name, {"audio_id": "audio-1", **arguments})
        request.assert_not_awaited()


@pytest.mark.asyncio
async def test_sample_fractional_interval_and_replacement_exclusions(mock_audio_response):
    with patch(
        "tools.audio_tools.client.generate_audio", new=AsyncMock(return_value=mock_audio_response)
    ) as request:
        await mcp.call_tool("suno_samples_music", {"audio_id": "audio-1", "samples_end": 30.792})
        assert request.await_args.kwargs["samples_start"] == 0
        assert request.await_args.kwargs["samples_end"] == 30.792
        await mcp.call_tool(
            "suno_replace_section",
            {
                "audio_id": "audio-1",
                "replace_section_start": 0,
                "replace_section_end": 30.792,
                "negative_tags": "distortion",
            },
        )
        assert request.await_args.kwargs["negative_tags"] == "distortion"
        assert request.await_args.kwargs["replace_section_start"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("instrumental", [True, False])
async def test_inspo_forwards_voice_and_lyric_controls(instrumental, mock_audio_response):
    with patch(
        "tools.audio_tools.client.generate_audio", new=AsyncMock(return_value=mock_audio_response)
    ) as request:
        await mcp.call_tool(
            "suno_generate_inspo",
            {
                "audio_urls": ["https://example.com/authorized.wav"],
                "instrumental": instrumental,
                "persona_id": "voice-1",
                "custom": True,
                "lyric": "",
                "lyric_prompt": "about spring",
                "audio_weight": 0,
            },
        )
    payload = request.await_args.kwargs
    assert payload["instrumental"] is instrumental
    assert payload["persona_id"] == "voice-1"
    assert payload["custom"] is True
    assert payload["lyric"] == ""
    assert payload["lyric_prompt"] == "about spring"
    assert payload["audio_weight"] == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("urls", [[], ["https://example.com/authorized.wav"] * 5])
async def test_inspo_reference_count_is_validated(urls):
    with patch("tools.audio_tools.client.generate_audio", new=AsyncMock()) as request:
        with pytest.raises(ToolError):
            await mcp.call_tool("suno_generate_inspo", {"audio_urls": urls})
        request.assert_not_awaited()


class TestCoverPersona:
    @pytest.mark.asyncio
    @pytest.mark.parametrize("tool_name", ["suno_cover_music", "suno_upload_cover"])
    @pytest.mark.parametrize("persona_id", [None, "persona-id-456"])
    async def test_schema_and_dispatch(self, tool_name, persona_id, mock_audio_response):
        tool = next(tool for tool in await mcp.list_tools() if tool.name == tool_name)
        assert "persona_id" not in tool.inputSchema["required"]
        assert "same service channel" in tool.inputSchema["properties"]["persona_id"]["description"]
        arguments = {"audio_id": "audio-id-1"}
        if persona_id is not None:
            arguments["persona_id"] = persona_id
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as request:
            await mcp.call_tool(tool_name, arguments)
        payload = request.await_args.kwargs
        assert payload["action"] == ("cover" if tool_name == "suno_cover_music" else "upload_cover")
        assert payload["audio_id"] == arguments["audio_id"]
        if persona_id is None:
            assert "persona_id" not in payload
        else:
            assert payload["persona_id"] == persona_id
        assert "vocal_gender" not in payload


class TestInspoTool:
    """Tests for the suno_generate_inspo tool."""

    @pytest.mark.asyncio
    async def test_inspo_builds_expected_payload(self, mock_audio_response):
        """Inspo tool should send action=inspo with audio_urls and optional params."""
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            result = await suno_generate_inspo(
                audio_urls=["https://cdn1.suno.ai/ref.mp3"],
                prompt="warm acoustic folk",
                style="acoustic, folk, warm",
                title="Inspo Demo",
                model="chirp-v6-wild",
                audio_weight=0.6,
            )

        mock_generate.assert_awaited_once()
        payload = mock_generate.await_args.kwargs
        assert payload["action"] == "inspo"
        assert payload["audio_urls"] == ["https://cdn1.suno.ai/ref.mp3"]
        assert payload["model"] == "chirp-v6-wild"
        assert payload["audio_weight"] == 0.6
        assert payload["style"] == "acoustic, folk, warm"
        assert "test-task-123" in result

    @pytest.mark.asyncio
    async def test_inspo_omits_unset_optional_params(self, mock_audio_response):
        """Optional params left empty should not be sent in the payload."""
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_inspo(audio_urls=["https://cdn1.suno.ai/ref.mp3"])

        payload = mock_generate.await_args.kwargs
        assert payload["action"] == "inspo"
        assert "audio_weight" not in payload
        assert "style" not in payload
        assert "prompt" not in payload


class TestRemasterTool:
    @pytest.mark.asyncio
    async def test_remaster_defaults_to_normal_without_model(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_remaster_music(audio_id="audio-1")

        assert mock_generate.await_args.kwargs == {
            "action": "remaster",
            "audio_id": "audio-1",
            "variation_category": "normal",
            "callback_url": None,
        }

    @pytest.mark.asyncio
    @pytest.mark.parametrize("model", ["chirp-v6-mini", "chirp-v5-5", "chirp-v3-0"])
    async def test_remaster_preserves_explicit_model(self, model, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_remaster_music(audio_id="audio-1", model=model)

        assert mock_generate.await_args.kwargs["model"] == model
        assert mock_generate.await_args.kwargs["variation_category"] == "normal"

    @pytest.mark.asyncio
    async def test_remaster_preserves_audio_metadata_without_model(self, mock_audio_response):
        del mock_audio_response["data"][0]["model"]
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ):
            result = json.loads(await suno_remaster_music(audio_id="audio-1"))

        assert result["success"] is True
        assert result["data"] == mock_audio_response["data"]
        assert "model" not in result["data"][0]

    @pytest.mark.asyncio
    async def test_remaster_forwards_variation_category(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_remaster_music(
                audio_id="audio-1",
                variation_category="subtle",
            )

        assert mock_generate.await_args.kwargs == {
            "action": "remaster",
            "audio_id": "audio-1",
            "variation_category": "subtle",
            "callback_url": None,
        }


class TestMashupTool:
    @pytest.mark.asyncio
    async def test_mashup_forwards_creative_direction(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_mashup_music(
                mashup_audio_ids=["audio-1", "audio-2"],
                prompt="Blend both melodies into one arrangement",
                style="warm acoustic pop",
                title="Merged Currents",
                instrumental=True,
            )

        payload = mock_generate.await_args.kwargs
        assert payload["action"] == "mashup"
        assert payload["mashup_audio_ids"] == ["audio-1", "audio-2"]
        assert payload["prompt"] == "Blend both melodies into one arrangement"
        assert payload["style"] == "warm acoustic pop"
        assert payload["title"] == "Merged Currents"
        assert payload["instrumental"] is True


class TestCustomNegativeTags:
    """Tests for excluded styles on custom generation."""

    @pytest.mark.asyncio
    @pytest.mark.parametrize("negative_tags", ["metal, distortion", "distortion, " * 200])
    async def test_negative_tags_are_forwarded(self, mock_audio_response, negative_tags):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(
                lyric="[Verse]\nhello",
                negative_tags=negative_tags,
            )

        payload = mock_generate.await_args.kwargs
        assert payload["custom"] is True
        assert payload["negative_tags"] == negative_tags
        assert "style_negative" not in payload

    @pytest.mark.asyncio
    async def test_negative_tags_schema_has_no_fixed_limit(self, mock_audio_response):
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        schema = tools["suno_generate_custom_music"].inputSchema["properties"]["negative_tags"]
        assert "maxLength" not in schema
        assert "no fixed character limit" in schema["description"]
        negative_tags = "distortion, " * 200

        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await mcp.call_tool("suno_generate_custom_music", {"negative_tags": negative_tags})

        assert mock_generate.await_args.kwargs["negative_tags"] == negative_tags

    @pytest.mark.asyncio
    async def test_empty_negative_tags_are_omitted(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(lyric="[Verse]\nhello")

        assert "negative_tags" not in mock_generate.await_args.kwargs


class TestCustomLyricPrompt:
    """Tests for auto-lyrics prompt on custom generation."""

    @pytest.mark.asyncio
    async def test_lyric_prompt_string_is_forwarded(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(lyric="", lyric_prompt="A song about winter")

        assert mock_generate.await_args.kwargs["lyric_prompt"] == "A song about winter"

    @pytest.mark.asyncio
    async def test_empty_lyric_prompt_is_forwarded(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(lyric="", lyric_prompt="")

        assert mock_generate.await_args.kwargs["lyric_prompt"] == ""


class TestCustomDuration:
    """Tests for the duration parameter on custom generation."""

    @pytest.mark.asyncio
    async def test_duration_is_forwarded(self, mock_audio_response):
        """A requested duration should reach the API payload."""
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(
                lyric="[Verse]\nhello",
                title="Duration Demo",
                model="chirp-v6",
                duration=330,
            )

        payload = mock_generate.await_args.kwargs
        assert payload["action"] == "generate"
        assert payload["custom"] is True
        assert payload["duration"] == 330

    @pytest.mark.asyncio
    async def test_duration_omitted_when_unset(self, mock_audio_response):
        """Leaving duration unset must not send the key at all."""
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_generate_custom_music(
                lyric="[Verse]\nhello",
                title="No Duration",
                model="chirp-v6",
            )

        assert "duration" not in mock_generate.await_args.kwargs

    @pytest.mark.asyncio
    async def test_duration_is_not_model_gated(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await mcp.call_tool(
                "suno_generate_custom_music",
                {
                    "lyric": "[Verse]\nhello",
                    "model": "chirp-v3-5",
                    "duration": 60,
                },
            )

        assert mock_generate.await_args.kwargs["duration"] == 60

    @pytest.mark.asyncio
    @pytest.mark.parametrize("duration", [9, 361, 60.5])
    async def test_invalid_duration_fails_before_submission(self, duration):
        with patch("tools.audio_tools.client.generate_audio", new=AsyncMock()) as request:
            with pytest.raises(ToolError):
                await mcp.call_tool("suno_generate_custom_music", {"duration": duration})
            request.assert_not_awaited()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "name,credits",
    [
        ("suno_generate_lyrics", "0.08 Credits"),
        ("suno_create_voice", "0.15 Credits"),
        ("suno_stems_music", "0.56 Credits"),
    ],
)
async def test_tool_descriptions_state_success_only_request_pricing(name, credits):
    tools = {tool.name: tool for tool in await mcp.list_tools()}
    description = tools[name].description
    assert credits in description
    assert "per request" in description or "each" in description
    assert "failed requests are not charged" in description.replace("\n    ", " ")


class TestReplaceSectionResultMode:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "fields",
        [
            {"lyric": "Local new words", "prompt": "Local new words"},
            {"lyric": "Local new words"},
            {"prompt": "Local new words"},
            {"prompt": ""},
            {},
        ],
    )
    async def test_local_lyrics_and_optional_prompt_dispatch(self, fields, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as request:
            await mcp.call_tool(
                "suno_replace_section",
                {
                    "audio_id": "audio-1",
                    "replace_section_start": 30.792,
                    "replace_section_end": 50.5,
                    **fields,
                },
            )

        payload = request.await_args.kwargs
        assert payload["audio_id"] == "audio-1"
        assert payload["replace_section_start"] == 30.792
        assert payload["replace_section_end"] == 50.5
        assert payload["replace_section_result_mode"] == "full_song"
        for key in ("lyric", "prompt"):
            if key in fields:
                assert payload[key] == fields[key]
            else:
                assert key not in payload
        assert payload.get("custom") is (True if "lyric" in fields else None)
        assert "duration" not in payload
        request.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_replacement_schema_explains_local_input_and_result_limits(self):
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        tool = tools["suno_replace_section"]
        properties = tool.inputSchema["properties"]
        assert "prompt" not in tool.inputSchema["required"]
        assert properties["prompt"]["default"] is None
        assert "same text as lyric" in properties["prompt"]["description"]
        assert "not the whole song" in properties["lyric"]["description"]
        assert "length may change" in properties["replace_section_result_mode"]["description"]
        assert "not a transcript" in tool.description

    @pytest.mark.asyncio
    async def test_fastmcp_dispatch_maps_openapi_parameter_name(
        self, mock_audio_response: dict[str, object]
    ) -> None:
        tools = {tool.name: tool for tool in await mcp.list_tools()}
        properties = tools["suno_replace_section"].inputSchema["properties"]

        assert "replace_section_result_mode" in properties
        assert "result_mode" not in properties

        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            result = await mcp.call_tool(
                "suno_replace_section",
                {
                    "audio_id": "audio-1",
                    "replace_section_start": 10,
                    "replace_section_end": 20,
                    "replace_section_result_mode": "candidates",
                },
            )

        assert result
        assert mock_generate.await_args.kwargs["replace_section_result_mode"] == "candidates"

    @pytest.mark.asyncio
    async def test_explicit_result_mode_is_forwarded(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_replace_section(
                audio_id="audio-1",
                replace_section_start=10,
                replace_section_end=20,
                result_mode="candidates",
            )

        assert mock_generate.await_args.kwargs["replace_section_result_mode"] == "candidates"

    @pytest.mark.asyncio
    async def test_default_result_mode_requests_two_full_songs(self, mock_audio_response):
        with patch(
            "tools.audio_tools.client.generate_audio",
            new=AsyncMock(return_value=mock_audio_response),
        ) as mock_generate:
            await suno_replace_section(
                audio_id="audio-1",
                replace_section_start=10,
                replace_section_end=20,
            )

        assert mock_generate.await_args.kwargs["replace_section_result_mode"] == "full_song"
