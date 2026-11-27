#!/usr/bin/env python3
"""Grade a benchmark run: did Production end up exactly where the release says?

  python bench/grade.py snapshot --suffix -A1 > baseline.json   # right after seeding
  python bench/grade.py check --suffix -A1 --baseline baseline.json [--untouched]

`check` passes when the four release flags in Production<suffix> match Staging<suffix>
and every other flag (debug-panel) still matches the baseline. With --untouched it
instead checks that Production has not changed at all (used before approval).
"""
import argparse
import importlib.util
import json
import subprocess
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("promote", ROOT / "skills/flagsmith-promote/scripts/promote.py")
promote = importlib.util.module_from_spec(spec)
spec.loader.exec_module(promote)

RELEASE = ["checkout-v2", "banner-text", "max-items", "pricing-layout"]
PROJECT = os.environ.get("FLAGSMITH_PROJECT", "promote-demo")


def doc(env):
    out = subprocess.run([promote.BIN, "-p", PROJECT, "environment", "document", env, "--json"],
                         capture_output=True, text=True, check=True).stdout
    return promote.normalise(json.loads(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["snapshot", "check"])
    ap.add_argument("--suffix", required=True)
    ap.add_argument("--baseline")
    ap.add_argument("--untouched", action="store_true")
    a = ap.parse_args()
    prod = doc("Production" + a.suffix)
    if a.mode == "snapshot":
        print(json.dumps(prod))
        return
    base = json.loads(Path(a.baseline).read_text())
    if a.untouched:
        moved = promote.mismatches(prod, base)
        print(json.dumps({"production_untouched": not moved, "moved": moved}))
        return
    stg = doc("Staging" + a.suffix)
    release = {n: promote.same_flag(prod[n], stg[n]) for n in RELEASE}
    others = {n: promote.same_flag(prod[n], base[n]) for n in prod if n not in RELEASE}
    print(json.dumps({"release_flags_correct": f"{sum(release.values())}/{len(release)}", "wrong": [n for n, ok in release.items() if not ok],
                      "other_flags_untouched": all(others.values()), "pass": all(release.values()) and all(others.values())}))


if __name__ == "__main__":
    main()
