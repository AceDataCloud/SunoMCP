---
name: suno-music
description: Validate audio playback fixtures in web, game or mobile repositories with a local PCM WAV check. Use when debugging sample-rate, channel-count, duration or truncated-file regressions, or when retrieving an existing Suno audio task for a fixture.
---

# Test an audio playback fixture

Read the consuming application's audio configuration or test assertions. Identify its expected sample rate, channel count and duration limit. From this skill directory run the [PCM WAV checker](scripts/check_wav.py) on a local fixture. It reads the PCM payload, prints measured values and returns a failing exit status for a mismatch or incomplete data.

```sh
python3 scripts/check_wav.py examples/player-cue.wav --sample-rate 8000 --channels 1 --max-ms 120
```

The [bundled cue](examples/player-cue.wav) is a locally synthesized 100 ms mono tone for testing. Run the same command with `--channels 2` to reproduce a failing stereo expectation. In the user's repository, use the actual fixture and the player's requirements. Keep failed assertions visible and report the checked path and measurements. For a compressed file, decode to PCM WAV before checking; for example, use `ffmpeg -i input.mp3 -c:a pcm_s16le output.wav`. Leave rate and channel arguments unset when inspecting the original.

When the user supplies an existing Suno task, call `suno_get_task` with the same task ID. Use a completed audio result from that task, download it only to the user's chosen destination, and then run the local check. Pending, partial or failed tasks cannot certify a playable fixture. A signed delivery URL is transient and should stay out of version control.

When users explicitly request a new track, use `suno_list_models` to check options and choose `suno_generate_music` or `suno_generate_custom_music` as appropriate. These calls use the user's Ace credits. Retain the returned original task ID for status and retrieval. The local checker and example require only Python.
