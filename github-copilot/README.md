# Suno

![Suno](assets/icon.png)

Catch wrong channel counts, sample rates, excessive duration and truncated PCM in audio playback fixtures. The package also connects to Suno through Ace Data Cloud for original task lookup or a requested new track. [简体中文](README.zh-CN.md)

## Install

```sh
copilot plugin marketplace add AceDataCloud/MCPs
copilot plugin install suno@acedatacloud
```

Ask Copilot to “test the bundled player cue at 8 kHz, mono, at most 120 ms, and then show the failure if our player requires stereo.” The example needs Python 3.10+ and runs offline. It includes a real 100 ms PCM file, a passing command and a deliberately failing assertion. [Skill and fixture checker](skills/suno-music/SKILL.md)

## Validate an existing Suno result

Give Copilot your existing task ID and your player's acceptance criteria. The plugin can look up the original audio, and the checker can validate a locally saved PCM WAV before it enters the repository. When asked to create a track, the generation tools spend Ace credits under your account.

For the live tools, install [uv](https://docs.astral.sh/uv/) for `uvx` and supply your application API key as `ACEDATACLOUD_SUNO_API_TOKEN` in the shell that starts Copilot. Verify options with `suno_list_models`. [Application keys](https://platform.acedata.cloud/console/applications) · [Suno Audio API](https://platform.acedata.cloud/documents/suno-audios)

Maintained by Ace Data Cloud. [Privacy](https://platform.acedata.cloud/privacy) · [Support](mailto:support@acedata.cloud)

## Existing installations

Run `copilot plugin list`. If the old plugin is installed, run `copilot plugin uninstall` with its listed ID (either `suno-by-ace-data-cloud@acedatacloud-suno-copilot` or `suno-by-ace-data-cloud@ace-data-cloud`). Keep your existing environment key, then install `suno@acedatacloud` as shown above. Check `copilot mcp list` for a single `ace-suno` connection.

You can also install from this service repository: add `AceDataCloud/SunoMCP` as a marketplace, then install `suno@acedatacloud-suno-copilot`. Choose one source per profile. [Releases](https://github.com/AceDataCloud/SunoMCP/releases)
