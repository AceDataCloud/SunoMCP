"""Langflow Extension for Ace Data Cloud."""

import json
from pathlib import Path

__version__ = json.loads(Path(__file__).with_name("extension.json").read_text())["version"]
