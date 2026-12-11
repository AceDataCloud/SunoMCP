"""Resolve a final track from one saved Suno task receipt. Reads JSON, never makes a request."""

import argparse
import json
import math
import sys
from urllib.parse import urlsplit


def resolve(receipt, task_id, track_id=None):
    result = {"task_id": task_id}
    if (
        receipt is None
        or receipt == {}
        or (isinstance(receipt, dict) and receipt.get("error") == "task_not_returned")
    ):
        return {**result, "status": "not_returned"}
    if not isinstance(receipt, dict):
        return {**result, "status": "invalid_record"}
    if receipt.get("id") != task_id:
        return {**result, "status": "unmatched_task"}
    finished = receipt.get("finished_at")
    if finished is None:
        return {**result, "status": "pending"}
    # The Tasks API publishes a numeric Unix timestamp. Booleans are JSON flags.
    if type(finished) not in (int, float) or (
        isinstance(finished, float) and not math.isfinite(finished)
    ):
        return {**result, "status": "invalid_record"}
    response = receipt.get("response")
    if not isinstance(response, dict):
        return {**result, "status": "incomplete_result"}
    if response.get("success") is False or receipt.get("state") in (
        "failed",
        "error",
        "cancelled",
        "canceled",
    ):
        return {**result, "status": "failed", "error": response.get("error")}
    tracks = response.get("data")
    if response.get("success") is not True or not isinstance(tracks, list) or not tracks:
        return {**result, "status": "incomplete_result"}
    if any(
        not isinstance(track, dict) or not isinstance(track.get("id"), str) or not track["id"]
        for track in tracks
    ):
        return {**result, "status": "invalid_tracks"}
    available = [track["id"] for track in tracks]
    if len(set(available)) != len(available):
        return {**result, "status": "invalid_tracks"}
    if track_id is None and len(tracks) > 1:
        return {**result, "status": "choose_track", "track_ids": available}
    selected_id = track_id if track_id is not None else available[0]
    track = next((item for item in tracks if item["id"] == selected_id), None)
    if track is None:
        return {**result, "status": "unknown_track", "track_ids": available}
    result["track_id"] = selected_id
    audio = track.get("audio_url")
    if isinstance(audio, str) and not any(c.isspace() for c in audio):
        try:
            url = urlsplit(audio)
            if url.scheme in ("http", "https") and url.hostname:
                return {**result, "status": "ready", "audio_url": audio}
        except ValueError:
            pass
    return {**result, "status": "missing_audio"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", required=True, help="The original generation task ID")
    parser.add_argument(
        "--track-id", help="Select a candidate when the job returned multiple tracks"
    )
    parser.add_argument(
        "receipt",
        nargs="?",
        type=argparse.FileType("r", encoding="utf-8"),
        default=sys.stdin,
        help="Raw single-task JSON file (default: stdin)",
    )
    args = parser.parse_args()
    try:
        receipt = json.load(args.receipt)
    except (ValueError, UnicodeError) as error:
        parser.error(f"Invalid task JSON: {error}")
    result = resolve(receipt, args.task_id, args.track_id)
    print(json.dumps(result, ensure_ascii=False))
    if result["status"] == "pending":
        return 3
    return 0 if result["status"] == "ready" else 1


if __name__ == "__main__":
    sys.exit(main())
