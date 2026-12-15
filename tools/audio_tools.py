"""Audio generation tools for Suno API."""

from typing import Annotated, Any

from pydantic import Field

from core.client import client
from core.server import mcp
from core.tool_annotations import WRITE_WITH_CALLBACK
from core.types import (
    DEFAULT_MODEL,
    ReplaceSectionResultMode,
    SunoModel,
    SunoVariety,
    VariationCategory,
    VocalGender,
)
from core.utils import format_audio_result


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Generate music"}))
async def suno_generate_music(
    prompt: Annotated[
        str,
        Field(
            description="Description of the music to generate. Be descriptive about genre, mood, instruments, and theme. Examples: 'A happy birthday song with acoustic guitar', 'Epic orchestral battle music with dramatic choir', 'Chill lo-fi hip hop beat for studying'"
        ),
    ],
    model: Annotated[
        SunoModel,
        Field(
            description="Suno V6 model. Use chirp-v6 for general creation, chirp-v6-wild for experimentation, or chirp-v6-mini for quick iterations."
        ),
    ] = DEFAULT_MODEL,
    instrumental: Annotated[
        bool,
        Field(
            description="If true, generate instrumental music without vocals. Default is false (with vocals)."
        ),
    ] = False,
    variation_category: Annotated[
        VariationCategory | None,
        Field(description="Variation category for remastering. Use the remaster tool to apply it."),
    ] = None,
    variety: Annotated[
        SunoVariety | None, Field(description="Result diversity: off, normal, high, extra, or max.")
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the audio is generated."
        ),
    ] = None,
) -> str:
    """Generate AI music from a text prompt using Suno's Inspiration Mode.

    This is the simplest way to create music - just describe what you want and Suno
    will automatically generate appropriate lyrics, melody, style, and arrangement.

    Use this when:
    - You want quick music generation with minimal input
    - You don't have specific lyrics in mind
    - You want Suno to be creative with the arrangement

    For full control over lyrics and style, use suno_generate_custom_music instead.

    Returns:
        Task ID and generated audio information including URLs, title, lyrics, and duration.
    """
    payload: dict = {
        "action": "generate",
        "prompt": prompt,
        "model": model,
        "instrumental": instrumental,
        "callback_url": callback_url,
    }

    if variation_category:
        payload["variation_category"] = variation_category

    if variety is not None:
        payload["variety"] = variety
    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(
        update={"title": "Generate music with custom lyrics"}
    )
)
async def suno_generate_custom_music(
    lyric: Annotated[
        str,
        Field(
            description="Song lyrics with section markers. Use [Verse], [Chorus], [Pre-Chorus], [Bridge], [Outro], [Intro] to structure the song. Example:\n[Verse 1]\nWalking down the empty street\nRain is falling at my feet\n\n[Chorus]\nBut I keep moving on\nUntil the break of dawn. Leave empty when using lyric_prompt to auto-generate lyrics."
        ),
    ] = "",
    title: Annotated[
        str,
        Field(description="Title of the song. Keep it concise and memorable."),
    ] = "",
    style: Annotated[
        str,
        Field(
            description="Music style description. Be specific about genre, mood, tempo, and instruments. Examples: 'upbeat pop rock, energetic drums, electric guitar', 'acoustic folk, gentle, fingerpicking', 'dark electronic, synthwave, 80s retro'"
        ),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(
            description="Suno V6 model. Use chirp-v6 for general creation, chirp-v6-wild for experimentation, or chirp-v6-mini for quick iterations."
        ),
    ] = DEFAULT_MODEL,
    instrumental: Annotated[
        bool,
        Field(
            description="If true, generate instrumental version (lyrics will be ignored). Default is false."
        ),
    ] = False,
    lyric_prompt: Annotated[
        str | None,
        Field(
            description="Prompt text for auto-generating lyrics. Only used when custom is true and lyric is empty."
        ),
    ] = None,
    negative_tags: Annotated[
        str,
        Field(
            description="Styles or genres to exclude in custom mode (custom=true). The API currently sets no fixed character limit, but overly long content may still fail; keep it concise. Examples: 'heavy metal, screaming', 'autotune, electronic'"
        ),
    ] = "",
    vocal_gender: Annotated[
        VocalGender,
        Field(
            description="Preferred vocal gender. 'f' for female, 'm' for male, empty string for AI to decide."
        ),
    ] = "",
    variation_category: Annotated[
        VariationCategory | None,
        Field(description="Variation category for remastering. Use the remaster tool to apply it."),
    ] = None,
    weirdness: Annotated[
        float | None,
        Field(
            description="Advanced parameter for custom mode. Controls how unusual/experimental the generation is."
        ),
    ] = None,
    style_influence: Annotated[
        float | None,
        Field(
            description="Advanced parameter for custom mode. Controls how strongly the style prompt influences the generation."
        ),
    ] = None,
    duration: Annotated[
        int | None,
        Field(
            description="Target length in whole seconds (10-360). Only generate uses duration; the model may ignore this target. Actual length comes from the result.",
            ge=10,
            le=360,
        ),
    ] = None,
    audio_weight: Annotated[
        float | None, Field(ge=0, le=1, description="Audio influence; 0 is a valid explicit value.")
    ] = None,
    max_mode: Annotated[
        bool | None,
        Field(
            description="Enable enhanced generation with a higher API price. Omitted/false keeps normal pricing."
        ),
    ] = None,
    variety: Annotated[
        SunoVariety | None, Field(description="Result diversity: off, normal, high, extra, or max.")
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the audio is generated."
        ),
    ] = None,
) -> str:
    """Generate AI music with full control over lyrics, title, and style (Custom Mode).

    This gives you complete creative control over the song. You provide the lyrics
    with section markers, and Suno generates the melody and arrangement.

    Use this when:
    - You have specific lyrics you want to use
    - You want precise control over the music style
    - You need a specific song title
    - You want to specify vocal gender
    - You want the API to auto-generate lyrics from a prompt (use lyric_prompt)
    - You need a specific track length (use duration)

    For quick generation without writing lyrics, use suno_generate_music instead.

    Returns:
        Task ID and generated audio information including URLs, title, lyrics, and duration.
    """
    payload: dict[str, Any] = {
        "action": "generate",
        "custom": True,
        "lyric": lyric,
        "title": title,
        "model": model,
        "instrumental": instrumental,
        "callback_url": callback_url,
    }

    if lyric_prompt is not None:
        payload["lyric_prompt"] = lyric_prompt
    if style:
        payload["style"] = style
    if negative_tags:
        payload["negative_tags"] = negative_tags
    if vocal_gender and vocal_gender in ("f", "m"):
        payload["vocal_gender"] = vocal_gender
    if variation_category:
        payload["variation_category"] = variation_category
    if weirdness is not None:
        payload["weirdness"] = weirdness
    if style_influence is not None:
        payload["style_influence"] = style_influence
    if duration is not None:
        payload["duration"] = duration

    for key, value in {
        "audio_weight": audio_weight,
        "max_mode": max_mode,
        "variety": variety,
    }.items():
        if value is not None:
            payload[key] = value
    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Extend a song"}))
async def suno_extend_music(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the audio to extend. This is the 'id' field from a previous generation result."
        ),
    ],
    lyric: Annotated[
        str,
        Field(
            description="Lyrics for the extended section. Use section markers like [Verse], [Chorus], [Bridge], [Outro]. The extension will continue from where the original song left off."
        ),
    ],
    continue_at: Annotated[
        float,
        Field(
            description="Positive continuation boundary in seconds; fractional seconds are preserved. Lyrics only affect new content after this boundary, not the source before it.",
            gt=0,
        ),
    ],
    style: Annotated[
        str,
        Field(
            description="Music style for the extension. Leave empty to maintain the original style, or specify to change the style mid-song."
        ),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Model version to use for the extension."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the extension is complete."
        ),
    ] = None,
) -> str:
    """Extend an existing song from a specific timestamp with new lyrics.

    This allows you to continue a previously generated song, adding new sections
    like additional verses, a bridge, or an outro.

    Use this when:
    - A generated song is too short and you want to add more
    - You want to add a bridge or outro to an existing song
    - You're building a longer song piece by piece

    After extending multiple times, use suno_concat_music to merge all segments.

    Returns:
        Task ID and the extended audio information.
    """
    payload = {
        "action": "extend",
        "audio_id": audio_id,
        "lyric": lyric,
        "continue_at": continue_at,
        "custom": True,
        "model": model,
        "callback_url": callback_url,
    }

    if style:
        payload["style"] = style

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Create a song cover"}))
async def suno_cover_music(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the audio to create a cover of. This is the 'id' field from a previous generation."
        ),
    ],
    prompt: Annotated[
        str,
        Field(
            description="Description of how you want the cover to sound. Examples: 'acoustic unplugged version', 'jazz lounge style', '80s synthwave remix'"
        ),
    ] = "",
    style: Annotated[
        str,
        Field(
            description="Target music style for the cover. Examples: 'jazz, smooth, saxophone', 'acoustic folk, gentle guitar', 'electronic dance, high energy'"
        ),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Model version to use for the cover."),
    ] = DEFAULT_MODEL,
    audio_weight: Annotated[
        float | None,
        Field(
            description="Advanced parameter for cover operations. Controls how much the original audio influences the cover generation."
        ),
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the cover is complete."
        ),
    ] = None,
    persona_id: Annotated[
        str | None,
        Field(
            description=(
                "Persona ID for a specified-voice cover. For private voices from suno_create_voice, "
                "first upload the source with the same persona_id in suno_upload_audio, then use "
                "suno_upload_cover with its returned audio_id. Keep all steps on the same service "
                "channel; vocal_gender is not required and cannot replace the voice ID."
            ),
        ),
    ] = None,
) -> str:
    """Create a cover or remix version of an existing song in a different style.

    This generates a new version of a song with a different arrangement, genre,
    or mood while keeping the core melody and lyrics.

    Use this when:
    - You want to hear a song in a different genre
    - You want an acoustic/unplugged version of an electronic song
    - You want to remix a song with a different vibe

    Returns:
        Task ID and the cover audio information.
    """
    payload: dict = {
        "action": "cover",
        "audio_id": audio_id,
        "model": model,
        "callback_url": callback_url,
    }

    if prompt:
        payload["prompt"] = prompt
    if style:
        payload["style"] = style
    if audio_weight is not None:
        payload["audio_weight"] = audio_weight
    if persona_id is not None:
        payload["persona_id"] = persona_id

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Join song segments"}))
async def suno_concat_music(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the LAST segment of an extended song chain. Suno will automatically find and merge all connected segments."
        ),
    ],
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the concatenation is complete."
        ),
    ] = None,
) -> str:
    """Concatenate extended song segments into a single complete audio file.

    After extending a song multiple times with suno_extend_music, use this tool
    to merge all the segments into one continuous audio file.

    Use this when:
    - You've extended a song one or more times
    - You want a single audio file instead of multiple segments
    - You're ready to finalize a long-form composition

    Returns:
        Task ID and the concatenated audio information with the full song.
    """
    result = await client.generate_audio(
        action="concat",
        audio_id=audio_id,
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Generate music with a persona"})
)
async def suno_generate_with_persona(
    audio_id: Annotated[
        str,
        Field(description="ID of a reference audio to base the generation on."),
    ],
    persona_id: Annotated[
        str,
        Field(
            description="ID of the persona to use. Get this from suno_create_persona tool. The persona defines the vocal style and characteristics."
        ),
    ],
    prompt: Annotated[
        str,
        Field(
            description="Description of the music to generate. The persona's voice will be applied to this new song."
        ),
    ],
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when the audio is generated."
        ),
    ] = None,
) -> str:
    """Generate music using a saved artist persona for consistent vocal style.

    This allows you to maintain a consistent voice/singing style across multiple
    songs by using a previously saved persona.

    Use this when:
    - You want multiple songs with the same vocal style
    - You're creating an album or series with consistent vocals
    - You found a voice you like and want to reuse it

    First create a persona with suno_create_persona, then use its ID here.

    Returns:
        Task ID and generated audio information with the persona's voice applied.
    """
    result = await client.generate_audio(
        action="artist_consistency",
        audio_id=audio_id,
        persona_id=persona_id,
        prompt=prompt,
        model=model,
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Remaster a song"}))
async def suno_remaster_music(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the audio to remaster. This is the 'id' field from a previous generation."
        ),
    ],
    variation_category: Annotated[
        VariationCategory,
        Field(
            description="Remaster variation intensity: 'high' for maximum variation, 'normal' (default) for balanced, or 'subtle' for minimal changes."
        ),
    ] = "normal",
    model: Annotated[
        SunoModel | None,
        Field(description="Existing remaster preset ID. Omit for new requests."),
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Remaster an existing song to improve audio quality.

    Takes a previously generated song and applies audio remastering to enhance
    clarity, dynamics, and overall sound quality.

    Use this when:
    - You want to improve the audio quality of a generated song
    - You need a polished, production-ready version

    Returns:
        Task ID and the remastered audio information.
    """
    result = await client.generate_audio(
        action="remaster",
        audio_id=audio_id,
        variation_category=variation_category,
        **({"model": model} if model is not None else {}),
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Separate a song into stems"})
)
async def suno_stems_music(
    audio_id: Annotated[
        str,
        Field(description="ID of the audio to separate into stems."),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Separate a song into individual stems (vocals and instruments).

    Splits the audio into separate tracks for vocals and instrumentals,
    useful for remixing, karaoke, or isolating specific parts. Successful stems
    requests cost 0.56 Credits each, with vocals and accompaniment billed together.
    Discounts follow the actual bill; failed requests are not charged.
    all_stems and extract_stem have their own prices.

    Use this when:
    - You want to separate vocals from instrumentals
    - You need individual stem tracks for mixing
    - You want to create a karaoke version

    Returns:
        Task ID and stem separation results with individual track URLs.
    """
    result = await client.generate_audio(
        action="stems",
        audio_id=audio_id,
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Replace a song section"}))
async def suno_replace_section(
    audio_id: Annotated[
        str,
        Field(
            description="Complete source song's audio ID, not a task ID. For another edit, use the selected full-song result's id and recheck its duration and timestamps."
        ),
    ],
    replace_section_start: Annotated[
        float,
        Field(
            ge=0, description="Required start time in seconds, at least 0; fractions are preserved."
        ),
    ],
    replace_section_end: Annotated[
        float,
        Field(
            description="Required end time in seconds, greater than start and no later than source duration."
        ),
    ],
    lyric: Annotated[
        str | None,
        Field(
            description="Local new lyrics for the selected interval, not the whole song. For lyric edits, also set prompt to the same local text; full_song output does not require full-song lyrics."
        ),
    ] = None,
    style: Annotated[
        str,
        Field(description="Music style for the replaced section."),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
    result_mode: Annotated[
        ReplaceSectionResultMode,
        Field(
            validation_alias="replace_section_result_mode",
            description=(
                "full_song (default) returns two complete songs without another concat; length may change. "
                "candidates returns two unmerged clips; select a candidate's id for concat."
            ),
        ),
    ] = "full_song",
    negative_tags: Annotated[
        str,
        Field(
            description="Styles or genres to exclude from the replacement; keep concise. No fixed API character limit."
        ),
    ] = "",
    prompt: Annotated[
        str | None,
        Field(
            description="Local new lyrics for the selected interval, preferably the same text as lyric. Not an inspiration or style description; does not guarantee word-for-word singing."
        ),
    ] = None,
) -> str:
    """Replace a specific time range in a song with new generated content.

    Supply local new lyrics, preferably matching lyric and prompt. Lyric-only
    requests remain supported. Listen to the source and use suno_get_timing to
    select complete phrases; match the local line count, length and rhythm.
    Default full_song returns two complete songs without another concat, but
    length may change and later sections may shift. duration cannot lock an edit.
    Returned lyric is metadata, not a transcript, and may be empty. Listen to
    both results to check new words and transitions; success is not proof of
    lyric fidelity. For another edit, use the selected full-song id and recheck
    its timestamps. More polling cannot change a completed result.

    Use this when:
    - A specific section of a song needs improvement
    - You want to change lyrics in the middle of a song
    - You want to replace a verse or chorus with something different

    Returns:
        Task ID plus two complete songs by default, or two unmerged clips in candidates mode.
    """
    if replace_section_start < 0 or replace_section_end <= replace_section_start:
        raise ValueError(
            "replace_section_end must be greater than a nonnegative replace_section_start"
        )

    payload: dict = {
        "action": "replace_section",
        "audio_id": audio_id,
        "replace_section_start": replace_section_start,
        "replace_section_end": replace_section_end,
        "model": model,
        "callback_url": callback_url,
    }

    payload["replace_section_result_mode"] = result_mode
    if negative_tags:
        payload["negative_tags"] = negative_tags
    if lyric:
        payload["lyric"] = lyric
        payload["custom"] = True
    if prompt is not None:
        payload["prompt"] = prompt
    if style:
        payload["style"] = style

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Extend uploaded audio"}))
async def suno_upload_extend(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the uploaded audio to extend. Must be an audio uploaded via suno_upload_audio."
        ),
    ],
    lyric: Annotated[
        str,
        Field(description="Lyrics for the extension section."),
    ],
    continue_at: Annotated[
        float,
        Field(
            gt=0,
            description="Positive continuation boundary in seconds; fractional seconds are preserved.",
        ),
    ],
    style: Annotated[
        str,
        Field(description="Music style for the extension."),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Extend an uploaded audio (your own music) with new AI-generated content.

    Similar to suno_extend_music but works with audio you uploaded via
    suno_upload_audio. Allows you to add new sections to your own music.

    Use this when:
    - You uploaded your own music and want to extend it
    - You want to add AI-generated sections to your existing recordings

    Returns:
        Task ID and the extended audio information.
    """
    payload: dict = {
        "action": "upload_extend",
        "audio_id": audio_id,
        "lyric": lyric,
        "continue_at": continue_at,
        "custom": True,
        "model": model,
        "callback_url": callback_url,
    }

    if style:
        payload["style"] = style

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Create a cover of uploaded audio"})
)
async def suno_upload_cover(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the uploaded audio to create a cover of. Must be an audio uploaded via suno_upload_audio."
        ),
    ],
    style: Annotated[
        str,
        Field(description="Target music style for the cover."),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    audio_weight: Annotated[
        float | None,
        Field(
            description="Advanced parameter for cover operations. Controls how much the original audio influences the cover generation."
        ),
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
    persona_id: Annotated[
        str | None,
        Field(
            description=(
                "Persona ID for a specified-voice cover. Private voices require the audio_id "
                "returned by suno_upload_audio with this same persona_id in standard mode. "
                "Keep voice creation, upload and cover on the same service channel. "
                "No extra vocal_gender is needed; gender cannot replace the voice ID."
            ),
        ),
    ] = None,
) -> str:
    """Create an AI cover of an uploaded audio (your own music).

    Similar to suno_cover_music but works with audio you uploaded via
    suno_upload_audio. Re-arranges your music in a different style.

    Use this when:
    - You uploaded your own music and want a cover in a different style
    - You want to hear your song re-interpreted by AI

    Returns:
        Task ID and the cover audio information.
    """
    payload: dict = {
        "action": "upload_cover",
        "audio_id": audio_id,
        "model": model,
        "callback_url": callback_url,
    }

    if style:
        payload["style"] = style
    if audio_weight is not None:
        payload["audio_weight"] = audio_weight
    if persona_id is not None:
        payload["persona_id"] = persona_id

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Create a song mashup"}))
async def suno_mashup_music(
    mashup_audio_ids: Annotated[
        list[str],
        Field(
            min_length=2,
            max_length=2,
            description="Exactly two audio IDs to mash up together.",
        ),
    ],
    prompt: Annotated[
        str,
        Field(
            description="Required creative direction for blending the tracks, such as the desired arrangement, mood, and balance between sources."
        ),
    ],
    style: Annotated[
        str,
        Field(description="Optional target music style for the mashup."),
    ] = "",
    title: Annotated[
        str,
        Field(description="Optional title for the mashup."),
    ] = "",
    instrumental: Annotated[
        bool,
        Field(description="If true, generate an instrumental mashup without vocals."),
    ] = False,
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Create a musical mashup by blending multiple songs together.

    Combines elements from multiple generated songs into a single cohesive
    mashup track. Different from lyrics mashup - this blends the actual audio.

    Use this when:
    - You want to blend two or more songs together musically
    - You're creating a DJ-style mashup
    - You want to combine melodies from different songs

    Returns:
        Task ID and the mashup audio information.
    """
    payload: dict[str, Any] = {
        "action": "mashup",
        "mashup_audio_ids": mashup_audio_ids,
        "prompt": prompt,
        "instrumental": instrumental,
        "model": model,
        "callback_url": callback_url,
    }
    if style:
        payload["style"] = style
    if title:
        payload["title"] = title

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Separate all song stems"}))
async def suno_all_stems_music(
    audio_id: Annotated[
        str,
        Field(description="ID of the audio to separate into all individual stems."),
    ],
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Separate a song into all individual stems (vocals, bass, drums, other instruments).

    Splits the audio into multiple separate tracks for all components,
    providing more granular stem separation than suno_stems_music. The service may
    return two same-named sets of 12 stems without metadata that distinguishes the sets;
    both sets are preserved so no audio is silently discarded.

    Use this when:
    - You need full multi-track stem separation
    - You want individual instrument tracks for remixing
    - You need bass, drums, and other instrument tracks separately

    Returns:
        Task ID and all stem separation results with individual track URLs.
    """
    result = await client.generate_audio(
        action="all_stems",
        audio_id=audio_id,
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(
        update={"title": "Generate music with a vocal persona"}
    )
)
async def suno_generate_with_persona_vox(
    audio_id: Annotated[
        str,
        Field(description="ID of a reference audio to base the generation on."),
    ],
    persona_id: Annotated[
        str,
        Field(
            description="ID of the persona to use for the VOX generation. Get this from suno_create_persona or suno_create_voice tool."
        ),
    ],
    prompt: Annotated[
        str,
        Field(
            description="Description of the music to generate. The persona's voice will be applied to this new song."
        ),
    ],
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Generate music using a saved artist persona with VOX-specific consistency.

    Similar to suno_generate_with_persona but uses the artist_consistency_vox action,
    which is optimized for vocal consistency with a persona.

    Use this when:
    - You want multiple songs with the same vocal style using VOX mode
    - You need stricter vocal consistency than suno_generate_with_persona provides
    - You're creating content with a specific voice persona

    First create a persona with suno_create_persona or suno_create_voice, then use its ID here.

    Returns:
        Task ID and generated audio information with the persona's voice applied.
    """
    result = await client.generate_audio(
        action="artist_consistency_vox",
        audio_id=audio_id,
        persona_id=persona_id,
        prompt=prompt,
        model=model,
        callback_url=callback_url,
    )
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(
        update={"title": "Add accompaniment to uploaded audio"}
    )
)
async def suno_underpainting(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the uploaded audio to add accompaniment to. Must be uploaded via suno_upload_audio."
        ),
    ],
    underpainting_start: Annotated[
        float,
        Field(description="Start time in seconds for adding accompaniment. Default is 0."),
    ] = 0.0,
    underpainting_end: Annotated[
        float | None,
        Field(
            description="End time in seconds for adding accompaniment. Must be less than total song duration."
        ),
    ] = None,
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Add AI-generated accompaniment/instrumental background to uploaded audio.

    Takes your uploaded vocal track and adds an AI-generated instrumental
    accompaniment beneath it (underpainting = adding music under vocals).

    Use this when:
    - You have a vocal recording and want to add music behind it
    - You want to give an acapella track a full musical arrangement
    - You need to add instrumental backing to existing vocals

    Returns:
        Task ID and the audio with accompaniment added.
    """
    payload: dict = {
        "action": "underpainting",
        "audio_id": audio_id,
        "underpainting_start": underpainting_start,
        "model": model,
        "callback_url": callback_url,
    }

    if underpainting_end is not None:
        payload["underpainting_end"] = underpainting_end

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Add vocals to an instrumental"})
)
async def suno_overpainting(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the uploaded audio to add vocals to. Must be uploaded via suno_upload_audio."
        ),
    ],
    overpainting_start: Annotated[
        float,
        Field(description="Start time in seconds for adding vocals. Default is 0."),
    ] = 0.0,
    overpainting_end: Annotated[
        float | None,
        Field(
            description="End time in seconds for adding vocals. Must be less than total song duration."
        ),
    ] = None,
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Add AI-generated vocals to uploaded instrumental audio.

    Takes your uploaded instrumental track and adds AI-generated vocals
    on top of it (overpainting = painting vocals over the music).

    Use this when:
    - You have an instrumental track and want to add vocals
    - You want to give background music a singing voice
    - You need to add vocal melody to existing music

    Returns:
        Task ID and the audio with vocals added.
    """
    payload: dict = {
        "action": "overpainting",
        "audio_id": audio_id,
        "overpainting_start": overpainting_start,
        "model": model,
        "callback_url": callback_url,
    }

    if overpainting_end is not None:
        payload["overpainting_end"] = overpainting_end

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(update={"title": "Add samples to uploaded audio"})
)
async def suno_samples_music(
    audio_id: Annotated[
        str,
        Field(
            description="ID of the uploaded audio to add samples to. Must be uploaded via suno_upload_audio."
        ),
    ],
    samples_start: Annotated[
        float,
        Field(ge=0, description="Sample interval start in seconds, at least 0. Default is 0."),
    ] = 0.0,
    samples_end: Annotated[
        float | None,
        Field(
            description="Required sample interval end in seconds, greater than start and no later than source duration."
        ),
    ] = None,
    model: Annotated[
        SunoModel,
        Field(description="Model version to use."),
    ] = DEFAULT_MODEL,
    callback_url: Annotated[
        str | None,
        Field(description="Webhook callback URL for asynchronous notifications."),
    ] = None,
) -> str:
    """Add AI-generated samples to uploaded audio.

    Takes your uploaded audio and adds AI-generated musical samples
    within the specified time range.

    Use this when:
    - You want to add sample loops or motifs to existing music
    - You need to enhance a track with additional musical elements
    - You want to add AI-generated samples to a specific section

    Returns:
        Task ID and the audio with samples added.
    """
    if samples_end is None or samples_start < 0 or samples_end <= samples_start:
        raise ValueError(
            "samples_end is required and must be greater than a nonnegative samples_start"
        )

    payload: dict = {
        "action": "samples",
        "audio_id": audio_id,
        "samples_start": samples_start,
        "model": model,
        "callback_url": callback_url,
    }

    if samples_end is not None:
        payload["samples_end"] = samples_end

    result = await client.generate_audio(**payload)
    return format_audio_result(result)


@mcp.tool(
    annotations=WRITE_WITH_CALLBACK.model_copy(
        update={"title": "Generate music from audio references"}
    )
)
async def suno_generate_inspo(
    audio_urls: Annotated[
        list[str],
        Field(
            description="1 to 4 publicly accessible reference audio URLs used as inspiration. Suno extracts stylistic ideas from these tracks (rather than copying them) to create a brand-new song. Tip: avoid well-known catalog recordings, which may be rejected by Suno's copyright check.",
            min_length=1,
            max_length=4,
        ),
    ],
    prompt: Annotated[
        str,
        Field(
            description="Optional lyrics or creative brief for the new song. Leave empty to let Suno write its own lyrics."
        ),
    ] = "",
    title: Annotated[
        str,
        Field(description="Optional title of the song."),
    ] = "",
    style: Annotated[
        str,
        Field(
            description="Optional music style tags. Examples: 'acoustic, folk, warm', 'lo-fi, chill, instrumental'"
        ),
    ] = "",
    model: Annotated[
        SunoModel,
        Field(description="Suno model version to use for the inspired generation."),
    ] = DEFAULT_MODEL,
    audio_weight: Annotated[
        float | None,
        Field(
            description="How strongly the reference audios influence the result, 0 to 1. Higher means closer to the references' vibe."
        ),
    ] = None,
    callback_url: Annotated[
        str | None,
        Field(
            description="Webhook callback URL for asynchronous notifications. When provided, the API will call this URL when generation completes."
        ),
    ] = None,
    instrumental: Annotated[
        bool | None, Field(description="Generate instrumental music without lyrics.")
    ] = None,
    persona_id: Annotated[
        str | None,
        Field(
            description="Voice ID, not an audio ID. Availability with Inspo depends on the service channel."
        ),
    ] = None,
    custom: Annotated[
        bool | None, Field(description="Enable custom mode; use lyric or lyric_prompt for lyrics.")
    ] = None,
    lyric: Annotated[
        str | None, Field(description="Lyrics in custom mode; ignored for instrumental generation.")
    ] = None,
    lyric_prompt: Annotated[
        str | None,
        Field(description="Auto-lyric prompt, only when custom=true and lyric is empty."),
    ] = None,
) -> str:
    """Generate brand-new music inspired by 1 to 4 reference audios (Suno Inspo / 灵感创作).

    Unlike a cover, inspo does not reproduce the source tracks - it draws stylistic
    inspiration from them and composes a fresh song guided by your prompt and style tags.

    Use this when:
    - You have reference tracks whose vibe you want to riff on
    - You want a new song "in the style of" some audio you provide

    Returns:
        Task ID and generated audio information including URLs, title, lyrics, and duration.
    """
    payload: dict = {
        "action": "inspo",
        "audio_urls": audio_urls,
        "model": model,
        "callback_url": callback_url,
    }

    if prompt:
        payload["prompt"] = prompt
    if title:
        payload["title"] = title
    if style:
        payload["style"] = style
    if audio_weight is not None:
        payload["audio_weight"] = audio_weight
    for key, value in {
        "instrumental": instrumental,
        "persona_id": persona_id,
        "custom": custom,
        "lyric": lyric,
        "lyric_prompt": lyric_prompt,
    }.items():
        if value is not None:
            payload[key] = value

    result = await client.generate_audio(**payload)
    return format_audio_result(result)
