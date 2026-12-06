"""MCP hints describe the full operation, including optional outbound callbacks."""

from mcp.types import ToolAnnotations

READ = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=False)
READ_PUBLIC_AUDIO = ToolAnnotations(readOnlyHint=True, destructiveHint=False, openWorldHint=True)
CREATE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)
CREATE_FROM_URL = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=True)
REMOVE = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False)

# Sending a result to a caller-selected URL cannot be undone. A project can
# also remove tracks or overwrite its timeline, depending on the selected action.
WRITE_WITH_CALLBACK = ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=True)
