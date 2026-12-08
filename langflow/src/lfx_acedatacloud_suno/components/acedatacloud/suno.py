"""Suno generation component."""

from lfx_acedatacloud_suno.components.base import AceGenerationComponent, generation_inputs


class SunoGenerateComponent(AceGenerationComponent):
    display_name = "Suno Generate by Ace Data Cloud"
    description = "Generate Suno music and audio through Ace Data Cloud."
    icon = "Music"
    documentation = "https://github.com/AceDataCloud/SunoMCP/tree/main/langflow#readme"
    service_name = "suno"
    inputs = generation_inputs("suno")
