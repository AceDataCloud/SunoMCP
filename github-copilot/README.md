# Suno for GitHub Copilot

Catch wrong channel counts, sample rates, excessive duration and truncated PCM in audio playback fixtures. The package also connects to Suno through Ace Data Cloud for original task lookup or a requested new track. [简体中文](README.zh-CN.md)

## Install

```sh
copilot plugin marketplace add AceDataCloud/SunoMCP
copilot plugin install suno-by-ace-data-cloud@acedatacloud-suno-copilot
```

Ask Copilot to “test the bundled player cue at 8 kHz, mono, at most 120 ms, and then show the failure if our player requires stereo.” The example needs Python 3.10+ and runs offline. It includes a real 100 ms PCM file, a passing command and a deliberately failing assertion. [Skill and fixture checker](skills/suno-music/SKILL.md)

## Validate an existing Suno result

Give Copilot your existing task ID and your player's acceptance criteria. The plugin can look up the original audio, and the checker can validate a locally saved PCM WAV before it enters the repository. When asked to create a track, the generation tools spend Ace credits under your account.

For the live tools, install [uv](https://docs.astral.sh/uv/) for `uvx` and supply your application API key as `ACEDATACLOUD_SUNO_API_TOKEN` in the shell that starts Copilot. Verify options with `suno_list_models`. [Application keys](https://platform.acedata.cloud/console/applications) · [Suno Audio API](https://platform.acedata.cloud/documents/suno-audios)

## Existing installations

If you installed `suno-by-ace-data-cloud@ace-data-cloud`, uninstall that plugin from the old marketplace before installing the repository version. Retain your existing environment key. Check `copilot plugin list` and `copilot mcp list` for one Suno plugin and one `ace-suno` connection. [Source releases](https://github.com/AceDataCloud/SunoMCP/releases)
