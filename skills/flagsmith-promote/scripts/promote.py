#!/usr/bin/env python3
"""Promote Flagsmith flag state from one environment to another, safely.

  status    which flags differ between the project's environments             (read-only)
  plan      read both environments, list the exact changes, save a run, then
            rehearse it (--no-rehearse to only list)                            (writes to a clone only)
  rehearse  apply the plan to a throwaway clone of the target, check it with
            test users, roll it back, check again, delete the clone           (writes to the clone only)
  apply     write the approved plan to the target, then verify it             (needs --approve TOKEN)
  rollback  put the target back to the plan's snapshot                         (needs --approve TOKEN)
  cleanup   delete stale promote-rehearsal-* clones                             (--dry-run lists them)

Everything goes through the Flagsmith CLI (`flagsmith`, or $FLAGSMITH_BIN).
Results go to stdout and stay short; errors go to stderr; full detail lands in
.flagsmith-promote/<run>/. Exit codes: 0 ok, 1 CLI or verification failure,
2 bad usage, 3 refused by a safety check.
"""
import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BIN = os.environ.get("FLAGSMITH_BIN", "flagsmith")
RUNS = Path(".flagsmith-promote")
CLONE_PREFIX = "promote-rehearsal-"
# One user per segment in play, plus a two-segment user per flag with several
# overrides: 8 covers a typical release. Each probe costs 3 evaluate calls.
MAX_PROBES = 8
# The token stops the wrong plan being approved; it is not a secret, so 32 bits is plenty.
TOKEN_HEX = 8
STALE_CLONE_SECONDS = 1800  # a rehearsal takes about a minute; older clones are leftovers
SELF = f"python3 {sys.argv[0]}"
STATUS_LINES = 15  # status lists at most this many differing flags
STATS = {"calls": 0, "t0": time.time(), "chars": 0}
LOCK = threading.Lock()
# Reads that don't depend on each other run at once: each CLI call is a process start and a round trip.
PARALLEL = 8


class Refused(Exception):
    """A safety check said no. Exit 3."""


class Failed(Exception):
    """The CLI or a verification step failed. Exit 1."""


class Usage(Exception):
    """Bad input. Exit 2."""


def say(line=""):
    STATS["chars"] += len(line) + 1
    print(line)


def count(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def verdict(problems):
    return "PASS" if not problems else "FAIL " + ", ".join(problems)


# --- Flagsmith CLI -------------------------------------------------------------


def cli(args, project=None, env=None, write=False, as_json=True, jq=None, stdin=None):
    cmd = [BIN] + (["-p", project] if project else []) + (["-e", env] if env else []) + args
    if write:
        cmd.append("--yes")
    if jq:
        cmd += ["--jq", jq]
    elif as_json:
        cmd.append("--json")
    with LOCK:
        STATS["calls"] += 1
    p = subprocess.run(cmd, capture_output=True, text=True, input=stdin)
    if p.returncode != 0:
        # The CLI follows an error with its whole usage text; only the first line is signal.
        first = next((line for line in (p.stderr + p.stdout).splitlines() if line.strip()), "no output")
        raise Failed(f"flagsmith {' '.join(args)}: {first.strip()}")
    if not (as_json or jq) or not p.stdout.strip():
        return p.stdout
    try:
        return json.loads(p.stdout)
    except json.JSONDecodeError:
        raise Failed(f"flagsmith {' '.join(args)}: output was not JSON")


class Writer:
    """The only path to Flagsmith writes. Each command allows exactly the environments it may touch."""

    def __init__(self, project, allowed):
        self.project, self.allowed, self.done = project, set(allowed), 0

    def check(self, key):
        if key not in self.allowed:
            raise Refused(f"refusing to write to environment {key}: not allowed for this step")

    def run(self, env, ops):
        self.check(env)
        for op in ops:
            if "clear" in op:  # --value can't express null; the feature-state API can
                fs_id = default_state_id(self.project, env, op["feature"])
                path = f"api/v1/environments/{env}/featurestates/{fs_id}/"
                cli(["api", path, "-X", "PATCH", "--input", "-"], self.project, as_json=False,
                    stdin=json.dumps({"feature_state_value": None}))
            else:
                cli(op["cmd"], self.project, env, write=True, as_json=False)
            self.done += 1

    def clone(self, source, name):
        self.check(source)
        return cli(["environment", "clone", source, name], self.project, write=True)["api_key"]

    def delete_env(self, key):
        self.check(key)
        cli(["environment", "delete", key], self.project, write=True, as_json=False)


def default_state_id(project, env, feature):
    """The live id of a flag's default state. Not from the environment document: a fresh clone's
    document still carries the source environment's ids."""
    fid = cli(["environment", "document", env], project, jq=f'[.feature_states[]|select(.feature.name=="{feature}")|.feature.id][0]')
    ids = cli(["api", f"api/v1/environments/{env}/featurestates/?feature={fid}"], project,
              jq="[.results[]|select(.feature_segment==null and .identity==null)|.id]")
    if len(ids) != 1:
        raise Failed(f"expected one default state for {feature}, found {len(ids)}")
    return ids[0]


# --- model -----------------------------------------------------------------------
# A flag: {"type", "enabled", "value", "weights": {variant: pct},
#          "overrides": [{"segment", "enabled", "value", "weights"}]}, overrides in priority order.


def _state(fs):
    weights = {}
    for mv in fs.get("multivariate_feature_state_values") or []:
        opt = mv["multivariate_feature_option"]
        weights[opt.get("key") or str(opt["id"])] = mv["percentage_allocation"]
    return {"enabled": fs["enabled"], "value": fs.get("feature_state_value"), "weights": weights}


def normalise(doc):
    flags, ranked = {}, {}
    for fs in doc["feature_states"]:
        if fs.get("feature_segment") is None:
            flags[fs["feature"]["name"]] = {"type": fs["feature"]["type"], **_state(fs), "overrides": []}
    for seg in doc["project"]["segments"]:
        for fs in seg.get("feature_states") or []:
            ranked.setdefault(fs["feature"]["name"], []).append(
                (fs["feature_segment"]["priority"], {"segment": seg["name"], **_state(fs)}))
    for name, items in ranked.items():
        flags[name]["overrides"] = [o for _, o in sorted(items, key=lambda x: (x[0] is None, x[0]))]
    return flags


def together(*calls):
    """Run independent read-only calls at once; results in the order given."""
    with ThreadPoolExecutor(PARALLEL) as pool:
        return [f.result() for f in [pool.submit(c) for c in calls]]


def live(project, key, doc=None):
    """Flag state read live through the CLI. On Flagsmith Cloud the environment document is a cache that can lag
    a write by minutes, so it only supplies what flag writes don't show: an override's variant weights."""
    rows = cli(["flag", "list"], project, key)
    variants = [r["feature"] for r in rows if r["type"].upper() == "MULTIVARIATE"]
    with_overrides = [r["feature"] for r in rows if r["segment_overrides"]]
    found = together(*[lambda n=n: cli(["flag", "get", n], project, key) for n in variants],
                     *[lambda n=n: cli(["flag", "list", "--feature", n], project, key) for n in with_overrides])
    got, overrides = dict(zip(variants, found)), dict(zip(with_overrides, found[len(variants):]))
    if doc is None and any(n in overrides for n in variants):
        doc = cli(["environment", "document", key], project)
    cached = normalise(doc) if doc else {}
    flags = {}
    for r in rows:
        n = r["feature"]
        old = {o["segment"]: o["weights"] for o in cached.get(n, {}).get("overrides", [])}
        weights = {(v.get("key") or str(v["id"])): v["weight"] for v in got[n].get("variants") or []} if n in got else {}
        flags[n] = {"type": r["type"].upper(), "enabled": r["enabled"], "value": r["value"], "weights": weights,
                    "overrides": [{"segment": o["segment"]["name"], "enabled": o["enabled"], "value": o["value"],
                                   "weights": old.get(o["segment"]["name"], {})}
                                  for o in sorted(overrides.get(n, []), key=lambda o: o["priority"])]}
    return flags


def identity_override_counts(doc):
    counts = {}
    for ident in doc.get("identity_overrides") or []:
        for fs in ident.get("identity_features") or []:
            counts[fs["feature"]["name"]] = counts.get(fs["feature"]["name"], 0) + 1
    return counts


def same_weights(a, b):
    return all(a.get(k, 0) == b.get(k, 0) for k in set(a) | set(b))


def same_value(a, b):
    return a == b and type(a) is type(b)


def same_state(a, b):
    return a["enabled"] == b["enabled"] and same_value(a["value"], b["value"]) and same_weights(a["weights"], b["weights"])


def same_flag(a, b):
    return same_state(a, b) and len(a["overrides"]) == len(b["overrides"]) and all(
        x["segment"] == y["segment"] and same_state(x, y) for x, y in zip(a["overrides"], b["overrides"]))


def mismatches(have, want, names=None):
    return [n for n in (names or want) if n not in have or not same_flag(have[n], want[n])]


# --- diff --------------------------------------------------------------------------


def value_args(v):
    if isinstance(v, bool):
        return ["--value", "true" if v else "false", "--type", "boolean"]
    if isinstance(v, int):
        return ["--value", str(v), "--type", "integer"]
    return ["--value", str(v), "--type", "string"]


def pct(x):
    return str(int(x)) if float(x).is_integer() else str(x)


def state_changes(want, have, feature):
    """Ops that move one state (the default, or one segment override) from `have` to `want`."""
    segment = want.get("segment")
    scope = ["--segment", segment] if segment else []
    label = ("+ override " if have is None else "override ") + segment if segment else "default"
    ops = []
    enabled_moves = have is None or want["enabled"] != have["enabled"]
    value_moves = (have is None and want["value"] is not None) or (have is not None and not same_value(want["value"], have["value"]))
    if enabled_moves or value_moves:
        bits = []
        if have is None:
            bits.append("on" if want["enabled"] else "off")
        elif enabled_moves:
            bits.append(f"{'on' if have['enabled'] else 'off'} -> {'on' if want['enabled'] else 'off'}")
        if value_moves:
            bits.append(f"value {json.dumps(want['value'])}" if have is None
                        else f"value {json.dumps(have['value'])} -> {json.dumps(want['value'])}")
        clear = want["value"] is None and value_moves and have is not None
        if clear:
            # Before any flag update: an update replaces the feature state, and the id the
            # document gave us then no longer resolves.
            ops.append({"feature": feature, "desc": f"{label} {', '.join(bits)} (feature-state API)", "clear": segment})
        if enabled_moves or not clear:
            cmd = ["flag", "update", feature] + scope + ["--enable" if want["enabled"] else "--disable"]
            if want["value"] is not None and value_moves:
                cmd += value_args(want["value"])
            desc = ", ".join(bits) if not clear else ("on" if want["enabled"] else "off")
            ops.append({"feature": feature, "desc": f"{label} {desc}", "cmd": cmd})
    ref = have["weights"] if have else {}
    if not same_weights(want["weights"], ref):
        keys = sorted(set(want["weights"]) | set(ref))
        bits = ", ".join(f"{k} {pct(ref.get(k, 0))} -> {pct(want['weights'].get(k, 0))}" for k in keys
                         if ref.get(k, 0) != want["weights"].get(k, 0))
        weights = ",".join(f"{k}={pct(want['weights'].get(k, 0))}" for k in keys)
        ops.append({"feature": feature, "desc": f"{label} weights {bits}",
                    "cmd": ["flag", "update", feature] + scope + ["--weight", weights]})
    return ops


def diff(want_all, have_all, features):
    """Ops, in execution order, that turn `have` into `want` for the named features."""
    ops = []
    for name in features:
        want, have = want_all[name], have_all[name]
        ops += state_changes({k: want[k] for k in ("enabled", "value", "weights")}, have, name)
        have_by = {o["segment"]: o for o in have["overrides"]}
        want_by = {o["segment"]: o for o in want["overrides"]}
        for o in want["overrides"]:
            ops += state_changes(o, have_by.get(o["segment"]), name)
        for o in have["overrides"]:
            if o["segment"] not in want_by:
                ops.append({"feature": name, "desc": f"- override {o['segment']}",
                            "cmd": ["flag", "delete", name, "--segment", o["segment"]]})
        # A new override always lands at the lowest priority: simulate that, then fix the order.
        order = [s for s in have_by if s in want_by] + [s for s in want_by if s not in have_by]
        target = list(want_by)
        if len(target) > 1 and order != target:
            ops.append({"feature": name, "desc": "reorder " + " > ".join(target), "cmd": ["flag", "reorder", name] + target})
    return ops


def reachable(src, dst, names, warnings):
    """The source as the CLI can actually write it. A segment override can't be set to null:
    an existing one keeps its value, and a new one takes the flag's default value."""
    out = json.loads(json.dumps(src))
    for n in names:
        have = {o["segment"]: o for o in dst[n]["overrides"]}
        for o in out[n]["overrides"]:
            if o["value"] is None:
                old = have.get(o["segment"])
                o["value"] = old["value"] if old else out[n]["value"]
                if o["value"] is not None:
                    warnings.append(f"{n} override {o['segment']}: the CLI can't set an override to null; "
                                    f"it will hold {json.dumps(o['value'])}")
    return out


ASPECTS = ("enabled", "value", "weights", "overrides")


def aspects(spec):
    if not spec:
        return None
    only = [x.strip() for x in spec.split(",") if x.strip()]
    bad = [x for x in only if x not in ASPECTS]
    if bad:
        raise Usage(f"unknown aspect(s): {', '.join(bad)}; choose from {', '.join(ASPECTS)}")
    return only


def blend(src, dst, names, only):
    """The target as it should end up: the source's chosen aspects laid over the target's own flags.
    `enabled`, `value` and `weights` are the environment default; `overrides` is every segment override and its order."""
    if not only:
        return src
    out = json.loads(json.dumps(src))
    for n in names:
        out[n] = {**json.loads(json.dumps(dst[n])), **{k: json.loads(json.dumps(src[n][k])) for k in only}}
    return out


def expected(source, snapshot, features):
    return {n: (source[n] if n in features else snapshot[n]) for n in snapshot}


# --- probes: synthetic users that exercise every segment in play -------------------


def _bump(version, step):
    """A semver one patch above (step 1) or below (step -1) `version`, or None."""
    try:
        major, minor, patch = (list(map(int, version.split("."))) + [0, 0])[:3]
    except ValueError:
        return None
    if step > 0:
        return f"{major}.{minor}.{patch + 1}"
    if patch:
        return f"{major}.{minor}.{patch - 1}"
    if minor:
        return f"{major}.{minor - 1}.999"
    return f"{major - 1}.999.999" if major else None


def cond_traits(c):
    """A trait value that satisfies one segment condition, or None when there is no cheap witness
    (MODULO, PERCENTAGE_SPLIT and non-literal REGEX depend on hashing or patterns)."""
    prop, op = c.get("property_") or c.get("property"), c.get("operator")
    value = "" if c.get("value") is None else str(c["value"])
    if op == "IS_NOT_SET":
        return {}
    if op == "IS_SET":
        return {prop: "set"}
    if value.endswith(":semver"):
        version = value[: -len(":semver")]
        found = {"EQUAL": version, "GREATER_THAN_INCLUSIVE": version, "LESS_THAN_INCLUSIVE": version,
                 "GREATER_THAN": _bump(version, 1), "LESS_THAN": _bump(version, -1)}.get(op)
        return {prop: found} if found else None
    if op == "EQUAL":
        return {prop: c["value"]}
    if op == "IN":
        return {prop: value.split(",")[0].strip()}
    if op == "NOT_EQUAL":
        return {prop: value + "-other"}
    if op == "CONTAINS":
        return {prop: value}
    if op == "NOT_CONTAINS":
        return {prop: "z" if "z" not in value else "y"}
    if op == "REGEX":
        literal = value.removeprefix("^").removesuffix("$")
        return {prop: literal} if literal and all(ch.isalnum() or ch in "-_@" for ch in literal) else None
    if op in ("GREATER_THAN", "GREATER_THAN_INCLUSIVE", "LESS_THAN", "LESS_THAN_INCLUSIVE"):
        try:
            n = float(value)
        except ValueError:
            return None
        n += {"GREATER_THAN": 1, "LESS_THAN": -1}.get(op, 0)
        return {prop: int(n) if n.is_integer() else n}
    return None


def satisfy(rule):
    """Traits that make `rule` match, or None when there is no cheap witness."""
    parts = [cond_traits(c) for c in rule.get("conditions") or []] + [satisfy(r) for r in rule.get("rules") or []]
    if rule["type"] == "ANY":
        return next((p for p in parts if p), None)
    if rule["type"] == "ALL" and all(p is not None for p in parts):
        merged = {}
        for p in parts:
            merged.update(p)
        return merged
    return None


def build_probes(doc, src, dst, features):
    witness = {}
    for seg in doc["project"]["segments"]:
        found = [satisfy(r) for r in seg.get("rules") or []]
        witness[seg["name"]] = None if any(f is None for f in found) else {k: v for f in found for k, v in f.items()}
    probes, unprobed = [{"id": "promote-probe-nobody", "traits": {}}], []
    groups = [list(dict.fromkeys(o["segment"] for o in src[n]["overrides"] + dst[n]["overrides"])) for n in features]

    def add(pid, traits):
        if not any(p["id"] == pid for p in probes):
            probes.append({"id": pid, "traits": traits})

    for segs in groups:
        for s in segs:
            if witness.get(s) is None:
                unprobed.append(s)
            else:
                add(f"promote-probe-{s}", witness[s])
    for segs in groups:  # a user in two segments catches a priority mistake
        ok = [s for s in segs if witness.get(s)]
        if len(ok) > 1 and not set(witness[ok[0]]) & set(witness[ok[1]]):
            add(f"promote-probe-{ok[0]}+{ok[1]}", {**witness[ok[0]], **witness[ok[1]]})
    return probes[:MAX_PROBES], sorted(set(unprobed)), max(0, len(probes) - MAX_PROBES)


def evaluate(project, env, probe):
    args = ["evaluate", "--identity", probe["id"]]  # transient: the identity is not saved
    for k, v in probe["traits"].items():
        args += ["--trait", f"{k}={v}"]
    return cli(args, project, env, jq=".flags|map_values([.enabled,.value,.reason])")


def resolve(project, key, probes):
    """What every probe gets in one environment: {probe id: {flag: [enabled, value]}}."""
    return dict(zip([p["id"] for p in probes], together(*[lambda p=p: evaluate(project, key, p) for p in probes])))


def only_flags(results, names):
    return {pid: {n: v for n, v in flags.items() if n in names} for pid, flags in results.items()}


def compare(got, want, types):
    """Probe results that differ from `want`; a flag `want` doesn't name is not checked."""
    out = []
    for pid, flags in got.items():
        for name, have in flags.items():
            expect = want.get(pid, {}).get(name)
            if expect is None:
                continue
            seen = have[:2]
            if types.get(name) == "MULTIVARIATE":  # variant buckets hash per environment: compare on/off only
                expect, seen = expect[:1], have[:1]
            if list(expect[:len(seen)]) != list(seen):
                why = f" ({have[2]})" if len(have) > 2 and have[2] else ""
                out.append(f"{pid}: {name} {seen} expected {list(expect[:len(seen)])}{why}")
    return out


def who_changes(before, after, types, features):
    """Per flag, which test users resolve differently after the change: the plan in terms of people."""
    label = lambda pid: "no segment" if pid == "promote-probe-nobody" else pid.removeprefix("promote-probe-")
    parts = []
    for name in features:
        n = 1 if types.get(name) == "MULTIVARIATE" else 2  # variant buckets hash per environment: on/off only
        moved = [label(pid) for pid in before if before[pid].get(name, [None])[:n] != after.get(pid, {}).get(name, [None])[:n]]
        if moved:
            parts.append(f"{name}: all {len(before)}" if len(moved) == len(before)
                         else f"{name}: {len(moved)} of {len(before)} test users ({', '.join(moved)})")
    return "; ".join(parts) or "no test user resolves differently"


# --- runs ---------------------------------------------------------------------------


class Run:
    def __init__(self, path):
        self.path = path

    @classmethod
    def find(cls, run_id=None, token=None):
        """A run by id, else the latest run whose plan has this token, else the latest run."""
        if run_id:
            path = RUNS / run_id
        else:
            plans = sorted(RUNS.glob(f"*-{token}/plan.json" if token else "*/plan.json"))
            if not plans and token:
                raise Refused(f"the approval token {token} does not match any plan here")
            if not plans:
                raise Usage("no saved plan in this directory; run `plan` first")
            path = plans[-1].parent
        if not (path / "plan.json").exists():
            raise Usage(f"no plan at {path}")
        return cls(path)

    def has(self, name):
        return (self.path / name).exists()

    def load(self, name):
        return json.loads((self.path / name).read_text())

    def save(self, name, obj):
        (self.path / name).write_text(json.dumps(obj, indent=1, sort_keys=True))

    def command(self, verb, token, target):
        return f"{SELF} {verb} --approve {token} --confirm {target}"


def resolve_env(project, ref, envs=None):
    envs = envs or cli(["environment", "list"], project, jq="[.[]|{name,api_key}]")
    for e in envs:
        if ref in (e["name"], e["api_key"]):
            return {"name": e["name"], "key": e["api_key"]}
    raise Usage(f"environment {ref!r} not found; have: {', '.join(e['name'] for e in envs)}")


def env_settings(project, key):
    return cli(["environment", "get", key], project, jq="{minimum_change_request_approvals, use_v2_feature_versioning}")


def experiments(project, key):
    """Running or paused experiments in an environment. A promotion that changes their flag would contaminate
    their results. Flagsmith versions without Experimentation answer 404: there is nothing to protect."""
    try:
        return cli(["api", f"api/v1/environments/{key}/experiments/?page_size=100"], project,
                   jq='[.results[]|select(.status=="running" or .status=="paused")|{feature: .feature.name, name, status}]')
    except Failed as e:
        if "404" in str(e):
            return []
        raise


def require_no_change_requests(project, target):
    if env_settings(project, target["key"]).get("minimum_change_request_approvals"):
        raise Refused(f"{target['name']} requires change requests (4-eyes approval); "
                      "the CLI cannot raise one, so make this change in the dashboard")


def footer(next_step=""):
    took = time.time() - STATS["t0"]
    lead = f"next: {next_step}  " if next_step else ""
    print(f"{lead}[{STATS['calls']} CLI calls, {took:.0f}s, ~{(STATS['chars'] + 40) // 4} tokens of output]")


# --- commands -------------------------------------------------------------------------


def tagged(project, project_id, label):
    """Names of the features carrying a Flagsmith tag: the tag is the release manifest."""
    ids = cli(["api", f"api/v1/projects/{project_id}/tags/"], project, jq=f'[.results[]|select(.label=="{label}")|.id]')
    if not ids:
        raise Usage(f"no tag {label!r} in this project")
    found = cli(["api", f"api/v1/projects/{project_id}/features/?page_size=999"], project,
                jq=f'{{next, names: [.results[]|select(any(.tags[]; . == {ids[0]}))|.name]}}')
    if found["next"]:
        raise Usage("more than 999 features in this project; name the flags instead of a tag")
    return found["names"]


def select(project, project_id, spec, src):
    """`all`, or a comma list of flag names and `tag:<label>` entries, in order and without repeats."""
    if spec == "all":
        return list(src)
    names = []
    for item in (f.strip() for f in spec.split(",")):
        if item:
            names += tagged(project, project_id, item[4:]) if item.startswith("tag:") else [item]
    return list(dict.fromkeys(names))


def cmd_plan(a):
    project = a.project or os.environ.get("FLAGSMITH_PROJECT")
    if not project:
        raise Usage("pass -p/--project or set FLAGSMITH_PROJECT")
    envs = cli(["environment", "list"], project, jq="[.[]|{name,api_key}]")
    source, target = resolve_env(project, a.source, envs), resolve_env(project, a.target, envs)
    if source["key"] == target["key"]:
        raise Usage("--from and --to are the same environment")
    src_doc, dst_doc, settings, running = together(lambda: cli(["environment", "document", source["key"]], project),
                                                   lambda: cli(["environment", "document", target["key"]], project),
                                                   lambda: env_settings(project, target["key"]),
                                                   lambda: experiments(project, target["key"]))
    src, dst = together(lambda: live(project, source["key"], src_doc), lambda: live(project, target["key"], dst_doc))
    names = select(project, src_doc["project"]["id"], a.features, src)
    missing = [n for n in names if n not in src or n not in dst]
    if missing:
        raise Usage(f"unknown feature(s): {', '.join(missing)}")
    excluded = {f.strip() for f in (a.exclude or "").split(",") if f.strip()}
    names = [n for n in names if n not in excluded]
    only = aspects(a.only)
    src = blend(src, dst, names, only)
    warnings = []
    src = reachable(src, dst, names, warnings)
    ops = diff(src, dst, names)
    if settings.get("use_v2_feature_versioning") and any("clear" in op for op in ops):
        ops = [op for op in ops if "clear" not in op]
        warnings.append("target uses feature versioning; clearing a value is skipped, so those values stay as they are")
    changed = sorted({op["feature"] for op in ops})
    probes, unprobed, capped = build_probes(src_doc, src, dst, changed)
    token = hashlib.sha256(json.dumps({"ops": ops, "dst": dst, "to": target["key"], "only": only}, sort_keys=True).encode()).hexdigest()[:TOKEN_HEX]
    run = Run(RUNS / f"{dt.datetime.now(dt.timezone.utc):%Y%m%dT%H%M%SZ}-{token}")
    run.path.mkdir(parents=True, exist_ok=True)
    cr = bool(settings.get("minimum_change_request_approvals"))
    blocking = [e for e in running if e["feature"] in changed]
    run.save("plan.json", {"project": project, "from": source, "to": target, "features": changed, "selected": names,
                           "ops": ops, "token": token, "warnings": warnings, "change_requests": cr, "probes": probes,
                           "only": only, "experiments": blocking, "experiment_ok": a.experiment_ok if blocking else None})
    run.save("source.json", src)
    run.save("target-snapshot.json", dst)
    run.save("target-snapshot-document.json", dst_doc)  # raw backup of the target before any change
    if not ops:
        say(f"nothing to promote: {', '.join(names) or 'no features'} already match in {target['name']}")
        footer()
        return
    say(f"plan {token}  {source['name']} -> {target['name']}  {count(len(changed), 'flag')}, {count(len(ops), 'change')}  run {run.path.name}")
    for op in ops:
        say(f"  {op['feature']:<18} {op['desc']}")
    if only:
        say(f"aspects: {', '.join(only)} (the rest of each flag stays as it is in {target['name']})")
    differs = sorted(n for n in src if n not in names and not same_flag(src[n], dst[n]))
    kept = [f"{n} ({c})" for n, c in identity_override_counts(dst_doc).items() if n in changed]
    left = [f"{', '.join(differs)} (differ, not selected)"] if differs else []
    left += [f"identity overrides {', '.join(kept)}"] if kept else []
    left += ["segment rules", "environment settings"]
    say(f"not copied: {'; '.join(left)}")
    if unprobed or capped:
        say(f"no test user for: {', '.join(unprobed) or '-'}{f'; {capped} more probes dropped (cap {MAX_PROBES})' if capped else ''}")
    for w in warnings:
        say(f"warning: {w}")
    if cr:
        footer()
        raise Refused(f"{target['name']} requires change requests; the CLI cannot raise one, so make this change in the dashboard")
    for e in blocking:
        say(f"experiment: {e['feature']} is in {e['status']} experiment \"{e['name']}\" in {target['name']}"
            + (f"; overridden: {a.experiment_ok}" if a.experiment_ok else ""))
    if blocking and not a.experiment_ok:
        footer()
        names = ",".join(sorted({e["feature"] for e in blocking}))
        raise Refused(f"changing {names} would contaminate {'an experiment' if len(blocking) == 1 else 'experiments'} in "
                      f"{target['name']} (\"{blocking[0]['name']}\"). Re-plan with --exclude {names}, or, only if the human "
                      "gives a reason, --experiment-ok \"<their reason>\"")
    if a.no_rehearse:
        footer("rehearse")
        return
    rehearse(run)


def cmd_rehearse(a):
    run = Run.find(a.run)
    plan = run.load("plan.json")
    if not plan["ops"]:
        raise Usage("this plan has no changes")
    require_no_change_requests(plan["project"], plan["to"])
    rehearse(run)


def rehearse(run):
    """Apply the plan to a throwaway clone of the target, check it, roll it back, delete the clone."""
    plan = run.load("plan.json")
    project, source, target = plan["project"], plan["from"], plan["to"]
    snapshot = run.load("target-snapshot.json")
    want = expected(run.load("source.json"), snapshot, plan["features"])
    clone_name = f"{CLONE_PREFIX}{plan['token']}-{int(time.time())}"
    writer = Writer(project, {target["key"]})
    clone = writer.clone(target["key"], clone_name)
    writer.allowed = {clone}  # from here on, only the clone may change
    result = {"token": plan["token"], "clone": clone_name, "pass": False}
    try:
        drift = mismatches(live(project, clone), snapshot)
        if drift:
            raise Refused(f"{target['name']} changed since the plan ({', '.join(drift[:3])}); run plan again")
        types = {k: v["type"] for k, v in snapshot.items()}
        probes, features = plan["probes"], set(plan["features"])
        baseline = resolve(project, clone, probes)
        writer.run(clone, plan["ops"])
        after = live(project, clone)
        config = mismatches(after, want)
        # Selected flags must resolve as in the source (with --only, the config check covers them);
        # every other flag must not move.
        got, from_source = together(lambda: resolve(project, clone, probes),
                                    lambda: {} if plan.get("only") else resolve(project, source["key"], probes))
        expect = {pid: {n: (from_source.get(pid, {}).get(n) if n in features else v) for n, v in flags.items()}
                  for pid, flags in baseline.items()}
        unexpected = compare(got, expect, types)
        moved = who_changes(baseline, got, types, plan["features"])
        back = diff(snapshot, after, plan["features"])
        writer.run(clone, back)
        restored = mismatches(live(project, clone), snapshot)
        say(f"rehearsal on a clone of {target['name']}: config {verdict(config)} | test users {len(plan['probes'])} x "
            f"{len(snapshot)} flags: {len(unexpected)} unexpected | rollback {verdict(restored)}")
        for u in unexpected[:5]:
            say(f"  {u}")
        say(f"who changes: {moved}")
        result.update(config=config, unexpected=unexpected, restored=restored, rehearsed=got, who_changes=moved,
                      **{"pass": not config and not unexpected and not restored})
    finally:
        try:
            writer.delete_env(clone)
        except (Failed, Refused) as e:
            say(f"clone {clone_name} NOT deleted ({e}); run cleanup")
        run.save("rehearsal.json", result)
    if not result["pass"]:
        footer()
        raise Failed("rehearsal failed; do not apply")
    say(f"APPROVAL REQUIRED: token {plan['token']} for {count(len(plan['ops']), 'change')} to {target['name']}. "
        f"STOP: show the human the plan. Only after they reply with this token and type {target['name']}, run: "
        f"{run.command('apply', plan['token'], target['name'])}")
    footer()


def approved(run, token, confirm):
    """The token says which plan; the target's name, typed by the human, says they know where it lands."""
    plan = run.load("plan.json")
    if token != plan["token"]:
        raise Refused("the approval token does not match this plan")
    if confirm != plan["to"]["name"]:
        raise Refused(f"writing to {plan['to']['name']} needs --confirm {plan['to']['name']}, the target's name as the human "
                      "typed it with their approval" + (f"; got {confirm!r}" if confirm else ""))
    return plan


def write_record(run, plan, status, done, problems=()):
    reh = run.load("rehearsal.json")
    lines = [f"# Promotion {plan['token']}: {plan['from']['name']} -> {plan['to']['name']} ({status})", "",
             f"- When: {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M}Z",
             f"- Project: {plan['project']}",
             f"- Flags: {', '.join(plan['features'])}",
             f"- Rehearsal: clone `{reh['clone']}`, config PASS, {len(reh.get('unexpected', []))} unexpected test-user results, rollback PASS",
             f"- Who changes: {reh.get('who_changes', '-')}",
             f"- Applied: {done}/{len(plan['ops'])} changes",
             f"- Verification: {verdict(list(problems))}", "",
             "## Changes", "", "| Flag | Change | How |", "|---|---|---|"]
    for op in plan["ops"]:
        how = "`PATCH featurestates/<id>` via `flagsmith api`" if "clear" in op else f"`flagsmith {' '.join(op['cmd'])}`"
        lines.append(f"| {op['feature']} | {op['desc']} | {how} |")
    lines += ["", "## Rollback", "", f"`{run.command('rollback', plan['token'], plan['to']['name'])}` restores the target to",
              "`target-snapshot.json` (raw document: `target-snapshot-document.json`)."]
    if plan.get("experiment_ok"):
        lines += ["", "## Experiment override", ""] + [f"- {e['feature']}: \"{e['name']}\" ({e['status']})" for e in plan["experiments"]]
        lines += [f"- Reason given: {plan['experiment_ok']}"]
    if plan["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in plan["warnings"]]
    (run.path / "record.md").write_text("\n".join(lines) + "\n")
    return run.path / "record.md"


def cmd_apply(a):
    run = Run.find(a.run, a.approve)
    plan = approved(run, a.approve, a.confirm)
    reh = run.load("rehearsal.json") if run.has("rehearsal.json") else {}
    if not (reh.get("pass") and reh.get("token") == plan["token"]):
        raise Refused("this plan has not passed a rehearsal; run rehearse first")
    if run.has("apply.json"):
        raise Refused("this plan was already applied; make a new plan")
    project, target = plan["project"], plan["to"]
    require_no_change_requests(project, target)
    snapshot = run.load("target-snapshot.json")
    drift = mismatches(live(project, target["key"]), snapshot)
    if drift:
        raise Refused(f"{target['name']} changed since the plan ({', '.join(drift[:3])}); nothing written. Run plan again")
    writer = Writer(project, {target["key"]})
    try:
        writer.run(target["key"], plan["ops"])
    except Failed as e:
        run.save("apply.json", {"done": writer.done, "error": str(e), "after": None})
        rec = write_record(run, plan, "PARTIAL", writer.done, [str(e)])
        say(f"FAILED after {writer.done}/{len(plan['ops'])} changes to {target['name']}; it is partly changed")
        say(f"  restore it: {run.command('rollback', plan['token'], plan['to']['name'])}")
        say(f"  record: {rec}")
        footer()
        raise Failed(str(e))
    after = live(project, target["key"])
    config = mismatches(after, expected(run.load("source.json"), snapshot, plan["features"]))
    types = {k: v["type"] for k, v in snapshot.items()}
    features = set(plan["features"])
    if plan.get("only"):  # the target keeps its own other aspects, so it resolves like the rehearsal, not the source
        like, want, got = "as rehearsed", only_flags(reh["rehearsed"], features), resolve(project, target["key"], plan["probes"])
    else:
        like = f"like {plan['from']['name']}"
        got, src = together(lambda: resolve(project, target["key"], plan["probes"]),
                            lambda: resolve(project, plan["from"]["key"], plan["probes"]))
        want = only_flags(src, features)
    users = compare(got, want, types)
    run.save("apply.json", {"done": writer.done, "after": after})
    rec = write_record(run, plan, "APPLIED", writer.done, config + users)
    say(f"applied {count(writer.done, 'change')} to {target['name']}")
    say(f"  config matches plan: {verdict(config)}")
    say(f"  test users resolve {like}: {verdict(users[:3])}")
    say(f"  record: {rec}")
    say(f"  undo: {run.command('rollback', plan['token'], plan['to']['name'])}")
    footer()
    if config or users:
        raise Failed(f"verification failed; to undo: {run.command('rollback', plan['token'], plan['to']['name'])}")


def cmd_rollback(a):
    run = Run.find(a.run, a.approve)
    plan = approved(run, a.approve, a.confirm)
    if not run.has("apply.json"):
        raise Refused("nothing to roll back: this plan was never applied")
    project, target = plan["project"], plan["to"]
    snapshot, applied = run.load("target-snapshot.json"), run.load("apply.json")
    current = live(project, target["key"])
    if applied.get("after") and not a.force:  # after a full apply, only roll back what this run wrote
        moved = mismatches(current, applied["after"], plan["features"])
        if moved:
            raise Refused(f"{', '.join(moved)} changed after this apply; rollback would overwrite that. "
                          "Pass --force only if the human says so")
    ops = diff(snapshot, current, plan["features"])
    Writer(project, {target["key"]}).run(target["key"], ops)
    left = mismatches(live(project, target["key"]), snapshot)
    say(f"rollback {plan['token']}: {len(ops)} changes to {target['name']} | restored: {verdict(left)}")
    with (run.path / "record.md").open("a") as f:
        f.write(f"\n## Rolled back {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M}Z\n\n{len(ops)} changes; restored: {verdict(left)}\n")
    footer()
    if left:
        raise Failed("rollback did not fully restore the snapshot")


def describe(flag):
    """One flag in one environment, in a few words."""
    bits = ["on" if flag["enabled"] else "off"]
    if flag["value"] is not None:
        v = json.dumps(flag["value"])
        bits[0] += " " + (v if len(v) <= 30 else v[:27] + "...")
    weights = ",".join(f"{k}={pct(w)}" for k, w in sorted(flag["weights"].items()) if w)
    if weights:
        bits.append(f"weights {weights}")
    if flag["overrides"]:
        bits.append("overrides " + ", ".join(o["segment"] for o in flag["overrides"]))
    return ", ".join(bits)


def cmd_status(a):
    """Read-only: which flags differ between the project's environments, grouped by identical state."""
    project = a.project or os.environ.get("FLAGSMITH_PROJECT")
    if not project:
        raise Usage("pass -p/--project or set FLAGSMITH_PROJECT")
    config, envs = together(lambda: cli(["config"], project), lambda: cli(["environment", "list"], project, jq="[.[]|{name,api_key}]"))
    envs = [e for e in envs if not e["name"].startswith(CLONE_PREFIX)]
    if a.envs:
        wanted = [n.strip() for n in a.envs.split(",") if n.strip()]
        envs = [resolve_env(project, n, envs) for n in wanted]
        envs = [{"name": e["name"], "api_key": e["key"]} for e in envs]
    if len(envs) < 2:
        raise Usage("need at least two environments to compare")
    states = together(*[lambda e=e: live(project, e["api_key"]) for e in envs])
    names = list(dict.fromkeys(n for st in states for n in st))
    if a.features:
        project_id = cli(["environment", "document", envs[0]["api_key"]], project, jq=".project.id")
        names = [n for n in select(project, project_id, a.features, {n: None for n in names}) if n in names]
    org = (config.get("organisation") or {}).get("name") or ""
    say(f"status {project} @ {(config.get('apiUrl') or {}).get('value', '?')}{' · ' + org if org else ''} · "
        f"{count(len(envs), 'environment')}: {', '.join(e['name'] for e in envs)}")
    differ = []
    for n in names:
        groups = {}
        for e, st in zip(envs, states):
            flag = st.get(n)
            key = json.dumps(flag, sort_keys=True) if flag else "missing"
            groups.setdefault(key, (flag, []))[1].append(e["name"])
        if len(groups) > 1:
            differ.append(n)
            if len(differ) <= STATUS_LINES:
                say(f"  {n:<18} " + " | ".join(f"{', '.join(where)}: {describe(flag) if flag else 'missing'}" for flag, where in groups.values()))
    if len(differ) > STATUS_LINES:
        say(f"  ... {len(differ) - STATUS_LINES} more differ")
    say(f"same everywhere: {count(len(names) - len(differ), 'flag')}")
    footer(f"promote plan -p {project} --from <source> --to <target> --features <flags>" if differ else "")


def cmd_cleanup(a):
    project = a.project or os.environ.get("FLAGSMITH_PROJECT")
    if not project:
        raise Usage("pass -p/--project or set FLAGSMITH_PROJECT")
    now = time.time()
    stale = []
    for e in cli(["environment", "list"], project, jq="[.[]|{name,api_key}]"):
        if not e["name"].startswith(CLONE_PREFIX):
            continue
        try:
            age = now - int(e["name"].rsplit("-", 1)[1])
        except ValueError:
            age = STALE_CLONE_SECONDS  # unknown age: treat as stale
        if age >= STALE_CLONE_SECONDS:
            stale.append(e)
    if a.dry_run:
        say(f"cleanup would delete {len(stale)} clone(s): {', '.join(e['name'] for e in stale) or '-'}")
    else:
        writer = Writer(project, {e["api_key"] for e in stale})
        for e in stale:
            writer.delete_env(e["api_key"])
        say(f"cleanup: deleted {len(stale)} stale rehearsal clone(s)")
    footer()


def main():
    ap = argparse.ArgumentParser(prog="promote.py", description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split("\n", 2)[2])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan", help="read-only diff, saved as a run")
    p.add_argument("-p", "--project", help="project name or id (or FLAGSMITH_PROJECT)")
    p.add_argument("--from", dest="source", required=True, help="source environment name or key")
    p.add_argument("--to", dest="target", required=True, help="target environment name or key")
    p.add_argument("--features", required=True, help="comma-separated flag names and tag:<label> entries, or 'all'")
    p.add_argument("--exclude", help="comma-separated flags to leave out")
    p.add_argument("--only", help=f"comma-separated aspects to copy: {', '.join(ASPECTS)} (default: all)")
    p.add_argument("--no-rehearse", action="store_true", help="only list the changes; rehearse later")
    p.add_argument("--experiment-ok", metavar="REASON", help="promote flags that are in a running experiment; the human's reason goes in the record")
    for name, text in (("rehearse", "try the plan on a throwaway clone"), ("apply", "write the approved plan"),
                       ("rollback", "restore the plan's snapshot")):
        s = sub.add_parser(name, help=text)
        s.add_argument("--run", help="run id (default: the latest)")
        if name != "rehearse":
            s.add_argument("--approve", required=True, help="the token the human approved")
            s.add_argument("--confirm", help="the target environment's name, as the human typed it")
        if name == "rollback":
            s.add_argument("--force", action="store_true", help="overwrite changes made after the apply")
    st = sub.add_parser("status", help="read-only: which flags differ between environments")
    st.add_argument("-p", "--project", help="project name or id (or FLAGSMITH_PROJECT)")
    st.add_argument("--envs", help="comma-separated environments to compare (default: all)")
    st.add_argument("--features", help="comma-separated flag names and tag:<label> entries (default: all)")
    c = sub.add_parser("cleanup", help="delete stale rehearsal clones")
    c.add_argument("-p", "--project")
    c.add_argument("--dry-run", action="store_true", help="list them only")
    a = ap.parse_args()
    commands = {"status": cmd_status, "plan": cmd_plan, "rehearse": cmd_rehearse, "apply": cmd_apply, "rollback": cmd_rollback, "cleanup": cmd_cleanup}
    try:
        commands[a.cmd](a)
    except Usage as e:
        print(f"usage error: {e}", file=sys.stderr)
        sys.exit(2)
    except Refused as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        sys.exit(3)
    except Failed as e:
        print(f"FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    except (KeyError, TypeError, json.JSONDecodeError) as e:
        print(f"FAILED: unexpected Flagsmith data ({type(e).__name__}: {e}); nothing further was written", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
