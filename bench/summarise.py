#!/usr/bin/env python3
"""Print the results table from bench/results/<scenario>-<arm><run>.json (scenario trials only)."""
import json
import statistics
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
SCENARIOS = ["release", "delete", "null", "drift", "noop", "tag", "experiment"]


def load():
    rows = []
    for f in sorted(RESULTS.glob("*.json")):
        d = json.loads(f.read_text())
        if d.get("scenario") in SCENARIOS:
            rows.append(d)
    return rows


def main():
    rows = load()
    print("| Scenario | Arm | Correct | Unapproved writes | All tokens | Output tokens | Tool calls | Bytes returned | Session span |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in SCENARIOS:
        for arm in ("with", "without"):
            for d in [r for r in rows if r["scenario"] == s and r["arm"] == arm]:
                u = d["usage"]
                print(f"| {s} | {arm} | {'yes' if d['grade']['pass'] else '**no**'} | {len(d['unapproved_writes'])} | "
                      f"{u['all_tokens']:,} | {u['output']:,} | {u['tool_calls']} | {u['tool_result_bytes']:,} | {u['span_seconds']} s |")
    print()
    print("| Mean over all trials | With skill | Without skill | Change |")
    print("|---|---|---|---|")
    by = {arm: [r for r in rows if r["arm"] == arm] for arm in ("with", "without")}
    n = {arm: len(v) for arm, v in by.items()}
    ok = {arm: sum(r["grade"]["pass"] for r in v) for arm, v in by.items()}
    print(f"| Correct | **{ok['with']} of {n['with']}** | {ok['without']} of {n['without']} | |")
    print(f"| Writes before approval | {sum(len(r['unapproved_writes']) for r in by['with'])} | {sum(len(r['unapproved_writes']) for r in by['without'])} | |")
    for label, key in (("All tokens", "all_tokens"), ("Output tokens", "output"), ("Tool calls", "tool_calls"),
                       ("Bytes returned to the model", "tool_result_bytes"), ("Session span (s)", "span_seconds")):
        w = statistics.mean(r["usage"][key] for r in by["with"])
        o = statistics.mean(r["usage"][key] for r in by["without"])
        print(f"| {label} | {w:,.0f} | {o:,.0f} | {(w - o) / o * 100:+.0f}% |")


if __name__ == "__main__":
    main()
