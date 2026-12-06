"""Install the built ZIP in an isolated Codex catalog and check the installed bytes."""

import argparse
import json
import os
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def verify(archive: Path) -> None:
    with TemporaryDirectory() as temp, ZipFile(archive) as package:
        root = Path(temp)
        package.extractall(root / "market" / "plugin")
        manifest = json.loads(package.read("plugin.json"))
        name = manifest["name"]
        marketplace = "ace-openai-preview"
        catalog = root / "market" / ".agents/plugins/marketplace.json"
        catalog.parent.mkdir(parents=True)
        catalog.write_text(
            json.dumps(
                {
                    "name": marketplace,
                    "plugins": [
                        {
                            "name": name,
                            "source": {"source": "local", "path": "./plugin"},
                            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
                            "category": manifest["extensions"]["com.openai"]["interface"][
                                "category"
                            ],
                        }
                    ],
                }
            )
        )
        env = {**os.environ, "CODEX_HOME": str(root / "codex")}
        Path(env["CODEX_HOME"]).mkdir()
        subprocess.run(
            ["codex", "plugin", "marketplace", "add", str(root / "market")], env=env, check=True
        )
        plugin_id = f"{name}@{marketplace}"
        receipt = json.loads(
            subprocess.check_output(["codex", "plugin", "add", plugin_id, "--json"], env=env)
        )
        if receipt["pluginId"] != plugin_id or receipt["version"] != manifest["version"]:
            raise ValueError(f"Unexpected install receipt: {receipt}")
        installed = Path(receipt["installedPath"])
        for entry in package.namelist():
            if (installed / entry).read_bytes() != package.read(entry):
                raise ValueError(f"Installed content differs: {entry}")
        listing = json.loads(
            subprocess.check_output(["codex", "plugin", "list", "--json"], env=env)
        )
        if not any(
            item["pluginId"] == plugin_id and item["enabled"] for item in listing["installed"]
        ):
            raise ValueError(f"Plugin not enabled: {plugin_id}")
        print(f"Installed and enabled {plugin_id} {receipt['version']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    verify(parser.parse_args().archive)
