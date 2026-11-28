"""End-to-end tests for promote.py against the fake CLI (no network, no Flagsmith)."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROMOTE = ROOT / "skills" / "flagsmith-promote" / "scripts" / "promote.py"
FAKE = Path(__file__).resolve().parent / "fake_flagsmith.py"

BETA = [{"type": "ALL", "rules": [{"type": "ANY", "conditions": [{"property_": "beta", "operator": "EQUAL", "value": "true"}], "rules": []}], "conditions": []}]
EU = [{"type": "ALL", "rules": [{"type": "ANY", "conditions": [{"property_": "country", "operator": "IN", "value": "DE,FR,ES"}], "rules": []}], "conditions": []}]


def flag(enabled=False, value=None, weights=None, overrides=None):
    return {"enabled": enabled, "value": value, "weights": weights or {}, "overrides": overrides or []}


def ov(segment, enabled, value=None, weights=None):
    return {"segment": segment, "enabled": enabled, "value": value, "weights": weights or {}}


def seed():
    return {
        "project": "demo",
        "segments": {"beta-testers": {"id": 1, "rules": BETA}, "eu-customers": {"id": 2, "rules": EU}},
        "features": {
            "checkout-v2": {"id": 1, "type": "STANDARD"},
            "banner-text": {"id": 2, "type": "STANDARD"},
            "max-items": {"id": 3, "type": "STANDARD"},
            "pricing-layout": {"id": 4, "type": "MULTIVARIATE", "options": [{"id": 1, "key": "annual", "value": "annual-first"}]},
            "debug-panel": {"id": 5, "type": "STANDARD"},
        },
        "environments": {
            "stgkey": {"name": "Staging", "settings": {"minimum_change_request_approvals": None}, "features": {
                "checkout-v2": flag(True, overrides=[ov("beta-testers", True), ov("eu-customers", False)]),
                "banner-text": flag(True, "Welcome to v2"),
                "max-items": flag(True, 25),
                "pricing-layout": flag(True, "control", {"annual": 50}),
                "debug-panel": flag(True),
            }},
            "prdkey": {"name": "Production", "settings": {"minimum_change_request_approvals": None}, "features": {
                "checkout-v2": flag(False, overrides=[ov("eu-customers", False)]),
                "banner-text": flag(True, "Welcome"),
                "max-items": flag(True, 10),
                "pricing-layout": flag(True, "control", {"annual": 0}),
                "debug-panel": flag(False),
            }},
        },
    }


FEATURES = "checkout-v2,banner-text,max-items,pricing-layout"


class PromoteTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.state = Path(self.dir.name) / "state.json"
        self.write_state(seed())
        bindir = Path(self.dir.name) / "bin"
        bindir.mkdir()
        shim = bindir / "flagsmith"
        shim.write_text(f"#!/bin/sh\nexec {sys.executable} {FAKE} \"$@\"\n")
        shim.chmod(0o755)
        self.env = {**os.environ, "FAKE_FLAGSMITH_STATE": str(self.state), "FLAGSMITH_BIN": str(shim)}

    def tearDown(self):
        self.dir.cleanup()

    def write_state(self, s):
        self.state.write_text(json.dumps(s))

    def read_state(self):
        return json.loads(self.state.read_text())

    def run_promote(self, *args, extra_env=None, ok=True):
        p = subprocess.run([sys.executable, str(PROMOTE), *args], cwd=self.dir.name, capture_output=True, text=True,
                           env={**self.env, **(extra_env or {})})
        if ok:
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        return p

    def plan(self, features=FEATURES, *extra):
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", features, *extra)
        return p, re.search(r"plan ([0-9a-f]{8})", p.stdout).group(1)

    def prod(self):
        return self.read_state()["environments"]["prdkey"]["features"]

    # plan -------------------------------------------------------------------

    def test_plan_lists_every_change_and_writes_nothing(self):
        before = self.read_state()["environments"]
        p, _ = self.plan()
        out = p.stdout
        self.assertIn("checkout-v2", out)
        self.assertIn("+ override beta-testers", out)
        self.assertIn("reorder", out)
        self.assertIn('"Welcome" -> "Welcome to v2"', out)
        self.assertIn("10 -> 25", out)
        self.assertIn("annual 0 -> 50", out)
        self.assertIn("not copied: debug-panel (differ, not selected)", out)
        self.assertEqual(self.read_state()["environments"], before)

    def test_plan_output_stays_small(self):
        p, _ = self.plan()
        self.assertLessEqual(len(p.stdout.splitlines()), 20, p.stdout)

    def test_plan_with_nothing_to_do(self):
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", "debug-panel",
                             "--exclude", "debug-panel")
        self.assertIn("nothing to promote", p.stdout)

    def test_plan_selects_flags_by_tag(self):
        s = self.read_state()
        s["tags"] = {"release-42": 7}
        for f in ("checkout-v2", "max-items"):
            s["features"][f]["tags"] = [7]
        self.write_state(s)
        p, _ = self.plan("tag:release-42", "--no-rehearse")
        self.assertIn("2 flags", p.stdout)
        self.assertIn("checkout-v2", p.stdout)
        self.assertIn("max-items", p.stdout)
        self.assertNotIn("banner-text        default", p.stdout)
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", "tag:nope", ok=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("nope", p.stderr)

    def test_only_enabled_moves_the_on_off_state_and_nothing_else(self):
        p, token = self.plan("checkout-v2,banner-text", "--only", "enabled")
        self.assertIn("aspects: enabled", p.stdout)
        self.assertIn("1 flag, 1 change ", p.stdout)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.assertIn("test users resolve as rehearsed: PASS", p.stdout)
        prod = self.prod()
        self.assertTrue(prod["checkout-v2"]["enabled"])
        self.assertEqual([o["segment"] for o in prod["checkout-v2"]["overrides"]], ["eu-customers"])
        self.assertEqual(prod["banner-text"]["value"], "Welcome")

    def test_only_overrides_copies_overrides_and_their_order(self):
        _, token = self.plan("checkout-v2", "--only", "overrides")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        prod = self.prod()["checkout-v2"]
        self.assertEqual([o["segment"] for o in prod["overrides"]], ["beta-testers", "eu-customers"])
        self.assertFalse(prod["enabled"], "the default was not selected")

    def test_only_rejects_unknown_aspect(self):
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", FEATURES,
                             "--only", "colour", ok=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("colour", p.stderr)

    # Flagsmith Cloud: the environment document is a cache that lags behind writes -------

    def test_cached_document_still_gives_a_verified_promotion(self):
        stale = {"FAKE_STALE_DOCUMENT": "1"}
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", FEATURES,
                             extra_env=stale)
        self.assertIn("config PASS", p.stdout)
        token = re.search(r"plan ([0-9a-f]{8})", p.stdout).group(1)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", extra_env=stale)
        self.assertIn("config matches plan: PASS", p.stdout)
        p = self.run_promote("rollback", "--approve", token, "--confirm", "Production", extra_env=stale)
        self.assertIn("restored: PASS", p.stdout)

    def test_cached_document_does_not_hide_a_hotfix(self):
        stale = {"FAKE_STALE_DOCUMENT": "1"}
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", FEATURES,
                             extra_env=stale)
        token = re.search(r"plan ([0-9a-f]{8})", p.stdout).group(1)
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["max-items"]["value"] = 99
        self.write_state(s)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", extra_env=stale, ok=False)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertEqual(self.prod()["max-items"]["value"], 99)

    def test_status_compares_every_environment_and_writes_nothing(self):
        s = self.read_state()
        dev = json.loads(json.dumps(s["environments"]["prdkey"]))
        dev["name"] = "Development"
        dev["features"]["debug-panel"]["enabled"] = True
        s["environments"]["devkey"] = dev
        rehearsal = json.loads(json.dumps(dev))
        rehearsal["name"] = "promote-rehearsal-x-1"
        s["environments"]["clonekey"] = rehearsal
        self.write_state(s)
        before = self.read_state()["environments"]
        p = self.run_promote("status", "-p", "demo")
        out = p.stdout
        self.assertIn("http://fake.flagsmith", out)
        self.assertIn("3 environments", out)
        self.assertNotIn("promote-rehearsal", out)
        self.assertRegex(out, r"checkout-v2 +Staging: on, overrides beta-testers, eu-customers \| Production, Development: off")
        self.assertRegex(out, r"debug-panel +Staging, Development: on \| Production: off")
        self.assertLessEqual(len(out.splitlines()), 10, out)
        self.assertEqual(self.read_state()["environments"], before)

    def test_plan_rejects_unknown_feature(self):
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", "nope", ok=False)
        self.assertEqual(p.returncode, 2)
        self.assertIn("nope", p.stderr)

    # rehearse ---------------------------------------------------------------

    def test_plan_rehearses_in_the_same_call(self):
        before = self.prod()
        p, token = self.plan()
        self.assertIn("config PASS", p.stdout)
        self.assertIn("rollback PASS", p.stdout)
        self.assertRegex(p.stdout, rf"APPROVAL REQUIRED.*apply --approve {token}")
        self.assertNotIn("--run", p.stdout, "the token alone finds the run")
        self.assertLessEqual(len(p.stdout.splitlines()), 12, p.stdout)
        self.assertEqual(self.prod(), before)
        names = [e["name"] for e in self.read_state()["environments"].values()]
        self.assertEqual(sorted(names), ["Production", "Staging"], "rehearsal clone must be deleted")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")

    def test_plan_says_who_changes(self):
        p, _ = self.plan()
        line = next(l for l in p.stdout.splitlines() if l.startswith("who changes:"))
        self.assertIn("checkout-v2: 3 of 4 test users (no segment, beta-testers, beta-testers+eu-customers)", line)
        self.assertIn("banner-text: all 4", line)
        self.assertIn("max-items: all 4", line)
        self.assertNotIn("pricing-layout", line, "a weight change moves no one's on/off")

    def test_test_users_cover_comparison_and_semver_segments(self):
        rule = lambda prop, op, value: [{"type": "ALL", "rules": [{"type": "ANY", "rules": [], "conditions": [
            {"property_": prop, "operator": op, "value": value}]}], "conditions": []}]
        s = self.read_state()
        s["segments"]["power-users"] = {"id": 3, "rules": rule("orders", "GREATER_THAN", "10")}
        s["segments"]["app-v2"] = {"id": 4, "rules": rule("app_version", "GREATER_THAN_INCLUSIVE", "2.0.0:semver")}
        s["segments"]["outsiders"] = {"id": 5, "rules": rule("email", "NOT_CONTAINS", "@acme.test")}
        s["environments"]["stgkey"]["features"]["max-items"]["overrides"] = [
            ov("power-users", True, 100), ov("app-v2", True, 50), ov("outsiders", True, 40)]
        self.write_state(s)
        p, _ = self.plan("max-items")
        self.assertNotIn("no test user for", p.stdout)
        self.assertIn("test users 5 x", p.stdout, "no segment, plus one each for power-users, app-v2, outsiders, plus a pair")
        self.assertIn("0 unexpected", p.stdout)
        probes = json.loads(next(Path(self.dir.name, ".flagsmith-promote").glob("*/plan.json")).read_text())["probes"]
        ids = {pr["id"] for pr in probes}
        for seg in ("power-users", "app-v2", "outsiders"):
            self.assertIn(f"promote-probe-{seg}", ids)

    def test_rehearse_passes_on_a_clone_and_leaves_production_alone(self):
        before = self.prod()
        _, token = self.plan(FEATURES, "--no-rehearse")
        p = self.run_promote("rehearse")
        self.assertIn("config PASS", p.stdout)
        self.assertIn("rollback PASS", p.stdout)
        self.assertIn("APPROVAL REQUIRED", p.stdout)
        self.assertIn(f"--approve {token}", p.stdout)
        self.assertEqual(self.prod(), before)
        names = [e["name"] for e in self.read_state()["environments"].values()]
        self.assertEqual(sorted(names), ["Production", "Staging"], "rehearsal clone must be deleted")

    def test_rehearse_checks_bystander_users(self):
        self.plan()
        p = self.run_promote("rehearse")
        self.assertRegex(p.stdout, r"test users \d+ x")
        self.assertIn("0 unexpected", p.stdout)

    # apply guards -------------------------------------------------------------

    def test_apply_refuses_without_rehearsal(self):
        _, token = self.plan(FEATURES, "--no-rehearse")
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertIn("rehearse", p.stderr)

    def test_apply_needs_the_target_name_typed(self):
        _, token = self.plan()
        before = self.prod()
        p = self.run_promote("apply", "--approve", token, ok=False)
        self.assertEqual(p.returncode, 3, p.stderr)
        self.assertIn("--confirm", p.stderr)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Staging", ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertIn("Production", p.stderr)
        self.assertEqual(self.prod(), before, "nothing written without the typed name")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        p = self.run_promote("rollback", "--approve", token, ok=False)
        self.assertEqual(p.returncode, 3)

    def test_running_experiment_in_the_target_blocks_the_plan(self):
        s = self.read_state()
        s["experiments"] = {"prdkey": [{"name": "annual-first test", "status": "running", "feature": "pricing-layout"}]}
        self.write_state(s)
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", FEATURES, ok=False)
        self.assertEqual(p.returncode, 3, p.stdout + p.stderr)
        self.assertIn("annual-first test", p.stderr)
        self.plan("checkout-v2,banner-text")  # flags outside the experiment still promote
        p, token = self.plan(FEATURES, "--experiment-ok", "the test ended early; product signed off")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        record = next(Path(self.dir.name, ".flagsmith-promote").glob(f"*-{token}/record.md")).read_text()
        self.assertIn("the test ended early; product signed off", record)

    def test_token_finds_its_own_run(self):
        _, first = self.plan("max-items")
        self.plan("banner-text")
        self.run_promote("apply", "--approve", first, "--confirm", "Production")
        prod = self.prod()
        self.assertEqual(prod["max-items"]["value"], 25)
        self.assertEqual(prod["banner-text"]["value"], "Welcome", "the later plan was not approved")

    def test_apply_refuses_wrong_token(self):
        self.plan()
        self.run_promote("rehearse")
        p = self.run_promote("apply", "--approve", "deadbeef", "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)

    def test_apply_refuses_when_target_drifted(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["banner-text"]["value"] = "Hotfix"
        self.write_state(s)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertIn("changed since the plan", p.stderr)
        self.assertEqual(self.prod()["banner-text"]["value"], "Hotfix")

    def test_apply_refuses_change_request_environment(self):
        s = self.read_state()
        s["environments"]["prdkey"]["settings"]["minimum_change_request_approvals"] = 1
        self.write_state(s)
        p = self.run_promote("plan", "-p", "demo", "--from", "Staging", "--to", "Production", "--features", FEATURES, ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertIn("change requests", p.stderr)
        p = self.run_promote("rehearse", ok=False)
        self.assertEqual(p.returncode, 3)

    # apply + rollback ---------------------------------------------------------

    def test_apply_promotes_selected_flags_only(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.assertIn("config matches plan: PASS", p.stdout)
        self.assertRegex(p.stdout, rf"undo: python3 \S+ rollback --approve {token}")
        prod, stg = self.prod(), self.read_state()["environments"]["stgkey"]["features"]
        for f in FEATURES.split(","):
            self.assertEqual(prod[f], stg[f], f)
        self.assertFalse(prod["debug-panel"]["enabled"], "unselected flag must not move")
        records = list(Path(self.dir.name).glob(".flagsmith-promote/*/record.md"))
        self.assertEqual(len(records), 1)
        self.assertIn("Rollback", records[0].read_text())

    def test_rollback_restores_snapshot(self):
        before = self.prod()
        _, token = self.plan()
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        p = self.run_promote("rollback", "--approve", token, "--confirm", "Production")
        self.assertIn("restored: PASS", p.stdout)
        self.assertEqual(self.prod(), before)

    def test_partial_apply_stops_and_rollback_recovers(self):
        before = self.prod()
        _, token = self.plan()
        self.run_promote("rehearse")
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", extra_env={"FAKE_FAIL_ON": "max-items"}, ok=False)
        self.assertEqual(p.returncode, 1)
        self.assertRegex(p.stdout, rf"python3 \S+ rollback --approve {token}")
        self.assertNotIn("Usage:", p.stdout + p.stderr, "CLI usage dumps must not reach the agent")
        self.assertIn("PARTIAL", next(Path(self.dir.name).glob(".flagsmith-promote/*/record.md")).read_text())
        self.run_promote("rollback", "--approve", token, "--confirm", "Production")
        self.assertEqual(self.prod(), before)

    def test_override_deleted_when_missing_in_source(self):
        s = self.read_state()
        s["environments"]["stgkey"]["features"]["checkout-v2"]["overrides"] = [ov("beta-testers", True)]
        self.write_state(s)
        p, token = self.plan("checkout-v2")
        self.assertIn("- override eu-customers", p.stdout)
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.assertEqual([o["segment"] for o in self.prod()["checkout-v2"]["overrides"]], ["beta-testers"])

    def test_priority_only_change_is_a_reorder(self):
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["checkout-v2"]["overrides"] = [ov("eu-customers", False), ov("beta-testers", True)]
        s["environments"]["prdkey"]["features"]["checkout-v2"]["enabled"] = True
        self.write_state(s)
        p, token = self.plan("checkout-v2")
        self.assertIn("reorder", p.stdout)
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.assertEqual([o["segment"] for o in self.prod()["checkout-v2"]["overrides"]], ["beta-testers", "eu-customers"])

    def test_null_value_is_promoted_and_rolled_back(self):
        s = self.read_state()
        s["environments"]["stgkey"]["features"]["banner-text"]["value"] = None
        self.write_state(s)
        before = self.prod()
        p, token = self.plan("banner-text")
        self.assertIn("-> null (feature-state API)", p.stdout)
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.assertIsNone(self.prod()["banner-text"]["value"])
        self.run_promote("rollback", "--approve", token, "--confirm", "Production")
        self.assertEqual(self.prod(), before)

    def test_value_the_target_lacks_is_cleared_by_rollback(self):
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["banner-text"]["value"] = None
        self.write_state(s)
        before = self.prod()
        _, token = self.plan("banner-text")
        p = self.run_promote("rehearse")
        self.assertIn("rollback PASS", p.stdout)
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.run_promote("rollback", "--approve", token, "--confirm", "Production")
        self.assertEqual(self.prod(), before)

    def test_weights_the_target_never_had_are_rolled_back(self):
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["pricing-layout"]["weights"] = {}
        self.write_state(s)
        _, token = self.plan("pricing-layout")
        p = self.run_promote("rehearse")
        self.assertIn("rollback PASS", p.stdout)
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        self.run_promote("rollback", "--approve", token, "--confirm", "Production")
        self.assertEqual(self.prod()["pricing-layout"]["weights"].get("annual", 0), 0)

    def test_rollback_refuses_to_overwrite_later_changes(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        s = self.read_state()
        s["environments"]["prdkey"]["features"]["max-items"]["value"] = 99
        self.write_state(s)
        p = self.run_promote("rollback", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertIn("max-items", p.stderr)
        self.assertEqual(self.prod()["max-items"]["value"], 99)
        self.run_promote("rollback", "--approve", token, "--confirm", "Production", "--force")
        self.assertEqual(self.prod()["max-items"]["value"], 10)

    def test_rollback_refuses_when_nothing_was_applied(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        p = self.run_promote("rollback", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)

    def test_apply_rechecks_change_requests(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        s = self.read_state()
        s["environments"]["prdkey"]["settings"]["minimum_change_request_approvals"] = 2
        self.write_state(s)
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)
        self.assertEqual(self.prod()["max-items"]["value"], 10)

    def test_apply_runs_once(self):
        _, token = self.plan()
        self.run_promote("rehearse")
        self.run_promote("apply", "--approve", token, "--confirm", "Production")
        p = self.run_promote("apply", "--approve", token, "--confirm", "Production", ok=False)
        self.assertEqual(p.returncode, 3)

    def test_segment_without_a_test_user_is_reported(self):
        s = self.read_state()
        s["segments"]["eu-customers"]["rules"][0]["rules"][0]["conditions"][0]["operator"] = "REGEX"
        self.write_state(s)
        p, _ = self.plan("checkout-v2")
        self.assertIn("no test user for: eu-customers", p.stdout)

    def test_output_reports_its_own_token_cost(self):
        p, _ = self.plan()
        self.assertRegex(p.stdout, r"~\d+ tokens of output")

    def test_writer_refuses_environments_outside_its_step(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("promote", PROMOTE)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with self.assertRaises(mod.Refused):
            mod.Writer("demo", {"clonekey"}).run("prdkey", [{"feature": "x", "cmd": ["flag", "update", "x"]}])

    def test_cleanup_dry_run_and_fresh_clones(self):
        s = self.read_state()
        s["environments"]["fresh"] = {**s["environments"]["prdkey"], "name": f"promote-rehearsal-abc-{int(__import__('time').time())}"}
        s["environments"]["old"] = {**s["environments"]["prdkey"], "name": "promote-rehearsal-abc-1000"}
        self.write_state(s)
        p = self.run_promote("cleanup", "-p", "demo", "--dry-run")
        self.assertIn("would delete 1", p.stdout)
        self.run_promote("cleanup", "-p", "demo")
        names = sorted(e["name"] for e in self.read_state()["environments"].values())
        self.assertEqual(len(names), 3, "the fresh clone may still be in use")

    def test_cleanup_deletes_only_rehearsal_clones(self):
        s = self.read_state()
        s["environments"]["leftover"] = {**s["environments"]["prdkey"], "name": "promote-rehearsal-old"}
        self.write_state(s)
        p = self.run_promote("cleanup", "-p", "demo")
        self.assertIn("deleted 1", p.stdout)
        self.assertEqual(sorted(e["name"] for e in self.read_state()["environments"].values()), ["Production", "Staging"])


if __name__ == "__main__":
    unittest.main()
