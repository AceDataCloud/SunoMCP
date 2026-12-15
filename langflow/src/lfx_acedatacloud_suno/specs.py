"""Inputs and public routes for the suno Langflow components."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Field:
    name: str
    label: str
    kind: str = "text"
    default: Any = ""
    required: bool = False
    options: tuple[str, ...] = ()
    info: str = ""


@dataclass(frozen=True)
class Service:
    name: str
    display: str
    path: str
    task_path: str | None
    fields: tuple[Field, ...]
    fixed: tuple[tuple[str, Any], ...] = ()
    advanced: tuple[str, ...] = ()


SERVICES: dict[str, Service] = {
    "suno": Service(
        "suno",
        "Suno",
        "/suno/audios",
        "/suno/tasks",
        (
            Field("prompt", "Prompt", "multiline", required=True),
            Field(
                "model",
                "Model",
                default="chirp-v6",
                options=("chirp-v6", "chirp-v6.1", "chirp-v6.1-wild"),
            ),
            Field("instrumental", "Instrumental", "bool", True),
            Field("duration", "Target duration (seconds)", "int", 10),
        ),
        fixed=(("action", "generate"),),
        advanced=("style", "title", "callback_url", "async"),
    ),
}
