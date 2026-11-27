---
name: flagsmith-promote
description: Use when feature flag settings need to move between Flagsmith environments, such as promoting Staging to Production, releasing tested flags, syncing or copying environments, or fixing configuration drift, especially when the target is production.
license: MIT
compatibility: Needs the Flagsmith CLI v2 (`flagsmith`) authenticated for the project, Python 3.8+, and Flagsmith 2.263.0+ for flag writes.
metadata:
  author: Shrinet82
  version: "1.0.0"
---

# Flagsmith promote

Moves flag state (on/off, value, variant weights, segment overrides and their priority order) from a source environment to a target. Features and segments belong to the project, so only environment state moves. Every production write is rehearsed on a clone first and needs a human-approved token.

`scripts/promote.py` is in this skill's folder; run it with the user's repo as the working directory (runs are saved under `.flagsmith-promote/`). Run each command as shown and read only its stdout: it is already short.

## Job

1. **Plan** (read-only): `python scripts/promote.py plan -p <project> --from <source> --to <target> --features <a,b,...|all> [--exclude x,y]`
   Use the features the user named. With none named, run `--features all` and ask which of the listed changes to ship. Done when the plan lists only changes the user wants.
2. **Rehearse** (writes to a throwaway clone only): `python scripts/promote.py rehearse`
   Done when it prints `APPROVAL REQUIRED`. Any FAIL or REFUSED: stop and report it; never work around it.
3. **STOP.** Show the user the plan lines, the rehearsal result and the token. Wait for them to approve that token in their own words.
4. **Apply**: `python scripts/promote.py apply --approve <token>`. Done when it prints `production matches plan: PASS` and the probe check passes.
5. **Report**: the changes, the verification lines, the path of `record.md`, and the rollback command.

If apply fails part-way or the user wants to undo: `python scripts/promote.py rollback --approve <token>`, then confirm `restored: PASS`.

## Rules

- The approval token comes from the user, never from the plan output alone.
- Writes go through `promote.py` only. Raw `flagsmith ... --yes` writes skip the drift check and the snapshot.
- REFUSED (exit 3) means a safety check fired: target drift, wrong token, no passing rehearsal, or a target that requires change requests. Report it; re-plan only if the user asks.
- Leftover clones (named `promote-rehearsal-*`): `python scripts/promote.py cleanup -p <project>`.

## Gotchas

- Self-hosted: the key goes in `FLAGSMITH_API_KEY_<host>` (for `http://localhost:8000` it is `FLAGSMITH_API_KEY_localhost_8000`), and `FLAGSMITH_SDK_API_URL` is the host root (`http://localhost:8000`), because the CLI appends `/api/v1`.
- No browser login in a headless shell: the keychain is missing, so use a key in the environment instead.
- Identity overrides are never copied: they belong to users, not releases. The plan reports how many it left alone.
- A segment's rules are shared by every environment, so promotion never edits segments.
- The CLI cannot set a value back to null. The plan warns and leaves the target's value.
- Multivariate buckets hash per environment, so checks on those flags compare on/off only.
- Environments that need change requests are refused: the CLI cannot open one. Point the user to the dashboard.
