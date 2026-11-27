---
name: flagsmith-promote
description: Promotes Flagsmith flag state (on/off, values, variant weights, segment overrides and their priority order) from one environment to another with the Flagsmith CLI, rehearsing every change on a throwaway clone and writing only after a human approves. Use when flags need to move between environments, such as promoting Staging to Production, releasing tested flags, syncing or copying environments, or fixing configuration drift, especially when the target is production.
license: MIT
compatibility: Needs the Flagsmith CLI v2 (`flagsmith` on PATH or FLAGSMITH_BIN) authenticated with an organisation API key or `flagsmith login`, Python 3.10+, and Flagsmith 2.263.0+ for flag writes.
metadata:
  author: Shrinet82
  version: "1.3.1"
---

# Flagsmith promote

Goal: the selected flags (or their chosen aspects) in the target match the source; nothing else in the target moves.

`promote` means `python3 <this skill's folder>/scripts/promote.py` (`python` on Windows), run from the user's working directory. Runs are saved under `.flagsmith-promote/` there. `promote <step> --help` lists the options; the script itself never needs reading.

## Inputs (ask once for anything missing)

The project, the source and target environment names, and which flags to promote: names, or `tag:<label>` for every flag with that Flagsmith tag. To copy only some aspects of each flag, add `--only` with any of `enabled,value,weights,overrides`.

## Workflow

1. **Plan and rehearse, one command:** `promote plan -p <project> --from <source> --to <target> --features <a,b> [--exclude <x,y>]`. It lists the changes, rehearses them on a throwaway clone of the target with test users, deletes the clone, and ends with an `APPROVAL REQUIRED` line. It takes up to 2 minutes, so give the shell a 5-minute timeout. If the user named no flags, run it with `--features all --no-rehearse` first, ask which changes to ship, then plan those.
2. **Approval gate:** reply with the plan lines and the `APPROVAL REQUIRED` line verbatim, ask for approval of that token, and end your turn. That reply is the whole message.
3. **Apply,** once the human approves the token in their own words: `promote apply --approve <token>`. It re-checks the target, writes, verifies the config and the test users, and writes `record.md`.
4. **Reply in at most 4 lines:** what changed, the two verification results, the record path, and the `undo:` command.

To undo: `promote rollback --approve <token>`. If the flags changed after the apply, it refuses; add `--force` only if the human says so.

## Safety rules

- Every write goes through `promote apply` or `promote rollback` with the token the human approved. Commands that write to Flagsmith directly (`flag update`, `delete`, `reorder`, `--yes`, `flagsmith api` with a method) stay unused.
- `REFUSED` (exit 3) means a safety check fired: wrong token, no passing rehearsal, the target changed since the plan, or the target needs change requests. Report the line and stop.
- On `FAILED`, show the output. If apply stopped part-way, its output gives the rollback command; run it only after the human approves.
- Leftover clones are named `promote-rehearsal-*`: `promote cleanup -p <project> --dry-run` lists them, and without `--dry-run` it deletes those older than 30 minutes.

## Gotchas

- Self-hosted Flagsmith: the key goes in `FLAGSMITH_API_KEY_<host>` (for `http://localhost:8000`: `FLAGSMITH_API_KEY_localhost_8000`), and `FLAGSMITH_SDK_API_URL` is the host root, since the CLI appends `/api/v1`. A headless shell has no keychain, so `flagsmith login` fails there: use a key.
- Not copied: identity overrides (they belong to users; the plan counts them), segment rules (shared by every environment), environment settings.
- A segment override can't be set to null through the CLI, and a new one takes the flag's default value. The plan warns when that changes the result.
