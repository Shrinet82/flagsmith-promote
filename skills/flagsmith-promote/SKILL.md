---
name: flagsmith-promote
description: Promotes Flagsmith flag state (on/off, values, variant weights, segment overrides and their priority order) from one environment to another with the Flagsmith CLI, rehearsing every change on a throwaway clone and writing only after a human approves. Use when flags need to move between environments, such as promoting Staging to Production, releasing tested flags, syncing or copying environments, or fixing configuration drift, especially when the target is production.
license: MIT
compatibility: Needs the Flagsmith CLI v2 (`flagsmith` on PATH or FLAGSMITH_BIN) authenticated with an organisation API key or `flagsmith login`, Python 3.10+, and Flagsmith 2.263.0+ for flag writes.
metadata:
  author: Shrinet82
  version: "1.1.0"
---

# Flagsmith promote

Goal: the selected flags in the target resolve exactly as they do in the source; nothing else in the target moves.

`promote` below means `python3 <this skill's folder>/scripts/promote.py` (`python` on Windows), run from the user's working directory; runs are saved under `.flagsmith-promote/` there. Each step prints a few lines; the last says what is next. Don't read the script: `promote <step> --help` lists the options.

## Inputs (ask once for anything missing)

The project, the source and target environment names, and which flags to promote. If the user names no flags, plan with `--features all` and ask which of the listed changes to ship.

## Workflow

1. Plan (read-only): `promote plan -p <project> --from <source> --to <target> --features <a,b|all> [--exclude <x,y>]`. Done when every listed change is one the user wants; re-plan with `--features` or `--exclude` until it is.
2. Rehearse: `promote rehearse`. It writes only to a throwaway clone of the target, checks test users built from the segment rules, undoes the change and deletes the clone. It takes about a minute. Never skip it.
3. Approval gate: show the human the plan lines and the `APPROVAL REQUIRED` block verbatim, then stop and wait. Continue only after they approve that token in their own words.
4. Apply: `promote apply --approve <token>`. It re-checks the target, writes, verifies the config and the test users, and writes `record.md`.
5. Reply in at most 6 lines: what changed, the verification lines, the record path, the rollback command.

To undo: `promote rollback --approve <token>`. If the flags changed after the apply, it refuses; add `--force` only if the human says so.

## Safety rules

- Never write to Flagsmith yourself (`flag update`, `delete`, `reorder`, `--yes`, `flagsmith api` with a method). Every write goes through `promote apply` or `promote rollback` with the token the human approved.
- `REFUSED` (exit 3) means a safety check fired: wrong token, no passing rehearsal, the target changed since the plan, or the target needs change requests. Report the line and stop; never work around it.
- On `FAILED`, show the output. If apply stopped part-way, its output gives the rollback command; run it only after the human approves.
- Leftover clones are named `promote-rehearsal-*`: `promote cleanup -p <project> --dry-run` lists them, and without `--dry-run` it deletes those older than 30 minutes.

## Gotchas

- Self-hosted Flagsmith: the key goes in `FLAGSMITH_API_KEY_<host>` (for `http://localhost:8000`: `FLAGSMITH_API_KEY_localhost_8000`), and `FLAGSMITH_SDK_API_URL` is the host root, since the CLI appends `/api/v1`. A headless shell has no keychain, so `flagsmith login` fails there: use a key.
- Not copied: identity overrides (they belong to users; the plan counts them), segment rules (shared by every environment), environment settings.
- A segment override can't be set to null through the CLI, and a new one takes the flag's default value. The plan warns when that changes the result.
