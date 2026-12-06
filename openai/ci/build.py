"""Assemble one service's portable OpenAI plugin from its synchronized files."""

import argparse
import hashlib
import json
import re
import struct
from pathlib import Path
from urllib.parse import urlsplit
from zipfile import ZipFile, ZipInfo


def validate_listing(manifest: dict, icon: bytes) -> None:
    """Check the public listing fields the portable schema leaves to the host."""
    interface = manifest["extensions"]["com.openai"]["interface"]
    limits = {
        "displayName": 30,
        "shortDescription": 30,
        "longDescription": 4000,
        "developerName": 80,
    }
    for key, limit in limits.items():
        text = interface[key]
        if not isinstance(text, str) or not text.strip() or len(text) > limit:
            raise ValueError(f"{key} must contain 1 to {limit} characters")
    summary = manifest["description"]
    if not isinstance(summary, str) or not summary.strip() or len(summary) > 4000:
        raise ValueError("Provide a package description of at most 4000 characters")
    if not interface["category"].strip():
        raise ValueError("A public listing needs a category")
    for key in ("websiteURL", "supportURL", "privacyPolicyURL", "termsOfServiceURL"):
        url = interface[key]
        parts = urlsplit(url)
        if (
            len(url) > 1024
            or parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
        ):
            raise ValueError(f"{key} must be an HTTPS URL without embedded credentials")
    prompts = interface.get("defaultPrompt", [])
    prompts = [prompts] if isinstance(prompts, str) else prompts
    if (
        len(prompts) > 3
        or len(set(prompts)) != len(prompts)
        or any(not prompt.strip() or len(prompt) > 128 for prompt in prompts)
    ):
        raise ValueError("Use at most three distinct starter prompts of up to 128 characters")
    if len(manifest.get("keywords", [])) > 25:
        raise ValueError("Public submissions allow up to 25 keywords")
    if interface["logo"] != "./assets/icon.png" or interface["composerIcon"] != interface["logo"]:
        raise ValueError("Listing and composer icons must reference the bundled service artwork")
    if not icon.startswith(b"\x89PNG\r\n\x1a\n") or icon[12:16] != b"IHDR" or len(icon) < 24:
        raise ValueError("Expected the service PNG icon")
    width, height = struct.unpack_from(">II", icon, 16)
    if width != height or not 48 <= width <= 4096 or len(icon) > 5 * 1024**2:
        raise ValueError("Listing PNG must be square, 48–4096 pixels, and at most 5 MiB")


def build(service: Path, output: Path) -> Path:
    source = service / "openai"
    manifest = json.loads((source / "plugin.json").read_bytes())
    name, version = manifest["name"], manifest["version"]
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
        raise ValueError(f"Invalid plugin name: {name}")
    if not re.fullmatch(r"[1-9]\d{3}\.[1-9]\d{0,3}\.(0|[1-9]\d*)", version):
        raise ValueError("Expected a YYYY.MDD.build plugin version (e.g. 2026.1206.0)")

    servers = json.loads((source / "mcp.json").read_bytes())["mcpServers"]
    ((alias, server),) = servers.items()
    published = json.loads((service / "server.json").read_bytes())["remotes"]
    registered_urls = {remote["url"] for remote in published if remote["type"] == "streamable-http"}
    auth = {"type": "oauth", "client": {"mode": "dcr"}, "baseScopes": ["mcp:access"]}
    if (
        server["url"] != f"https://{alias}.mcp.acedata.cloud/mcp"
        or server["url"] not in registered_urls
        or server.get("headers")
        or server["type"] != "streamable-http"
        or server["extensions"] != {"com.openai": {"auth": auth}}
    ):
        raise ValueError("Expected one hosted Ace MCP with OAuth dynamic client registration")

    validate_listing(manifest, (service / "vscode/icon.png").read_bytes())
    files = {
        "plugin.json": source / "plugin.json",
        "mcp.json": source / "mcp.json",
        "README.md": source / "README.md",
        "assets/icon.png": service / "vscode/icon.png",
        "LICENSE": service / "LICENSE",
    }
    output.mkdir(parents=True, exist_ok=True)
    archive = output / f"{name}-{version}.zip"
    # ZipInfo fixes timestamps; stored entries also reproduce across zlib versions.
    with ZipFile(archive, "w") as package:
        for entry, path in sorted(files.items()):
            info = ZipInfo(entry)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            package.writestr(info, path.read_bytes())
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    archive.with_suffix(".zip.sha256").write_text(f"{digest}  {archive.name}\n")
    return archive


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("service", type=Path, help="Service directory or synchronized repo root")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(build(args.service, args.output))
