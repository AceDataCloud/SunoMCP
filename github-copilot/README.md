# Suno

![Suno](assets/icon.png)

Debug a player or CLI that returns a Suno preview too early. Trace an existing task through polling, final track selection and error handling. The package also checks local audio fixtures and supports requested music generation. [简体中文](README.zh-CN.md)

## Install

```sh
copilot plugin marketplace add AceDataCloud/MCPs
copilot plugin install suno@acedatacloud
```

## Reproduce an early download in your project

In the consuming repository, enter this slash command in Copilot CLI:

```text
/suno:suno-music Our wait command sometimes ships a preview. Reproduce the failure, fix the waiter and its human-readable status, and rerun the checks.
```

For a manual check, run this from your project environment with the Suno CLI on PATH. Set `SUNO_SKILL` to the installed directory containing the skill's SKILL.md.

```sh
python3 "$SUNO_SKILL/scripts/replay_wait.py" \
  --status-command 'suno task {task_id}' \
  -- suno wait '{task_id}' --json --interval 0 --timeout 5
```

The two wait cases replay a preview followed by a final track or a failed render. The two status cases call the display command separately. An early return, a lost error or a misleading status exits 1 with the failing case. All four passing exits 0. No account is needed. [Using a source checkout or your own CLI](skills/suno-music/SKILL.md#reproduce-early-completion)

## Recover an existing song

Already have a receipt? From the skill directory, run `python3 scripts/resolve_audio.py --task-id ORIGINAL_ID task.json`. A pending receipt returns exit 3 without a URL. A completed two-track job returns the available IDs. Run it again with `--track-id TRACK_ID` to get that track's final audio URL. The command reads the file locally. [Audio resolver](skills/suno-music/scripts/resolve_audio.py)

Give Copilot the original task ID and, if known, the desired track ID. It can check whether the selected track has final audio or the task is still running, failed, or inaccessible. For a saved PCM WAV, the skill also includes a player-format checker. [Task recovery and WAV example](skills/suno-music/SKILL.md)

For the live tools, install [uv](https://docs.astral.sh/uv/) for `uvx` and supply your application API key as `ACEDATACLOUD_SUNO_API_TOKEN` in the shell that starts Copilot. New music generation spends credits. Check available models with `suno_list_models`. [Application keys](https://platform.acedata.cloud/console/applications) · [Suno Audio API](https://platform.acedata.cloud/documents/suno-audios)

Maintained by Ace Data Cloud. [Privacy](https://platform.acedata.cloud/privacy) · [Support](mailto:support@acedata.cloud)

## Existing installations

Run `copilot plugin list`. If the old plugin is installed, run `copilot plugin uninstall` with its listed ID (either `suno-by-ace-data-cloud@acedatacloud-suno-copilot` or `suno-by-ace-data-cloud@ace-data-cloud`). Keep your existing environment key, then install `suno@acedatacloud` as shown above. Check `copilot mcp list` for a single `ace-suno` connection.

You can also install from this service repository: add `AceDataCloud/SunoMCP` as a marketplace, then install `suno@acedatacloud-suno-copilot`. Choose one source per profile. [Releases](https://github.com/AceDataCloud/SunoMCP/releases)
