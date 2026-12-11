# A real consumer that returned early

In the December 1 snapshot of Ace's Python CLI, `suno wait` treated a nonempty `response` as completion. Its human-readable task table repeated the same check. A caller could receive a processing response on stdout and still get exit code zero. The underlying commands already support single/batch shapes, raw JSON and a timeout; compare those behaviors before changing either entry point. [Pinned wait implementation](https://github.com/AceDataCloud/Clis/blob/2783fe235a5bdc33ea80ad830bea04cb215d5aa6/suno/suno_cli/commands/task.py) · [Task presentation](https://github.com/AceDataCloud/Clis/blob/2783fe235a5bdc33ea80ad830bea04cb215d5aa6/suno/suno_cli/core/output.py) · [Subsequent CLI fix](https://github.com/AceDataCloud/Clis/pull/1058)

### Run a different consumer

Pass an executable and its arguments after `--` to [the replay tool](../scripts/replay_wait.py). The consumer must read `ACEDATACLOUD_API_BASE_URL` for its service root. The script replaces `{task_id}` in its arguments with a fresh ID, sets a dummy API token and serves only lookups on loopback. Use a short polling interval. The wait command must write the full terminal receipt as JSON to stdout and exit successfully on a successful render. On render failure it must write the terminal JSON, include the service's error message on stderr, and exit unsuccessfully. To check the CLI table too, pass `--status-command 'suno task {task_id}'` before `--`. The two independent lookups expect a pending label and a failed label on stdout. The checker accepts English labels; for localized status displays, use assertions in your UI tests.

### Reproduce a callback or UI bug

To reproduce it in a test, have the client's retrieve operation return these records in order for one ID:

```json
[
  {"id":"original","finished_at":null,"response":{"success":true,"data":[{"audio_url":"https://example.invalid/preview"}]}},
  {"id":"original","finished_at":123,"response":{"success":false,"error":{"code":"render_failed","message":"render did not finish"}}}
]
```

Assert that the first lookup keeps the caller waiting and the second exits unsuccessfully with the original error. Repeat the test omitting `finished_at` from the first record. Assert that only the original ID was retrieved and generation was never called. Supply a successful final response in a separate test so that a fix that waits forever cannot pass. For existing CLI JSON output, compare the whole terminal record with the fixture.

An earlier missing-task bug also returned an empty dictionary for a lookup with no record. Later versions of the service MCP preserve the requested ID and distinguish a missing record from a failed render. [Missing-task regression](https://github.com/AceDataCloud/MCPs/pull/1111)
