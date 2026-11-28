#!/usr/bin/env python3
"""Write video/src/bench.json from bench/results (the same trials as bench/RESULTS.md)."""
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bench"))
import summarise  # noqa: E402

rows = summarise.load()
out = {}
for arm in ("with", "without"):
    r = [x for x in rows if x["arm"] == arm]
    out[arm] = {"n": len(r), "correct": sum(x["grade"]["pass"] for x in r),
                **{k: round(statistics.mean(x["usage"][k] for x in r)) for k in ("all_tokens", "tool_calls", "tool_result_bytes", "span_seconds")}}
# The failures as bench/RESULTS.md describes them.
out["failures"] = ["release and tag: copied defaults, skipped segment overrides, reported success",
                   "experiment: changed a flag inside a running experiment",
                   "drift: overwrote the on-call hotfix",
                   "noop: read \"Approved\" as leave to switch on debug-panel"]
(ROOT / "video/src/bench.json").write_text(json.dumps(out, indent=1))
print(out)
