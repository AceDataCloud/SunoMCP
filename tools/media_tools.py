"""Media conversion and extraction tools for Suno API."""

import json
from typing import Annotated
from uuid import UUID

from pydantic import Field

from core.client import client
from core.server import mcp
from core.tool_annotations import CREATE, READ_PUBLIC_AUDIO, WRITE_WITH_CALLBACK
from core.utils import format_audio_result


@mcp.tool(annotations=CREATE.model_copy(update={"title": "Export a song as MP4"}))
async def suno_get_mp4(
    audio_id: Annotated[
        str,
        Field(
            description="The song ID to get the MP4 video for. This is the 'id' field from a previous audio generation result."
        ),
    ],
) -> str:
    """Get an MP4 video version of a generated song.

    Converts a generated audio into an MP4 video file with visualizations.
    Useful for sharing on social media or video platforms.

    Use this when:
    - You want a video version of a generated song
    - You need to share the song on video platforms
    - You want a visual representation of the audio

    Returns:
        Task ID and MP4 video information.
    """
    result = await client.get_mp4(audio_id=audio_id)
    return format_audio_result(result)


@mcp.tool(annotations=CREATE.model_copy(update={"title": "Get song timing and subtitles"}))
async def suno_get_timing(
    audio_id: Annotated[
        str,
        Field(description="The song ID to get timing/subtitle data for."),
    ],
) -> str:
    """Get timing and subtitle data for a generated song.

    Returns word-level timing information that can be used for
    synchronized lyrics display, karaoke, or subtitle generation.

    Use this when:
    - You need synchronized lyrics/subtitles
    - You want to create karaoke-style displays
    - You need word-level timing for video editing

    Returns:
        Timing data with word-level timestamps.
    """
    result = await client.get_timing(audio_id=audio_id)
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool(annotations=READ_PUBLIC_AUDIO.model_copy(update={"title": "Check audio availability"}))
async def suno_check_audio_availability(
    audio_id: Annotated[
        UUID | None,
        Field(description="Audio UUID from a completed Suno song's id, not the task_id."),
    ] = None,
    persona_id: Annotated[
        UUID | None,
        Field(
            description="Persona UUID; use the original application, caller and creation channel. Send exactly one ID."
        ),
    ] = None,
) -> str:
    """Check audio or persona availability synchronously with exactly one ID. A private cloned persona can return available=false when its owning account is offline; unknown availability is an error. A positive check does not guarantee later processing. Requires an API token; currently costs no Credits."""
    if (audio_id is None) == (persona_id is None):
        raise ValueError("Send exactly one of audio_id or persona_id")
    payload = (
        {"audio_id": str(audio_id)} if audio_id is not None else {"persona_id": str(persona_id)}
    )
    result = await client.check_audio_availability(**payload)
    return json.dumps(result, ensure_ascii=False, indent=2)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Extract vocals"}))
async def suno_extract_vocals(
    audio_id: Annotated[
        str,
        Field(description="The song ID to extract vocals from."),
    ],
    vocal_start: Annotated[
        float,
        Field(
            ge=0,
            description="Required extraction start time in seconds. The selected range must be shorter than 30 seconds.",
        ),
    ],
    vocal_end: Annotated[
        float,
        Field(
            gt=0,
            description="Required extraction end time in seconds. It must be greater than vocal_start, with a range shorter than 30 seconds.",
        ),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Extract the vocal track from a generated song (stem separation).

    Isolates the vocals from a song, removing instrumental background.
    Useful for remixing, creating acapella versions, or persona creation.

    Use this when:
    - You want an isolated vocal track
    - You need vocals for a remix or mashup
    - You want to create a persona from specific vocal segments

    Returns:
        Task ID and extracted vocal audio information.
    """
    if vocal_start >= vocal_end or vocal_end - vocal_start >= 30:
        raise ValueError(
            "vocal_end must be greater than vocal_start and the range must be shorter than 30 seconds"
        )

    payload: dict = {
        "audio_id": audio_id,
        "vocal_start": vocal_start,
        "vocal_end": vocal_end,
    }
    if callback_url:
        payload["callback_url"] = callback_url

    result = await client.get_vox(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Export a song as WAV"}))
async def suno_get_wav(
    audio_id: Annotated[
        str,
        Field(description="The song ID to get the WAV format for."),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Get the lossless WAV format of a generated song.

    Converts the song to high-quality uncompressed WAV format.
    WAV files are larger but have no quality loss compared to MP3.

    Use this when:
    - You need a lossless audio format for production
    - You want the highest quality audio output
    - You need uncompressed audio for further processing

    Returns:
        Task ID and WAV audio information.
    """
    payload: dict = {"audio_id": audio_id}
    if callback_url:
        payload["callback_url"] = callback_url

    result = await client.get_wav(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Export a song as MP3"}))
async def suno_get_mp3(
    audio_id: Annotated[
        str,
        Field(description="The song ID to get the MP3 format for."),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Get the MP3 format of a generated song.

    Converts the song to MP3 format, which is compact and widely supported
    across playback devices and platforms.

    Use this when:
    - You need a compressed and portable audio format
    - You want to share songs easily across platforms
    - You prefer smaller file sizes than WAV

    Returns:
        Task ID and MP3 audio information.
    """
    payload: dict = {"audio_id": audio_id}
    if callback_url:
        payload["callback_url"] = callback_url

    result = await client.get_mp3(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Export a song as MIDI"}))
async def suno_get_midi(
    audio_id: Annotated[
        str,
        Field(description="The song ID to get MIDI data for."),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Get MIDI data extracted from a generated song.

    Converts the song's melodic and rhythmic information into MIDI format,
    which can be used in digital audio workstations (DAWs) for further editing.

    Use this when:
    - You want to edit the melody in a DAW
    - You need note-level data from the song
    - You want to recreate the song with different instruments

    Returns:
        Task ID and MIDI data information.
    """
    payload: dict = {"audio_id": audio_id}
    if callback_url:
        payload["callback_url"] = callback_url

    result = await client.get_midi(**payload)
    return format_audio_result(result)
