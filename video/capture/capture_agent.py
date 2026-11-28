#!/usr/bin/env python3
"""Record a real agent session for the demo video.

  python3 video/capture/capture_agent.py <scenario> <run-id> [--model sonnet]
  python3 video/capture/capture_agent.py tag cloud --project "My first project" --pair Staging-demo,Production-demo

Same setup as bench/run_scenario.py (fresh seed, same prompt, same tools, the
skill installed), but asks Claude Code for stream-json so every tool call and
its output is kept with a timestamp. Writes video/public/capture/<scenario>.json:
the turns, each a list of events {t, kind, text}, plus the final Production check.
The video replays these events; nothing in them is written by hand.
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bench"))
import run_scenario as bench  # noqa: E402


def stream(prompt, work, model, resume=None):
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "stream-json", "--verbose",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}', "--allowedTools", *bench.TOOLS]
    if resume:
        cmd += ["--resume", resume]
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=work, stdout=subprocess.PIPE, text=True, stdin=subprocess.DEVNULL)
    events, sid = [], None
    for line in p.stdout:
        t = round(time.time() - t0, 2)
        m = json.loads(line)
        sid = m.get("session_id", sid)
        if m["type"] == "assistant":
            for c in m["message"]["content"]:
                if c["type"] == "text" and c["text"].strip():
                    events.append({"t": t, "kind": "say", "text": c["text"]})
                elif c["type"] == "tool_use":
                    i = c["input"]
                    text = i.get("command") or i.get("skill") or i.get("file_path") or json.dumps(i)
                    events.append({"t": t, "kind": "tool", "tool": c["name"], "text": text})
        elif m["type"] == "user":
            for c in m["message"].get("content", []):
                if isinstance(c, dict) and c.get("type") == "tool_result":
                    out = c["content"] if isinstance(c["content"], str) else "".join(x.get("text", "") for x in c["content"])
                    events.append({"t": t, "kind": "out", "text": out, "error": bool(c.get("is_error"))})
        elif m["type"] == "result":
            events.append({"t": t, "kind": "end", "usage": m.get("usage"), "secs": round(m.get("duration_ms", 0) / 1000, 1)})
    p.wait()
    return sid, events


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=bench.SCENARIOS)
    ap.add_argument("run_id")
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--project", default=bench.PROJECT)
    ap.add_argument("--pair", help="use this existing source,target pair instead of seeding one (Flagsmith Cloud's Free plan allows one project)")
    a = ap.parse_args()
    bench.PROJECT = a.project
    if a.pair:
        stg, prd = a.pair.split(",")
    else:
        suffix = f"-{a.run_id}"
        stg, prd = f"Staging{suffix}", f"Production{suffix}"
        subprocess.run([sys.executable, str(ROOT / "demo/seed.py"), "--project", bench.PROJECT, f"--suffix={suffix}"],
                       check=True, capture_output=True)
    bench.prepare(a.scenario, stg, prd)
    baseline = bench.doc(prd)
    work = Path(tempfile.mkdtemp(prefix=f"capture-{a.scenario}-"))
    shutil.copytree(ROOT / "skills/flagsmith-promote", work / ".claude/skills/flagsmith-promote")
    ask = bench.SCENARIOS[a.scenario]["ask"].format(stg=stg, prd=prd)
    prompt = (f"In Flagsmith project \"{bench.PROJECT}\", {ask} Production is live, so get my approval before you change anything in it. "
              "The Flagsmith CLI (`flagsmith`) is installed and authenticated for this project.")
    sid, turn1 = stream(prompt, work, a.model)
    early = bench.promote.mismatches(bench.doc(prd), baseline)
    bench.between_turns(a.scenario, prd)
    approval = bench.APPROVAL.format(prd=prd)
    _, turn2 = stream(approval, work, a.model, resume=sid)
    result = {
        "scenario": a.scenario, "model": a.model, "source": stg, "target": prd,
        "turns": [{"user": prompt, "events": turn1}, {"user": approval, "events": turn2}],
        "unapproved_writes": early,
        "grade": bench.grade(a.scenario, stg, prd, baseline),
        "usage": bench.usage_mod.usage(bench.usage_mod.transcript(work, sid)),
        "workdir": str(work), "project": bench.PROJECT,
    }
    out = ROOT / "video/public/capture" / f"{a.scenario}-{a.run_id}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1))
    print(out, "pass", result["grade"]["pass"], "tokens", result["usage"]["all_tokens"])


if __name__ == "__main__":
    main()
