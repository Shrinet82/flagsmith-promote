#!/usr/bin/env python3
"""A fake `flagsmith` CLI (v2 subset) for offline tests.

State lives in the JSON file named by $FAKE_FLAGSMITH_STATE. It mirrors the
real CLI's observable behaviour that promote.py depends on:

- writes refuse without --yes when there is no terminal
- a new segment override is appended at the lowest priority
- `environment clone` copies every flag state and segment override
- `environment document` has the same shape as the real local-eval document
- `evaluate` resolves segment overrides in priority order (EQUAL and IN only)

$FAKE_FAIL_ON makes any command whose argv contains that string fail, to
simulate a partial apply. $FAKE_STALE_DOCUMENT freezes each environment's
document at its first read, like Flagsmith Cloud's cached document; the other
reads (`flag list`, `flag get`, `evaluate`) stay live.
"""
import copy
import fcntl
import json
import os
import subprocess
import sys

STATE = os.environ["FAKE_FLAGSMITH_STATE"]


def load():
    with open(STATE) as f:
        return json.load(f)


def save(state):
    with open(STATE, "w") as f:
        json.dump(state, f, indent=1)


def die(msg, code=1):
    sys.stderr.write(f"Error: {msg}\nUsage:\n  flagsmith ... (usage text the real CLI prints)\n")
    sys.exit(code)


def parse(argv):
    opts, rest, multi = {}, [], {"--trait": [], "--weight": []}
    flags = {"--json", "--yes", "--enable", "--disable", "--no-input"}
    i = 0
    while i < len(argv):
        a = argv[i]
        if a in flags:
            opts[a] = True
        elif a in multi:
            multi[a].append(argv[i + 1])
            i += 1
        elif a.startswith("-"):
            opts[a] = argv[i + 1]
            i += 1
        else:
            rest.append(a)
        i += 1
    opts.update(multi)
    return opts, rest


def env_by(state, ref):
    for key, e in state["environments"].items():
        if ref in (key, e["name"]):
            return key, e
    die(f'environment "{ref}" not found')


def coerce(value, typ):
    if typ == "integer":
        return int(value)
    if typ == "boolean":
        return value == "true"
    return value


def out(obj, opts):
    if opts.get("--jq"):
        p = subprocess.run(["jq", "-c", opts["--jq"]], input=json.dumps(obj), capture_output=True, text=True, check=True)
        print(p.stdout.strip())
    elif opts.get("--json"):
        print(json.dumps(obj, indent=2))
    else:
        print(obj if isinstance(obj, str) else json.dumps(obj))


def require_yes(opts, what):
    if not opts.get("--yes"):
        die(f'pass --yes to confirm "{what}?" without an interactive terminal')


def fs_id(state, key, feature, segment):
    """A stable id per (environment, feature, segment), like Flagsmith's feature-state ids."""
    ids = state.setdefault("fs_ids", {})
    ref = f"{key}|{feature}|{segment}"
    if ref not in ids:
        ids[ref] = len(ids) + 100
    return ids[ref]


def by_fs_id(state, wanted):
    for ref, i in state.get("fs_ids", {}).items():
        if i == wanted:
            key, feature, segment = ref.split("|")
            fs = state["environments"][key]["features"][feature]
            if segment == "None":
                return fs
            return next(o for o in fs["overrides"] if o["segment"] == segment)
    die(f"feature state {wanted} not found")


def document(state, key):
    env = state["environments"][key]
    fstates, segs = [], {}
    for fname, fs in env["features"].items():
        meta = state["features"][fname]

        def mv(weights):
            res = []
            for opt in meta.get("options", []):
                ref = opt.get("key") or str(opt["id"])
                if ref in weights:
                    res.append({"multivariate_feature_option": {"id": opt["id"], "key": opt.get("key"), "value": opt["value"]},
                                "percentage_allocation": weights[ref]})
            return res

        fstates.append({"django_id": fs_id(state, key, fname, None), "enabled": fs["enabled"], "feature": {"id": meta["id"], "name": fname, "type": meta["type"]},
                        "feature_segment": None, "feature_state_value": fs["value"],
                        "multivariate_feature_state_values": mv(fs.get("weights", {}))})
        for prio, ov in enumerate(fs["overrides"]):
            segs.setdefault(ov["segment"], []).append(
                {"django_id": fs_id(state, key, fname, ov["segment"]), "enabled": ov["enabled"], "feature": {"id": meta["id"], "name": fname, "type": meta["type"]},
                 "feature_segment": {"priority": prio}, "feature_state_value": ov["value"],
                 "multivariate_feature_state_values": mv(ov.get("weights", {}))})
    segments = [{"id": s["id"], "name": name, "rules": s["rules"], "feature_states": segs.get(name, [])}
                for name, s in state["segments"].items()]
    return {"api_key": key, "name": env["name"], "feature_states": fstates, "identity_overrides": env.get("identity_overrides", []),
            "project": {"id": 1, "name": state["project"], "segments": segments}}


def matches(rule, traits):
    checks = [cond_ok(c, traits) for c in rule.get("conditions", [])] + [matches(r, traits) for r in rule.get("rules", [])]
    if rule["type"] == "ALL":
        return all(checks)
    if rule["type"] == "ANY":
        return any(checks)
    return not any(checks)


def _order(trait, value):
    """Compare a trait with a condition value the way Flagsmith does: semver, then numbers. None if not comparable."""
    if str(value).endswith(":semver"):
        try:
            return tuple(map(int, str(trait).split("."))), tuple(map(int, str(value)[:-7].split(".")))
        except ValueError:
            return None
    try:
        return float(trait), float(value)
    except ValueError:
        return None


def cond_ok(c, traits):
    prop, op, value = c.get("property_", c.get("property")), c["operator"], c.get("value")
    if op == "IS_NOT_SET":
        return prop not in traits
    if prop not in traits:
        return False
    t = traits[prop]
    if op == "IS_SET":
        return True
    if op == "EQUAL":
        return str(t) == str(value)
    if op == "NOT_EQUAL":
        return str(t) != str(value)
    if op == "IN":
        return str(t) in str(value).split(",")
    if op == "CONTAINS":
        return str(value) in str(t)
    if op == "NOT_CONTAINS":
        return str(value) not in str(t)
    if op == "REGEX":
        import re
        return re.search(str(value), str(t)) is not None
    pair = _order(t, value)
    if pair and op in ("GREATER_THAN", "GREATER_THAN_INCLUSIVE", "LESS_THAN", "LESS_THAN_INCLUSIVE"):
        a, b = pair
        return {"GREATER_THAN": a > b, "GREATER_THAN_INCLUSIVE": a >= b, "LESS_THAN": a < b, "LESS_THAN_INCLUSIVE": a <= b}[op]
    return False


def evaluate(state, key, traits):
    env = state["environments"][key]
    res = {}
    for fname, fs in env["features"].items():
        hit = None
        for ov in fs["overrides"]:
            if all(matches(r, traits) for r in state["segments"][ov["segment"]]["rules"]):
                hit = ov
                break
        src = hit or fs
        reason = f"TARGETING_MATCH; segment={hit['segment']}" if hit else "DEFAULT"
        res[fname] = {"name": fname, "enabled": src["enabled"], "value": src["value"], "reason": reason}
    return {"$schema": "https://raw.githubusercontent.com/Flagsmith/flagsmith/main/sdk/evaluation-result.json", "flags": res}


def main(argv):
    fail = os.environ.get("FAKE_FAIL_ON")
    if fail and fail in " ".join(argv):
        die(f"simulated failure on {fail}")
    opts, rest = parse(argv)
    state = load()
    cmd = rest[:2]

    if cmd == ["config"]:
        return out({"apiUrl": {"value": "http://fake.flagsmith"}, "organisation": {"value": 1, "name": "Fake Org"}}, opts)
    if cmd == ["environment", "list"]:
        return out([{"name": e["name"], "api_key": k} for k, e in state["environments"].items()], opts)
    if cmd == ["environment", "get"]:
        key, e = env_by(state, rest[2])
        return out({"name": e["name"], "api_key": key, "use_v2_feature_versioning": False, **e.get("settings", {})}, opts)
    if cmd == ["environment", "document"]:
        key, _ = env_by(state, rest[2])
        doc = document(state, key)
        if os.environ.get("FAKE_STALE_DOCUMENT"):
            doc = state.setdefault("doc_cache", {}).setdefault(key, doc)
        save(state)
        return out(doc, opts)
    if cmd == ["environment", "clone"]:
        key, e = env_by(state, rest[2])
        require_yes(opts, f"Clone {e['name']}")
        new_key = f"clone{len(state['environments'])}{key[:6]}"
        clone = copy.deepcopy(e)
        clone["name"] = rest[3]
        clone["identity_overrides"] = []
        state["environments"][new_key] = clone
        save(state)
        sys.stderr.write(f"✓ Cloned {e['name']} into {rest[3]} ({new_key})\n")
        return out({"name": rest[3], "api_key": new_key}, opts)
    if cmd == ["environment", "delete"]:
        key, e = env_by(state, rest[2])
        require_yes(opts, f"Delete {e['name']}")
        del state["environments"][key]
        save(state)
        return sys.stderr.write(f"✓ Deleted environment {e['name']}\n")

    if rest[:1] == ["api"]:
        path = rest[1]
        if not opts.get("-X") and "/featurestates/?feature=" in path:
            key = path.split("/")[3]
            fid = int(path.split("feature=")[1])
            fname = next(n for n, m in state["features"].items() if m["id"] == fid)
            return out({"results": [{"id": fs_id(state, key, fname, None), "feature_segment": None, "identity": None}]}, opts)
        if not opts.get("-X") and "/experiments/" in path:  # same shape as the real list endpoint
            key = path.split("/")[3]
            items = [{"id": i + 1, "name": e["name"], "status": e["status"],
                      "feature": {"id": state["features"][e["feature"]]["id"], "name": e["feature"]}}
                     for i, e in enumerate(state.get("experiments", {}).get(key, []))]
            return out({"count": len(items), "next": None, "results": items}, opts)
        if not opts.get("-X") and path.startswith("api/v1/projects/1/tags/"):
            return out({"count": len(state.get("tags", {})), "next": None,
                        "results": [{"id": i, "label": label} for label, i in state.get("tags", {}).items()]}, opts)
        if not opts.get("-X") and path.startswith("api/v1/projects/1/features/"):
            return out({"count": len(state["features"]), "next": None,
                        "results": [{"id": m["id"], "name": n, "tags": m.get("tags", [])} for n, m in state["features"].items()]}, opts)
        if opts.get("-X") == "PATCH" and "/featurestates/" in path:
            body = json.loads(sys.stdin.read())
            target = by_fs_id(state, int(path.rstrip("/").split("/")[-1]))
            if "feature_state_value" in body:
                target["value"] = body["feature_state_value"]
            save(state)
            return print(json.dumps({"feature_state_value": target["value"]}))
        die(f"fake api does not implement {path}")
    if rest[:1] in (["evaluate"], ["eval"]):
        key, _ = env_by(state, opts["-e"])
        traits = dict(t.split("=", 1) for t in opts["--trait"])
        return out(evaluate(state, key, traits), opts)

    if rest[0] == "flag":
        key, env = env_by(state, opts["-e"])
        fname = rest[2] if len(rest) > 2 else None
        if rest[1] == "list" and "--feature" in opts:
            fs = env["features"][opts["--feature"]]
            return out([{"feature": opts["--feature"], "segment": {"name": o["segment"]}, "priority": p,
                         "enabled": o["enabled"], "value": o["value"]} for p, o in enumerate(fs["overrides"])], opts)
        if rest[1] == "list":
            return out([{"feature": n, "type": state["features"][n]["type"].lower(), "enabled": f["enabled"], "value": f["value"],
                         "segment_overrides": len(f["overrides"])} for n, f in env["features"].items()], opts)
        if rest[1] == "get" and fname in env["features"]:
            f, meta = env["features"][fname], state["features"][fname]
            return out({"feature": fname, "type": meta["type"].lower(), "enabled": f["enabled"], "value": f["value"],
                        "segment_overrides": len(f["overrides"]),
                        "variants": [{"id": o["id"], "key": o.get("key"), "value": o["value"],
                                      "weight": f.get("weights", {}).get(o.get("key") or str(o["id"]), 0)} for o in meta.get("options", [])]}, opts)
        if fname not in env["features"]:
            die(f'feature "{fname}" not found')
        fs = env["features"][fname]
        if rest[1] == "update":
            require_yes(opts, f"Update {fname} in environment {env['name']}")
            seg = opts.get("--segment")
            if seg:
                if seg not in state["segments"]:
                    die(f'segment "{seg}" not found')
                target = next((o for o in fs["overrides"] if o["segment"] == seg), None)
                if target is None:
                    target = {"segment": seg, "enabled": False, "value": fs["value"], "weights": {}}  # real CLI: inherits the default value
                    fs["overrides"].append(target)
            else:
                target = fs
            if opts.get("--enable"):
                target["enabled"] = True
            if opts.get("--disable"):
                target["enabled"] = False
            if "--value" in opts:
                target["value"] = coerce(opts["--value"], opts.get("--type", "string"))
            for w in ",".join(opts["--weight"]).split(",") if opts["--weight"] else []:
                k, v = w.split("=")
                target.setdefault("weights", {})[k] = float(v) if "." in v else int(v)
            save(state)
            return sys.stderr.write(f"✓ Updated {fname}\n")
        if rest[1] == "delete":
            require_yes(opts, f"Delete override of {fname}")
            seg = opts["--segment"]
            before = len(fs["overrides"])
            fs["overrides"] = [o for o in fs["overrides"] if o["segment"] != seg]
            if len(fs["overrides"]) == before:
                die(f'no override for segment "{seg}"')
            save(state)
            return sys.stderr.write(f"✓ Deleted override {seg}\n")
        if rest[1] == "reorder":
            require_yes(opts, f"Reorder {fname}")
            order = rest[3:]
            by = {o["segment"]: o for o in fs["overrides"]}
            if sorted(order) != sorted(by):
                die("reorder must list every segment override exactly once")
            fs["overrides"] = [by[s] for s in order]
            save(state)
            return sys.stderr.write(f"✓ Reordered {fname}\n")
    die(f"fake CLI does not implement: {' '.join(argv)}")


if __name__ == "__main__":
    # One call at a time: promote.py runs reads in parallel, and every call here rewrites the state file.
    with open(STATE + ".lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        main(sys.argv[1:])
