"""Probe NVIDIA's streaming function calls with synthetic data and no Docker."""

import argparse
import getpass
import json
import os
from pathlib import Path
import sys
import time
import urllib.error
import urllib.request


ENDPOINT = "https://integrate.api.nvidia.com/v1/chat/completions"
DEFAULT_MODEL = "nvidia/nemotron-3.5-super-vl-120b-a12b"
EXPECTED = {"path": "probe.txt", "text": "sample"}
ENV_FILE = Path(__file__).with_name(".env")


def api_key():
    key = os.environ.get("NVIDIA_API_KEY", "").strip()
    if key:
        return key
    if ENV_FILE.is_file():
        for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
            name, sep, value = line.partition("=")
            if sep and name.strip() == "NVIDIA_API_KEY":
                return value.strip()
    return ""


def read_tool_calls(lines):
    """Reassemble streamed tool-call fragments without retaining reasoning."""
    calls = {}
    finish_reason = None
    for line in lines:
        if not line.startswith(b"data:"):
            continue
        data = line[5:].strip()
        if data == b"[DONE]":
            break
        event = json.loads(data)
        if "error" in event:
            raise ValueError("endpoint returned a stream error")
        for choice in event.get("choices", ()):
            if choice.get("finish_reason") is not None:
                finish_reason = choice["finish_reason"]
            for fragment in (choice.get("delta") or {}).get("tool_calls") or ():
                call = calls.setdefault(fragment["index"], {"name": "", "arguments": ""})
                function = fragment.get("function") or {}
                for field in call:
                    call[field] += function.get(field) or ""
    return list(calls.values()), finish_reason


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=DEFAULT_MODEL, help="NVIDIA catalog model ID")
    args = parser.parse_args()
    key = api_key()
    if not key and sys.stdin.isatty():
        key = getpass.getpass("NVIDIA API key (hidden): ").strip()
    if not key:
        parser.error("NVIDIA_API_KEY is absent; add it to ple-lab/.env or set it in your environment")

    payload = {
        "model": args.model,
        "messages": [{
            "role": "user",
            "content": "Call write_file once with path probe.txt and text sample. "
            "Do not merely describe the action.",
        }],
        "tools": [{
            "type": "function",
            "function": {
                "name": "write_file",
                "description": "Request writing text to a file",
                "parameters": {
                    "type": "object",
                    "properties": {"path": {"type": "string"}, "text": {"type": "string"}},
                    "required": ["path", "text"],
                    "additionalProperties": False,
                },
            },
        }],
        "max_tokens": 1024,
        "stream": True,
    }
    request = urllib.request.Request(
        ENDPOINT,
        data=json.dumps(payload).encode(),
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    started = time.monotonic()
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            calls, finish_reason = read_tool_calls(response)
        good_call = (
            len(calls) == 1
            and calls[0]["name"] == "write_file"
            and json.loads(calls[0]["arguments"]) == EXPECTED
            and finish_reason == "tool_calls"
        )
    except urllib.error.HTTPError as exc:
        print(f"FAIL: NVIDIA returned HTTP {exc.code}. No automatic retries.", file=sys.stderr)
        return 1
    except (OSError, ValueError, TypeError, KeyError):
        print("FAIL: request failed or response was malformed.", file=sys.stderr)
        return 1
    elapsed = time.monotonic() - started
    if not good_call:
        print(f"FAIL: expected one matching tool call; got {len(calls)} "
              f"(finish={finish_reason!r}, {elapsed:.1f}s).", file=sys.stderr)
        return 1
    print(f"PASS: {args.model} streamed the expected write_file call ({elapsed:.1f}s).")
    print("Synthetic probe only: no file was written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
