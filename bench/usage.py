#!/usr/bin/env python3
"""Sum a Claude Code session's real usage from its transcript.

  python bench/usage.py <workdir> <session_id>

`claude -p --output-format json` only reports the final segment of a turn when
the agent waited on a background task, so it undercounts. The transcript has
every API call. Assistant messages can span several lines with the same id, so
each id is counted once (its last usage block).
"""
import json
from datetime import datetime
import sys
from pathlib import Path


def transcript(workdir, session_id):
    slug = "".join(c if c.isalnum() else "-" for c in str(Path(workdir).resolve()))
    return Path.home() / ".claude" / "projects" / slug / f"{session_id}.jsonl"


def usage(path):
    calls, tools, stamps = {}, 0, []
    for line in path.read_text().splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if row.get("timestamp") and row.get("type") in ("user", "assistant"):
            stamps.append(row["timestamp"])
        msg = row.get("message") or {}
        if row.get("type") != "assistant" or not msg.get("usage"):
            continue
        calls[msg.get("id") or len(calls)] = msg["usage"]
        tools += sum(1 for c in msg.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use")
    total = {"api_calls": len(calls), "tool_calls": tools, "input_uncached": 0, "cache_write": 0, "cache_read": 0, "output": 0}
    for u in calls.values():
        total["input_uncached"] += u.get("input_tokens", 0)
        total["cache_write"] += u.get("cache_creation_input_tokens", 0)
        total["cache_read"] += u.get("cache_read_input_tokens", 0)
        total["output"] += u.get("output_tokens", 0)
    total["all_tokens"] = total["input_uncached"] + total["cache_write"] + total["cache_read"] + total["output"]
    if stamps:  # agent time across both turns, excluding the wait for the human between them
        ts = sorted(datetime.fromisoformat(s.replace("Z", "+00:00")) for s in stamps)
        gaps = [(b - a).total_seconds() for a, b in zip(ts, ts[1:])]
        total["agent_seconds"] = round(sum(gaps) - max(gaps, default=0))
    return total


if __name__ == "__main__":
    print(json.dumps(usage(transcript(sys.argv[1], sys.argv[2]))))
