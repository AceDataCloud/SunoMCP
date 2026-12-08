"""Suno task reader."""

from lfx_acedatacloud_suno.components.base import AceTaskComponent, task_inputs


class SunoRetrieveTaskComponent(AceTaskComponent):
    display_name = "Suno Retrieve Task by Ace Data Cloud"
    description = "Query the same Suno task through Ace Data Cloud without another paid generation."
    icon = "Music"
    documentation = "https://github.com/AceDataCloud/SunoMCP/tree/main/langflow#readme"
    service_name = "suno"
    inputs = task_inputs("suno")
