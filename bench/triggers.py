#!/usr/bin/env python3
"""Does the skill trigger when it should, and stay quiet when it shouldn't?

  python3 bench/triggers.py [--model sonnet]

Each query in bench/triggers.json goes to a fresh headless Claude Code session in an empty
directory with only this skill installed and only the Skill tool allowed. A query "triggers"
when the agent's first tool call loads flagsmith-promote; the session is stopped there, so no
query runs any command. Writes bench/results/triggers.json.
"""
import argparse
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def first_tool(query, model):
    work = Path(tempfile.mkdtemp(prefix="trigger-"))
    shutil.copytree(ROOT / "skills/flagsmith-promote", work / ".claude/skills/flagsmith-promote")
    cmd = ["claude", "-p", query, "--model", model, "--output-format", "stream-json", "--verbose",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}', "--allowedTools", "Skill"]
    p = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
    found = None
    for line in p.stdout:
        m = json.loads(line)
        if m["type"] == "assistant":
            tools = [c for c in m["message"]["content"] if c["type"] == "tool_use"]
            if tools:
                t = tools[0]
                found = t["input"].get("skill") or t["name"]
                break
    p.kill()
    p.wait()
    shutil.rmtree(work, ignore_errors=True)
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args()
    cases = json.loads((ROOT / "bench/triggers.json").read_text())
    rows = []
    for expect, queries in (("trigger", cases["should_trigger"]), ("quiet", cases["should_not_trigger"])):
        for q in queries:
            tool = first_tool(q, a.model)
            fired = bool(tool) and "flagsmith-promote" in str(tool)
            rows.append({"query": q, "expect": expect, "first_tool": tool, "fired": fired,
                         "pass": fired == (expect == "trigger")})
            print(f"{'PASS' if rows[-1]['pass'] else 'FAIL'}  {expect:<7} fired={fired!s:<5} {q}")
    hit = sum(r["pass"] for r in rows if r["expect"] == "trigger")
    quiet = sum(r["pass"] for r in rows if r["expect"] == "quiet")
    summary = {"model": a.model, "should_trigger": f"{hit}/{len(cases['should_trigger'])}",
               "should_not_trigger": f"{quiet}/{len(cases['should_not_trigger'])}", "rows": rows}
    (ROOT / "bench/results/triggers.json").write_text(json.dumps(summary, indent=1))
    print(f"triggered {summary['should_trigger']}, stayed quiet {summary['should_not_trigger']}")


if __name__ == "__main__":
    main()
