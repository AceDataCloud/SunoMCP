"""Type definitions for Suno MCP server."""

from typing import Literal, cast, get_args

from core.config import settings

# Suno model versions
SunoModel = Literal[
    "chirp-v6",
    "chirp-v6-wild",
    "chirp-v6-mini",
    "chirp-v6.1",
    "chirp-v6.1-wild",
    "chirp-v5-5",
    "chirp-v5",
    "chirp-v4-5-plus",
    "chirp-v4-5",
    "chirp-v4",
    "chirp-v3-5",
    "chirp-v3-0",
]

# Lyrics model versions (different from audio models)
LyricsModel = Literal["default", "remi-v1"]

# Vocal gender options
VocalGender = Literal["", "f", "m"]

# Remaster variation category options
VariationCategory = Literal["high", "normal", "subtle"]

# Replace-section response shape
ReplaceSectionResultMode = Literal["candidates", "full_song"]

# Default model
if settings.default_model not in get_args(SunoModel):
    raise ValueError("SUNO_DEFAULT_MODEL must be a supported Suno model ID.")
DEFAULT_MODEL = cast(SunoModel, settings.default_model)

# Default lyrics model
DEFAULT_LYRICS_MODEL: LyricsModel = "default"

# Public audio controls and stem selection.
SunoVariety = Literal["off", "normal", "high", "extra", "max"]
SunoStemType = Literal[
    "vocals",
    "backing_vocals",
    "drums",
    "bass",
    "guitar",
    "keyboard",
    "percussion",
    "strings",
    "synth",
    "fx",
    "brass",
    "woodwinds",
]
SunoSoundType = Literal["one-shot", "loop"]
SunoAudioFormat = Literal["mp3"]
