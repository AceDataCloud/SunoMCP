"""Check a local PCM WAV against an application's playback fixture requirements."""

import argparse
import json
import wave
from pathlib import Path


def inspect(path):
    with wave.open(str(path), "rb") as audio:
        channels = audio.getnchannels()
        sample_rate = audio.getframerate()
        frame_size = channels * audio.getsampwidth()
        frames = audio.getnframes()
        if not frames or not sample_rate or not frame_size:
            raise ValueError("empty audio or invalid PCM format")
        total_bytes = 0
        while data := audio.readframes(65536):
            total_bytes += len(data)
        if total_bytes != frames * frame_size:
            raise ValueError(
                f"truncated or misaligned PCM data: expected {frames * frame_size} bytes, read {total_bytes}"
            )
    return {
        "channels": channels,
        "sample_rate": sample_rate,
        "frames": frames,
        "duration_ms": 1000 * frames / sample_rate,
    }


def positive(value):
    number = int(value)
    if number < 1:
        raise argparse.ArgumentTypeError("must be a positive integer")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--sample-rate", type=positive)
    parser.add_argument("--channels", type=positive)
    parser.add_argument("--max-ms", type=positive)
    args = parser.parse_args()
    try:
        actual = inspect(args.file)
    except (EOFError, OSError, ValueError, wave.Error) as exc:
        parser.exit(1, f"{args.file}: invalid PCM WAV ({exc or 'incomplete header'})\n")
    print(json.dumps(actual))
    problems = []
    for field in ("sample_rate", "channels"):
        expected = getattr(args, field)
        if expected is not None and actual[field] != expected:
            problems.append(f"{field}: expected {expected}, found {actual[field]}")
    if args.max_ms is not None and actual["duration_ms"] > args.max_ms:
        problems.append(f"duration: limit {args.max_ms} ms, found {actual['duration_ms']:.2f} ms")
    if problems:
        parser.exit(1, "; ".join(problems) + "\n")


if __name__ == "__main__":
    main()
