#!/usr/bin/env python3
"""Promote Flagsmith flag configuration from one environment to another, safely.

  plan      read both environments, print the exact changes, save a run      (read-only)
  rehearse  apply the plan to a throwaway clone of the target, verify it,
            roll it back, verify again, delete the clone                    (writes to clone only)
  apply     write the approved plan to the target, then verify it           (needs --approve TOKEN)
  rollback  put the target back to the plan's snapshot                       (needs --approve TOKEN)
  cleanup   delete leftover promote-rehearsal-* clones

Everything goes through the Flagsmith CLI (`flagsmith`, or $FLAGSMITH_BIN).
Stdout stays short on purpose; full detail lands in .flagsmith-promote/<run>/.
Exit codes: 0 ok, 1 CLI or verification failure, 2 bad usage, 3 refused for safety.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

BIN = os.environ.get("FLAGSMITH_BIN", "flagsmith")
RUNS = Path(".flagsmith-promote")
CLONE_PREFIX = "promote-rehearsal-"
MAX_PROBES = 8  # each probe costs 3 evaluate calls during rehearsal
CALLS = {"n": 0, "t0": time.time()}


class Refused(Exception):
    """A safety check said no. Exit 3."""


class Failed(Exception):
    """The CLI or a verification step failed. Exit 1."""


class Usage(Exception):
    """Bad input. Exit 2."""


# --- CLI ------------------------------------------------------------------


def cli(args, project=None, env=None, write=False, as_json=True):
    cmd = [BIN] + (["-p", project] if project else []) + (["-e", env] if env else []) + args
    if write:
        cmd.append("--yes")
    if as_json:
        cmd.append("--json")
    CALLS["n"] += 1
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        # The CLI prints its whole usage text after an error; only the first line is signal.
        first = next((line for line in (p.stderr + p.stdout).splitlines() if line.strip()), "no output")
        raise Failed(f"flagsmith {' '.join(args)}: {first.strip()}")
    return json.loads(p.stdout) if as_json and p.stdout.strip() else p.stdout


def footer(next_step=""):
    took = time.time() - CALLS["t0"]
    print(f"{'next: ' + next_step + '  ' if next_step else ''}[{CALLS['n']} CLI calls, {took:.0f}s]")


# --- model ----------------------------------------------------------------
# A normalised flag: {"type", "enabled", "value", "weights": {variant: pct},
#                     "overrides": [{"segment", "enabled", "value", "weights"}]}
# Overrides are kept in priority order; the priority numbers themselves are noise.


def _state(fs):
    weights = {}
    for mv in fs.get("multivariate_feature_state_values") or []:
        opt = mv["multivariate_feature_option"]
        weights[opt.get("key") or str(opt["id"])] = mv["percentage_allocation"]
    return {"enabled": fs["enabled"], "value": fs.get("feature_state_value"), "weights": weights}


def normalise(doc):
    flags, prio = {}, {}
    for fs in doc["feature_states"]:
        if fs.get("feature_segment") is None:
            flags[fs["feature"]["name"]] = {"type": fs["feature"]["type"], **_state(fs), "overrides": []}
    for seg in doc["project"]["segments"]:
        for fs in seg.get("feature_states") or []:
            name = fs["feature"]["name"]
            prio.setdefault(name, []).append((fs["feature_segment"]["priority"], {"segment": seg["name"], **_state(fs)}))
    for name, items in prio.items():
        flags[name]["overrides"] = [o for _, o in sorted(items, key=lambda x: (x[0] is None, x[0]))]
    return flags


def identity_override_counts(doc):
    counts = {}
    for ident in doc.get("identity_overrides") or []:
        for fs in ident.get("identity_features") or []:
            counts[fs["feature"]["name"]] = counts.get(fs["feature"]["name"], 0) + 1
    return counts


def same_weights(a, b):
    return all(a.get(k, 0) == b.get(k, 0) for k in set(a) | set(b))


def same_state(a, b):
    return a["enabled"] == b["enabled"] and a["value"] == b["value"] and type(a["value"]) is type(b["value"]) \
        and same_weights(a["weights"], b["weights"])


def same_flag(a, b):
    return same_state(a, b) and len(a["overrides"]) == len(b["overrides"]) and all(
        x["segment"] == y["segment"] and same_state(x, y) for x, y in zip(a["overrides"], b["overrides"]))


def effective(src, dst, warnings, name):
    """The state we can actually reach with the CLI. It cannot clear a value back to null."""
    want = json.loads(json.dumps(src))
    pairs = [(want, dst)] + [(o, next((d for d in dst["overrides"] if d["segment"] == o["segment"]), None))
                             for o in want["overrides"]]
    for w, d in pairs:
        if w["value"] is None and d is not None and d["value"] is not None:
            w["value"] = d["value"]
            where = f"override {w['segment']}" if "segment" in w else "default"
            warnings.append(f"{name} {where}: source value is empty and the CLI cannot clear one; target keeps {d['value']!r}")
    return want


# --- diff -----------------------------------------------------------------


def fmt(v):
    return json.dumps(v)


def value_args(v):
    if v is None:
        return []
    if isinstance(v, bool):
        return ["--value", "true" if v else "false", "--type", "boolean"]
    if isinstance(v, int):
        return ["--value", str(v), "--type", "integer"]
    return ["--value", str(v), "--type", "string"]


def weight_args(w, ref):
    keys = sorted(set(w) | set(ref))
    pct = lambda x: str(int(x)) if float(x).is_integer() else str(x)  # noqa: E731
    return ["--weight", ",".join(f"{k}={pct(w.get(k, 0))}" for k in keys)]


def state_changes(want, have, base, label):
    """Ops that move one flag state (default or one override) from `have` to `want`."""
    ops, seg = [], (["--segment", want["segment"]] if "segment" in want else [])
    if have is None or want["enabled"] != have["enabled"] or want["value"] != have["value"] \
            or type(want["value"]) is not type(have["value"]):
        bits = []
        if have is None:
            bits.append("on" if want["enabled"] else "off")
        elif want["enabled"] != have["enabled"]:
            bits.append(f"{'off' if have is None or not have['enabled'] else 'on'} -> {'on' if want['enabled'] else 'off'}")
        if have is not None and (want["value"] != have["value"] or type(want["value"]) is not type(have["value"])):
            bits.append(f"value {fmt(have['value'])} -> {fmt(want['value'])}")
        elif have is None and want["value"] is not None:
            bits.append(f"value {fmt(want['value'])}")
        ops.append((label + " " + ", ".join(bits),
                    base + seg + ["--enable" if want["enabled"] else "--disable"] + value_args(want["value"])))
    if want["weights"] and not same_weights(want["weights"], have["weights"] if have else {}):
        ref = have["weights"] if have else {}
        bits = ", ".join(f"{k} {ref.get(k, 0)} -> {want['weights'].get(k, 0)}" for k in sorted(set(want["weights"]) | set(ref))
                         if ref.get(k, 0) != want["weights"].get(k, 0))
        ops.append((f"{label} weights {bits}", base + seg + weight_args(want["weights"], ref)))
    return ops


def diff(want_all, have_all, features):
    """Ops (in execution order) that turn `have` into `want` for the named features."""
    ops = []
    for name in features:
        want, have = want_all[name], have_all[name]
        upd = ["flag", "update", name]
        for desc, cmd in state_changes(want, have, upd, "default"):
            ops.append({"feature": name, "desc": desc, "cmd": cmd})
        have_by = {o["segment"]: o for o in have["overrides"]}
        want_by = {o["segment"]: o for o in want["overrides"]}
        for o in want["overrides"]:
            label = ("+ override " if o["segment"] not in have_by else "override ") + o["segment"]
            for desc, cmd in state_changes(o, have_by.get(o["segment"]), upd, label):
                ops.append({"feature": name, "desc": desc, "cmd": cmd})
        for o in have["overrides"]:
            if o["segment"] not in want_by:
                ops.append({"feature": name, "desc": f"- override {o['segment']}",
                            "cmd": ["flag", "delete", name, "--segment", o["segment"]]})
        # A new override always lands at the lowest priority, so simulate that and fix the order after.
        order = [o["segment"] for o in have["overrides"] if o["segment"] in want_by] + \
                [o["segment"] for o in want["overrides"] if o["segment"] not in have_by]
        target = [o["segment"] for o in want["overrides"]]
        if len(target) > 1 and order != target:
            ops.append({"feature": name, "desc": "reorder " + " > ".join(target), "cmd": ["flag", "reorder", name] + target})
    return ops


def expected(src_eff, dst, features):
    return {n: (src_eff[n] if n in features else dst[n]) for n in dst}


def mismatches(live, want):
    bad = [n for n in want if n not in live or not same_flag(live[n], want[n])]
    return bad


# --- probes (synthetic users that exercise every segment involved) ---------


def satisfy(rule):
    traits = {}
    conds = rule.get("conditions") or []
    subs = rule.get("rules") or []
    if rule["type"] == "ANY":
        for c in conds:
            t = cond_traits(c)
            if t:
                return t
        for r in subs:
            t = satisfy(r)
            if t is not None:
                return t
        return None
    if rule["type"] == "ALL":
        for c in conds:
            t = cond_traits(c)
            if t is None:
                return None
            traits.update(t)
        for r in subs:
            t = satisfy(r)
            if t is None:
                return None
            traits.update(t)
        return traits
    return None  # NONE rules: no cheap witness


def cond_traits(c):
    prop = c.get("property_") or c.get("property")
    if c.get("operator") == "EQUAL":
        return {prop: c["value"]}
    if c.get("operator") == "IN":
        return {prop: str(c["value"]).split(",")[0].strip()}
    return None


def build_probes(doc, flags, features):
    rules = {s["name"]: s.get("rules") or [] for s in doc["project"]["segments"]}
    witness = {}
    for seg, rs in rules.items():
        t = {}
        for r in rs:
            part = satisfy(r)
            if part is None:
                t = None
                break
            t.update(part)
        witness[seg] = t
    probes, skipped = [("promote-probe-nobody", {})], set()
    involved = []
    for n in features:
        segs = [o["segment"] for o in flags["src"][n]["overrides"]] + [o["segment"] for o in flags["dst"][n]["overrides"]]
        involved.append(list(dict.fromkeys(segs)))
    for segs in involved:
        for s in segs:
            if witness.get(s) is None:
                skipped.add(s)
            elif not any(p[0] == f"promote-probe-{s}" for p in probes):
                probes.append((f"promote-probe-{s}", witness[s]))
    for segs in involved:  # pairs catch priority mistakes: a user in two segments
        ok = [s for s in segs if witness.get(s)]
        if len(ok) > 1:
            a, b = ok[0], ok[1]
            merged = {**witness[a], **witness[b]}
            if len(merged) == len(witness[a]) + len(witness[b]):
                pid = f"promote-probe-{a}+{b}"
                if not any(p[0] == pid for p in probes):
                    probes.append((pid, merged))
    return probes[:MAX_PROBES], sorted(skipped)


def evaluate(project, env, probe):
    pid, traits = probe
    args = ["evaluate", "--identity", pid]
    for k, v in traits.items():
        args += ["--trait", f"{k}={v}"]
    flags = cli(args, project, env)["flags"]  # {"$schema": ..., "flags": {name: {enabled, value, reason}}}
    return {name: (r["enabled"], r.get("value")) for name, r in flags.items()}


def compare_probes(project, probes, src_key, before_key_evals, after_key, features, types):
    """Selected flags must resolve like the source; every other flag must not move."""
    unexpected = []
    for probe in probes:
        src = evaluate(project, src_key, probe)
        after = evaluate(project, after_key, probe)
        before = before_key_evals[probe[0]]
        for name in after:
            want = src.get(name) if name in features else before.get(name)
            got = after[name]
            if want is None:
                continue
            if types.get(name) == "MULTIVARIATE":  # variant buckets hash per environment; compare on/off only
                want, got = want[0], got[0]
            if want != got:
                unexpected.append(f"{probe[0]}: {name} {got} expected {want}")
    return unexpected


# --- run storage -------------------------------------------------------------


def run_dir(run_id=None):
    if run_id:
        d = RUNS / run_id
    else:
        runs = sorted(RUNS.glob("*/plan.json"))
        if not runs:
            raise Usage("no saved plan here; run `plan` first")
        d = runs[-1].parent
    if not (d / "plan.json").exists():
        raise Usage(f"no plan at {d}")
    return d


def load(d, name):
    return json.loads((d / name).read_text())


def save(d, name, obj):
    (d / name).write_text(json.dumps(obj, indent=1, sort_keys=True))


def resolve_env(project, ref):
    envs = cli(["environment", "list"], project)
    for e in envs:
        if ref in (e["name"], e["api_key"]):
            return e["name"], e["api_key"]
    raise Usage(f"environment {ref!r} not found; have: {', '.join(e['name'] for e in envs)}")


def change_requests_required(project, key):
    settings = cli(["environment", "get", key], project)
    return bool(settings.get("minimum_change_request_approvals"))


def run_ops(project, env, ops, allowed):
    if env not in allowed:
        raise Refused(f"refusing to write to {env}: not the approved target or rehearsal clone")
    done = 0
    for op in ops:
        cli(op["cmd"], project, env, write=True, as_json=False)
        done += 1
    return done


# --- commands ----------------------------------------------------------------


def cmd_plan(a):
    project = a.project or os.environ.get("FLAGSMITH_PROJECT")
    if not project:
        raise Usage("pass -p/--project or set FLAGSMITH_PROJECT")
    src_name, src_key = resolve_env(project, a.source)
    dst_name, dst_key = resolve_env(project, a.target)
    if src_key == dst_key:
        raise Usage("--from and --to are the same environment")
    src_doc = cli(["environment", "document", src_key], project)
    dst_doc = cli(["environment", "document", dst_key], project)
    src, dst = normalise(src_doc), normalise(dst_doc)
    names = list(src) if a.features == "all" else [f.strip() for f in a.features.split(",") if f.strip()]
    missing = [n for n in names if n not in src or n not in dst]
    if missing:
        raise Usage(f"unknown feature(s): {', '.join(missing)}")
    names = [n for n in names if n not in set((a.exclude or "").split(","))]
    warnings = []
    src_eff = {n: (effective(src[n], dst[n], warnings, n) if n in names else src[n]) for n in src}
    ops = diff(src_eff, dst, names)
    changed = sorted({op["feature"] for op in ops})
    differs = sorted(n for n in src if n in dst and n not in names and not same_flag(src[n], dst[n]))
    cr = change_requests_required(project, dst_key)
    token = hashlib.sha256(json.dumps({"ops": ops, "dst": dst, "to": dst_key}, sort_keys=True).encode()).hexdigest()[:8]
    run_id = f"{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}-{token}"
    d = RUNS / run_id
    d.mkdir(parents=True, exist_ok=True)
    save(d, "plan.json", {"project": project, "from": [src_name, src_key], "to": [dst_name, dst_key], "features": changed,
                          "selected": names, "ops": ops, "token": token, "warnings": warnings, "change_requests": cr,
                          "probes": build_probes(src_doc, {"src": src, "dst": dst}, changed)[0]})
    save(d, "source.json", src_eff)
    save(d, "target-snapshot.json", dst)
    save(d, "target-snapshot-document.json", dst_doc)  # raw backup of the target before any change
    if not ops:
        print(f"nothing to promote: {', '.join(names) or 'no features'} already match {dst_name}")
        footer()
        return
    idents = identity_override_counts(dst_doc)
    print(f"plan {token}  {src_name} -> {dst_name}  {len(changed)} features, {len(ops)} changes  run {run_id}")
    for op in ops:
        print(f"  {op['feature']:<18} {op['desc']}")
    if differs:
        print(f"not selected: {', '.join(differs)} (also differ, left alone)")
    held = [f"{n} ({idents[n]})" for n in changed if idents.get(n)]
    if held:
        print(f"identity overrides kept as they are: {', '.join(held)}")
    for w in warnings:
        print(f"warning: {w}")
    if cr:
        print(f"refuse: {dst_name} requires change requests (4-eyes approval); the CLI cannot raise one, use the dashboard")
    footer("rehearse")


def cmd_rehearse(a):
    d = run_dir(a.run)
    plan = load(d, "plan.json")
    project, (src_name, src_key), (dst_name, dst_key) = plan["project"], plan["from"], plan["to"]
    if plan["change_requests"]:
        raise Refused(f"{dst_name} requires change requests; this plan cannot be applied with the CLI")
    if not plan["ops"]:
        raise Usage("plan has no changes")
    snap, src_eff = load(d, "target-snapshot.json"), load(d, "source.json")
    want = expected(src_eff, snap, plan["features"])
    clone_name = f"{CLONE_PREFIX}{plan['token']}-{int(time.time())}"
    created = cli(["environment", "clone", dst_key, clone_name], project, write=True)
    clone_key = created["api_key"]
    result = {"token": plan["token"], "clone": clone_name, "pass": False}
    try:
        base = normalise(cli(["environment", "document", clone_key], project))
        if mismatches(base, snap):
            raise Refused(f"{dst_name} changed since the plan (drift: {', '.join(mismatches(base, snap)[:3])}); run plan again")
        probes = [tuple(p) for p in plan["probes"]]
        before = {p[0]: evaluate(project, clone_key, p) for p in probes}
        n = run_ops(project, clone_key, plan["ops"], {clone_key})
        after = normalise(cli(["environment", "document", clone_key], project))
        bad = mismatches(after, want)
        print(f"rehearse {plan['token']} on clone {clone_name} of {dst_name}")
        print(f"  apply {n}/{len(plan['ops'])} ok | config matches plan: {'PASS' if not bad else 'FAIL ' + ', '.join(bad)}")
        types = {k: v["type"] for k, v in snap.items()}
        unexpected = compare_probes(project, probes, src_key, before, clone_key, set(plan["features"]), types)
        print(f"  probes {len(probes)} users x {len(snap)} flags: {len(unexpected)} unexpected")
        for u in unexpected[:5]:
            print(f"    {u}")
        back = diff(snap, after, plan["features"])
        run_ops(project, clone_key, back, {clone_key})
        restored = mismatches(normalise(cli(["environment", "document", clone_key], project)), snap)
        print(f"  rollback {len(back)}/{len(back)} ok | clone back to snapshot: {'PASS' if not restored else 'FAIL ' + ', '.join(restored)}")
        result.update(pass_config=not bad, unexpected=unexpected, rollback_ok=not restored,
                      **{"pass": not bad and not unexpected and not restored})
    finally:
        try:
            cli(["environment", "delete", clone_key], project, write=True, as_json=False)
            print("  clone deleted")
        except Failed as e:
            print(f"  WARNING clone not deleted ({e}); run cleanup")
        save(d, "rehearsal.json", result)
    if not result["pass"]:
        footer()
        raise Failed("rehearsal failed; do not apply")
    print(f"APPROVAL REQUIRED: write {len(plan['ops'])} changes ({', '.join(plan['features'])}) to {dst_name}")
    print(f"  apply:    python {sys.argv[0]} apply --run {d.name} --approve {plan['token']}")
    print(f"  rollback: python {sys.argv[0]} rollback --run {d.name} --approve {plan['token']}")
    print("STOP: show the plan and this block to the human. Run apply only after they approve this token.")
    footer()


def guard(d, plan, token):
    if token != plan["token"]:
        raise Refused("approval token does not match this plan")
    if plan["change_requests"]:
        raise Refused(f"{plan['to'][0]} requires change requests; use the dashboard")


def cmd_apply(a):
    d = run_dir(a.run)
    plan = load(d, "plan.json")
    guard(d, plan, a.approve)
    reh = load(d, "rehearsal.json") if (d / "rehearsal.json").exists() else {}
    if not (reh.get("pass") and reh.get("token") == plan["token"]):
        raise Refused("this plan has not passed a rehearsal; run rehearse first")
    project, (dst_name, dst_key) = plan["project"], plan["to"]
    snap, src_eff = load(d, "target-snapshot.json"), load(d, "source.json")
    live = normalise(cli(["environment", "document", dst_key], project))
    drift = mismatches(live, snap)
    if drift:
        raise Refused(f"{dst_name} drifted since the plan ({', '.join(drift[:3])}); nothing written. Run plan again")
    done = 0
    try:
        for op in plan["ops"]:
            run_ops(project, dst_key, [op], {dst_key})
            done += 1
    except Failed as e:
        print(f"FAILED after {done}/{len(plan['ops'])} changes to {dst_name}: {e}")
        print(f"{dst_name} is partly changed. Restore it: python {sys.argv[0]} rollback --run {d.name} --approve {plan['token']}")
        save(d, "apply.json", {"done": done, "error": str(e)})
        footer()
        raise Failed("partial apply")
    want = expected(src_eff, snap, plan["features"])
    bad = mismatches(normalise(cli(["environment", "document", dst_key], project)), want)
    probes = [tuple(p) for p in plan["probes"]]
    src_key = plan["from"][1]
    wrong = []
    for p in probes:  # read-only, transient evaluation: no identities are persisted
        s, t = evaluate(project, src_key, p), evaluate(project, dst_key, p)
        for name in plan["features"]:
            sv, tv = s.get(name), t.get(name)
            if snap[name]["type"] == "MULTIVARIATE" and sv and tv:
                sv, tv = sv[0], tv[0]
            if sv != tv:
                wrong.append(f"{p[0]}: {name} {tv} expected {sv}")
    print(f"applied {done}/{len(plan['ops'])} changes to {dst_name}")
    print(f"  production matches plan: {'PASS' if not bad else 'FAIL ' + ', '.join(bad)}")
    print(f"  probes {len(probes)} users resolve like {plan['from'][0]}: {'PASS' if not wrong else 'FAIL'}")
    for w in wrong[:5]:
        print(f"    {w}")
    rec = record(d, plan, done, bad, wrong)
    print(f"  record: {rec}")
    footer()
    if bad or wrong:
        raise Failed(f"verification failed; consider rollback --approve {plan['token']}")


def cmd_rollback(a):
    d = run_dir(a.run)
    plan = load(d, "plan.json")
    guard(d, plan, a.approve)
    project, (dst_name, dst_key) = plan["project"], plan["to"]
    snap = load(d, "target-snapshot.json")
    live = normalise(cli(["environment", "document", dst_key], project))
    ops = diff(snap, live, plan["features"])
    for op in ops:
        run_ops(project, dst_key, [op], {dst_key})
    left = mismatches(normalise(cli(["environment", "document", dst_key], project)), snap)
    print(f"rollback {plan['token']}: {len(ops)} changes to {dst_name} | restored: {'PASS' if not left else 'FAIL ' + ', '.join(left)}")
    with (d / "record.md").open("a") as f:
        f.write(f"\n## Rolled back {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M}Z\n\n{len(ops)} changes; restored: "
                f"{'PASS' if not left else 'FAIL'}\n")
    footer()
    if left:
        raise Failed("rollback did not fully restore the snapshot")


def cmd_cleanup(a):
    project = a.project or os.environ.get("FLAGSMITH_PROJECT")
    envs = cli(["environment", "list"], project)
    gone = 0
    for e in envs:
        if e["name"].startswith(CLONE_PREFIX):
            cli(["environment", "delete", e["api_key"]], project, write=True, as_json=False)
            gone += 1
    print(f"cleanup: deleted {gone} rehearsal clone(s)")
    footer()


def record(d, plan, done, bad, wrong):
    reh = load(d, "rehearsal.json")
    lines = [
        f"# Promotion {plan['token']}: {plan['from'][0]} -> {plan['to'][0]}",
        "",
        f"- When: {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M}Z",
        f"- Project: {plan['project']}",
        f"- Features: {', '.join(plan['features'])}",
        f"- Rehearsal: clone `{reh['clone']}`, config PASS, {len(reh.get('unexpected', []))} unexpected probe results, rollback PASS",
        f"- Applied: {done}/{len(plan['ops'])} changes; verification {'PASS' if not bad and not wrong else 'FAIL'}",
        "",
        "## Changes",
        "",
        "| Feature | Change | CLI |",
        "|---|---|---|",
    ]
    lines += [f"| {op['feature']} | {op['desc']} | `flagsmith {' '.join(op['cmd'])}` |" for op in plan["ops"]]
    lines += ["", "## Rollback", "",
              f"`python promote.py rollback --run {d.name} --approve {plan['token']}` restores the target to",
              "`target-snapshot.json` (raw document: `target-snapshot-document.json`)."]
    if plan["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in plan["warnings"]]
    (d / "record.md").write_text("\n".join(lines) + "\n")
    return str(d / "record.md")


def main():
    ap = argparse.ArgumentParser(prog="promote.py", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="read-only diff and saved run")
    p.add_argument("-p", "--project")
    p.add_argument("--from", dest="source", required=True, help="source environment name or key")
    p.add_argument("--to", dest="target", required=True, help="target environment name or key")
    p.add_argument("--features", required=True, help="comma-separated feature names, or 'all'")
    p.add_argument("--exclude", help="comma-separated features to leave out")
    for name in ("rehearse", "apply", "rollback"):
        s = sub.add_parser(name)
        s.add_argument("--run", help="run id (default: latest)")
        if name != "rehearse":
            s.add_argument("--approve", required=True, help="the plan token the human approved")
    c = sub.add_parser("cleanup", help="delete leftover rehearsal clones")
    c.add_argument("-p", "--project")
    a = ap.parse_args()
    try:
        {"plan": cmd_plan, "rehearse": cmd_rehearse, "apply": cmd_apply, "rollback": cmd_rollback,
         "cleanup": cmd_cleanup}[a.cmd](a)
    except Usage as e:
        print(f"usage error: {e}")
        sys.exit(2)
    except Refused as e:
        print(f"REFUSED: {e}")
        sys.exit(3)
    except Failed as e:
        print(f"FAILED: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
