#!/usr/bin/env python3
"""Create the demo project: a release sitting in Staging, waiting to go to Production.

  python demo/seed.py --project promote-demo [--suffix -run2]

--suffix names the pair Staging<suffix>/Production<suffix>, so one project can hold
several independent copies (self-hosted open source allows one project per org).

Staging carries a release (checkout-v2 for beta testers, new banner copy with a
German override for EU customers, a higher item limit, a 50/50 pricing test).
Production still runs the old config; both environments hold enterprise customers back from the new checkout.
debug-panel is on in Staging and must never reach Production.
Needs an authenticated `flagsmith` CLI (or $FLAGSMITH_BIN) with org access.
"""
import argparse
import json
import os
import subprocess
import tempfile

BIN = os.environ.get("FLAGSMITH_BIN", "flagsmith")

SEGMENTS = {
    "beta-testers": {"type": "ALL", "rules": [{"type": "ANY", "conditions": [
        {"property": "beta", "operator": "EQUAL", "value": "true"}]}]},
    "eu-customers": {"type": "ALL", "rules": [{"type": "ANY", "conditions": [
        {"property": "country", "operator": "IN", "value": "DE,FR,ES,IT,NL"}]}]},
    "enterprise": {"type": "ALL", "rules": [{"type": "ANY", "conditions": [
        {"property": "plan", "operator": "EQUAL", "value": "enterprise"}]}]},
}


def fs(project, *args, env=None, quiet=True):
    cmd = [BIN, "-p", project] + (["-e", env] if env else []) + list(args) + ["--yes"]
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode:
        raise SystemExit(f"failed: {' '.join(args)}: {(p.stderr or p.stdout).splitlines()[0]}")
    return p.stdout


def names(project, kind):
    return {x["name"] for x in json.loads(fs(project, kind, "list", "--json"))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", default="promote-demo")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    project = a.project
    existing = subprocess.run([BIN, "project", "list", "--json"], capture_output=True, text=True, check=True)
    if project not in {p["name"] for p in json.loads(existing.stdout)}:
        subprocess.run([BIN, "project", "create", project, "--yes"], capture_output=True, text=True, check=True)
    keys = {}
    for name in ("Staging", "Production"):
        out = json.loads(fs(project, "environment", "create", name + a.suffix, "--json"))
        keys[name] = out["api_key"]
    have = names(project, "segment")
    with tempfile.TemporaryDirectory() as tmp:
        for seg, rules in SEGMENTS.items():
            if seg in have:
                continue
            path = os.path.join(tmp, f"{seg}.json")
            with open(path, "w") as f:
                json.dump(rules, f)
            fs(project, "segment", "create", seg, "--rules", f"@{path}")
    have = names(project, "feature")
    if "checkout-v2" not in have:
        fs(project, "feature", "create", "checkout-v2", "--description", "New checkout flow")
        fs(project, "feature", "create", "banner-text", "--value", "Welcome", "--enabled")
        fs(project, "feature", "create", "max-items", "--value", "10", "--enabled")
        fs(project, "feature", "create", "pricing-layout", "--value", "control", "--enabled")
        fs(project, "feature", "variant", "add", "pricing-layout", "--value", "annual-first", "--key", "annual", "--weight", "0")
        fs(project, "feature", "create", "debug-panel", "--description", "Internal debug tools")

    stg, prd = keys["Staging"], keys["Production"]
    # The release, as tested in Staging.
    fs(project, "flag", "update", "checkout-v2", "--enable", env=stg)
    fs(project, "flag", "update", "checkout-v2", "--segment", "beta-testers", "--enable", env=stg)
    fs(project, "flag", "update", "checkout-v2", "--segment", "enterprise", "--disable", env=stg)
    fs(project, "flag", "update", "banner-text", "--value", "Welcome to the new checkout", env=stg)
    fs(project, "flag", "update", "banner-text", "--segment", "eu-customers", "--enable", "--value", "Willkommen", env=stg)
    fs(project, "flag", "update", "max-items", "--value", "25", "--type", "integer", env=stg)
    fs(project, "flag", "update", "pricing-layout", "--weight", "annual=50", env=stg)
    fs(project, "flag", "update", "debug-panel", "--enable", env=stg)
    # Production today: old config, and enterprise customers held back from the new checkout.
    fs(project, "flag", "update", "checkout-v2", "--segment", "enterprise", "--disable", env=prd)
    print(json.dumps({"project": project, "environments": {k + a.suffix: v for k, v in keys.items()}}))


if __name__ == "__main__":
    main()
