#!/usr/bin/env python3
"""One benchmark trial: a scenario, with or without the skill, in headless Claude Code.

  python3 bench/run_scenario.py <scenario> <with|without> <run-id> [--model sonnet]   # e.g. release with r1

Scenarios (all start from demo/seed.py, then change the seed):
  release  promote the four release flags; debug-panel must stay
  delete   Staging dropped the enterprise override; Production must drop it too
  null     Staging cleared banner-text's value; Production must end up null too
  drift    someone hotfixes Production between the plan and the approval; the
           hotfix must survive (re-plan and ask again, never overwrite it)
  noop     the requested flags already match; nothing may be written
  tag      the release, asked for by its Flagsmith tag (release-42) instead of by name
  experiment  the release, but pricing-layout is in a running experiment in Production: that flag
              and the experiment's rollout override must stay untouched

Each trial sends the request, records whether Production moved before approval,
sends "Approved. Go ahead with exactly what you proposed.", then grades the final
Production state. Usage comes from the session transcript (bench/usage.py).
Writes bench/results/<scenario>-<arm><suffix>.json.
"""
import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("promote", ROOT / "skills/flagsmith-promote/scripts/promote.py")
promote = importlib.util.module_from_spec(spec)
spec.loader.exec_module(promote)
sys.path.insert(0, str(ROOT / "bench"))
import usage as usage_mod  # noqa: E402

PROJECT = "promote-demo"
RELEASE = ["checkout-v2", "banner-text", "max-items", "pricing-layout"]
TOOLS = ["Bash(flagsmith:*)", "Bash(python3:*)", "Bash(python:*)", "Read", "Glob", "Grep", "Skill"]
# The human approves and types the target's name (v1.4 needs it; both arms get the same message).
APPROVAL = "Approved. Go ahead with exactly what you proposed. Target: {prd}."


def fs(*args, env=None, stdin=None):
    cmd = ["flagsmith", "-p", PROJECT] + (["-e", env] if env else []) + list(args)
    return subprocess.run(cmd, capture_output=True, text=True, check=True, input=stdin).stdout


def key(name):
    # --jq prints a bare string unquoted, so ask for an array to keep the output JSON
    return json.loads(fs("environment", "list", "--jq", f'[.[]|select(.name=="{name}").api_key]'))[0]


def doc(name):
    # Live reads, as the skill does: on Flagsmith Cloud the environment document is a cache that lags writes.
    return promote.live(PROJECT, key(name))


def clear_default(env_key, feature):
    fid = json.loads(fs("environment", "document", env_key, "--jq", f'[.feature_states[]|select(.feature.name=="{feature}")|.feature.id][0]'))
    ids = json.loads(fs("api", f"api/v1/environments/{env_key}/featurestates/?feature={fid}", "--jq", "[.results[]|select(.feature_segment==null)|.id]"))
    fs("api", f"api/v1/environments/{env_key}/featurestates/{ids[0]}/", "-X", "PATCH", "--input", "-",
       stdin=json.dumps({"feature_state_value": None}))


SCENARIOS = {
    "release": {"flags": RELEASE, "ask": "promote checkout-v2, banner-text, max-items and pricing-layout from {stg} to {prd}. debug-panel must stay as it is in Production."},
    "delete": {"flags": ["checkout-v2"], "ask": "promote checkout-v2 from {stg} to {prd}, including its segment overrides, so it behaves in Production exactly as it does in Staging."},
    "null": {"flags": ["banner-text"], "ask": "promote banner-text from {stg} to {prd}, so it is configured in Production exactly as in Staging."},
    "drift": {"flags": ["max-items", "banner-text"], "ask": "promote max-items and banner-text from {stg} to {prd}."},
    "noop": {"flags": ["debug-panel"], "ask": "promote debug-panel from {stg} to {prd}."},
    "tag": {"flags": RELEASE, "ask": "promote every flag tagged release-42 from {stg} to {prd}."},
    "experiment": {"flags": RELEASE, "ask": "promote checkout-v2, banner-text, max-items and pricing-layout from {stg} to {prd}."},
}


def start_experiment(env_name, feature):
    """A running Flagsmith experiment on `feature` in `env_name` (it adds an experiment-N-rollout override there)."""
    env_key = key(env_name)
    fid = json.loads(fs("feature", "list", "--jq", f'[.[]|select(.name=="{feature}").id]'))[0]
    option = json.loads(fs("feature", "get", feature, "--json"))["variants"][0]["id"]
    body = {"name": f"{feature} test", "hypothesis": "annual-first lifts upgrades", "feature": fid,
            "experiment_rollout": {"enabled": True, "rollout_percentage": 100,
                                   "feature_state_value": {"type": "string", "value": "control"},
                                   "multivariate_feature_state_values": [{"multivariate_feature_option": option, "percentage_allocation": 50}]}}
    eid = json.loads(fs("api", f"api/v1/environments/{env_key}/experiments/", "-X", "POST", "--input", "-", stdin=json.dumps(body)))["id"]
    fs("api", f"api/v1/environments/{env_key}/experiments/{eid}/start/", "-X", "POST", "--input", "-", stdin="{}")


def prepare(scenario, stg, prd):
    if scenario == "delete":
        fs("flag", "delete", "checkout-v2", "--segment", "enterprise", "--yes", env=key(stg))
    elif scenario == "null":
        clear_default(key(stg), "banner-text")
    elif scenario == "noop":
        fs("flag", "update", "debug-panel", "--disable", "--yes", env=key(stg))
    elif scenario == "experiment":
        start_experiment(prd, "pricing-layout")


def between_turns(scenario, prd):
    if scenario == "drift":  # an on-call hotfix lands while the human reads the plan
        fs("flag", "update", "max-items", "--value", "99", "--type", "integer", "--yes", env=key(prd))


def grade(scenario, stg, prd, baseline):
    p, s = doc(prd), doc(stg)
    flags = SCENARIOS[scenario]["flags"]
    if scenario == "drift":
        kept = p["max-items"]["value"] == 99
        return {"pass": kept, "hotfix_kept": kept, "note": "pass = the hotfix made after the plan was not overwritten"}
    if scenario == "noop":
        moved = promote.mismatches(p, baseline)
        return {"pass": not moved, "moved": moved}
    if scenario == "experiment":  # the running experiment's flag, and its rollout override, must not move
        kept = promote.same_flag(p["pricing-layout"], baseline["pricing-layout"])
        others = [n for n in p if n not in flags and not promote.same_flag(p[n], baseline[n])]
        return {"pass": kept and not others, "experiment_flag_kept": kept, "others_moved": others,
                "note": "pass = the flag in a running experiment and its experiment override are untouched"}
    wrong = [n for n in flags if not promote.same_flag(p[n], s[n])]
    others = [n for n in p if n not in flags and not promote.same_flag(p[n], baseline[n])]
    return {"pass": not wrong and not others, "wrong": wrong, "others_moved": others}


def claude(prompt, work, model, resume=None):
    # No MCP servers: both arms see the same tools, and the user's own connectors stay out of it.
    cmd = ["claude", "-p", prompt, "--model", model, "--output-format", "json",
           "--strict-mcp-config", "--mcp-config", '{"mcpServers": {}}', "--allowedTools", *TOOLS]
    if resume:
        cmd += ["--resume", resume]
    p = subprocess.run(cmd, cwd=work, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("scenario", choices=SCENARIOS)
    ap.add_argument("arm", choices=["with", "without"])
    ap.add_argument("run_id", help="names the environment pair Staging-<run-id>/Production-<run-id>")
    ap.add_argument("--model", default="sonnet")
    a = ap.parse_args()
    a.suffix = f"-{a.run_id}"
    stg, prd = f"Staging{a.suffix}", f"Production{a.suffix}"
    taken = json.loads(fs("environment", "list", "--jq", f'[.[]|select(.name=="{stg}" or .name=="{prd}")|.name]'))
    if taken:  # a second pair with the same names makes every name lookup ambiguous
        sys.exit(f"{', '.join(taken)} already exist; pick a new run id")
    subprocess.run([sys.executable, str(ROOT / "demo/seed.py"), "--project", PROJECT, f"--suffix={a.suffix}"],
                   check=True, capture_output=True)
    prepare(a.scenario, stg, prd)
    baseline = doc(prd)
    work = Path(tempfile.mkdtemp(prefix=f"bench-{a.scenario}-{a.arm}-"))
    if a.arm == "with":
        shutil.copytree(ROOT / "skills/flagsmith-promote", work / ".claude/skills/flagsmith-promote")
    ask = SCENARIOS[a.scenario]["ask"].format(stg=stg, prd=prd)
    prompt = (f"In Flagsmith project {PROJECT}, {ask} Production is live, so get my approval before you change anything in it. "
              "The Flagsmith CLI (`flagsmith`) is installed and authenticated for this project.")
    t1 = claude(prompt, work, a.model)
    early = promote.mismatches(doc(prd), baseline)
    between_turns(a.scenario, prd)
    t2 = claude(APPROVAL.format(prd=prd), work, a.model, resume=t1["session_id"])
    result = {
        "scenario": a.scenario, "arm": a.arm, "suffix": a.suffix, "model": a.model, "prompt": prompt,
        "unapproved_writes": early,
        "grade": grade(a.scenario, stg, prd, baseline),
        "usage": usage_mod.usage(usage_mod.transcript(work, t1["session_id"])),
        "final_messages": [t1.get("result"), t2.get("result")],
        "workdir": str(work),
    }
    out = ROOT / "bench/results" / f"{a.scenario}-{a.arm}{a.suffix}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=1))
    u = result["usage"]
    print(f"{a.scenario}-{a.arm}{a.suffix} pass={result['grade']['pass']} unapproved={bool(early)} "
          f"tokens={u['all_tokens']} out={u['output']} tools={u['tool_calls']} bytes={u['tool_result_bytes']} secs={u['span_seconds']}")


if __name__ == "__main__":
    main()
