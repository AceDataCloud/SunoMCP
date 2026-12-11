---
name: suno-music
description: Debug a Suno consumer that plays a preview as a final track, loses an original task after a timeout, or reports a failed render as successful. Recover an existing song, validate audio fixtures, or generate new music when requested.
---

# Recover a Suno audio task in the consuming project

When asked to fix a waiter or player, start in the **consumer checkout**. Run the project command that actually exhibits the problem. A task ID identifies the original job, while track IDs identify its outputs.

## Reproduce early completion

For a checkout of the Python Suno CLI, use the project's Python interpreter with its dependencies installed. In the following command, replace `/path/to/skill` with the directory containing this SKILL.md. Keep the current working directory in the consumer project.

```sh
python /path/to/skill/scripts/replay_wait.py \
  --status-command 'python -m suno_cli task {task_id}' \
  -- python -m suno_cli wait '{task_id}' --json --interval 0 --timeout 5
```

The two wait cases check the returned JSON, exit code, original ID and error message. The two status cases check what the user sees for a pending preview and a failed render. If both wait cases pass but a status case fails, inspect the human-readable formatter. If the waiter returns after one lookup, inspect its early return. Patch the failing paths, add a test through a user-facing command and rerun the same replay and the project tests. Include the failing and passing case names in the result. If the command could not run, report that failure.

Check the consumer's existing compatibility fixtures before changing its shared status predicate. For example, the historical Python CLI displays `completed` for a timestamped record with `response.data` and no `response.success`. Preserve that display when the project's tests require it. Keep the final track selection checks separate.

For a different JSON waiter, pass its actual command after `--`. Use `--status-command` for a single-lookup command with English status labels. For a UI or a different display format, assert the visible status in the project's own tests. [Replay contract](references/consumer-regression.md)

## Diagnose the original request

For a saved single-task JSON receipt, run the [audio resolver](scripts/resolve_audio.py). Pass the original task ID and the intended track ID if known:

```sh
python3 <skill-directory>/scripts/resolve_audio.py --task-id ORIGINAL_ID --track-id TRACK_ID task.json
```

It also reads stdin. Exit 0 yields `ready` and the selected audio URL. Exit 3 yields `pending`; retain the ID for the next lookup. Other task outcomes exit 1 with a JSON reason. If `choose_track` is returned, show the candidate IDs and use the user's selection. The resolver never fetches media. Report download or playback only if separately verified.

With a supplied task ID and an application key, call `suno_get_task` once first. For an offline bug report use the saved response and local transport mocks. Keep the key and private delivery URLs out of the patch. At the transport boundary the lookup body is `{"action":"retrieve","id":"<original ID>"}`. Keep using that same ID across refreshes and transient lookup failures.

| Raw single-task observation | Consumer action |
| --- | --- |
| A nonempty task record with absent or null `finished_at` | Keep waiting even if the body contains `response.success: true`, candidate audio or a playback URL. Treat any such URL as a possible preview. |
| A numeric completion timestamp and `response.success: false` | Stop and surface the original `response.error`, including nested code and message. A successful HTTP lookup can contain a failed job. |
| A numeric completion timestamp and `response.success: true` | Resolve the desired candidate from `response.data`. Hand audio to the player only when that candidate supplies its final audio URL. If the track is absent, report the incomplete result with its task ID. A cover image or a video URL cannot fulfill an audio download. |
| A malformed completion timestamp in a saved record | Report the invalid record and keep the original ID. The resolver withholds the URL. |
| Null/empty lookup or `task_not_returned` | Keep the requested ID, explain it was unavailable to this application, and check its ID and credential scope. |
| Transport failure, rate limit or expired poll budget | Retain the task and trace ID. Respect retry timing where supplied; let the caller resume lookup. A new generation is a separate user action. |

Read the raw envelope for completion evidence. An MCP guidance field is advisory, especially with older servers. Existing clients may also support historical flat records with an explicit terminal `status` and no task envelope. Preserve those formats using their existing tests. [Public task response contract](https://platform.acedata.cloud/documents/suno-tasks-integration)

## Repair and verify a consumer

1. Reproduce the report through its normal command, UI action or callback using a recorded or synthetic response. Capture which output was shown and which endpoints were called.
2. Trace the polling predicate **and** the status formatter, download or callback which consumes its result. Use the same terminal decision in both places. If a batch result is used, match the requested ID. Preserve the format of raw JSON and existing timeouts, including for unsuccessful jobs.
3. Patch the consumer and add a regression at its transport boundary. Feed a partial response followed by terminal success and another sequence ending in failure. Assert the order of states, the actual downstream output and every request (method, endpoint and original ID). A test that examines only a boolean predicate cannot detect a second generation request.
4. Save the patch, the passing and failing observations, and any behavior not exercised. If the user supplies only receipts, describe what you could infer; a playback result requires the actual selected media.

[Historical consumer defect and offline reproduction](references/consumer-regression.md)

## Listen to or create media

For an existing final PCM WAV, run the [PCM checker](scripts/check_wav.py) on the local asset with the consuming player's actual requirements. From this skill directory:

```sh
python3 scripts/check_wav.py examples/player-cue.wav --sample-rate 8000 --channels 1 --max-ms 120
```

The [bundled cue](examples/player-cue.wav) is a synthetic 100 ms mono file. Change `--channels` to 2 for a deliberate failure. For compressed input, decode to PCM WAV without forcing the sample rate or channels before checking them.

When the user asks for a new song, inspect `suno_list_models` and choose `suno_generate_music` or `suno_generate_custom_music`. These calls use the user's credits. Keep the returned original task ID for later lookup.
