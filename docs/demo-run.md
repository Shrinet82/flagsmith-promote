# Real run: self-hosted Flagsmith, CLI v2.0.0

Verbatim output from `demo/seed.py` followed by a full promotion, run on an AWS t4g.large (Ubuntu 24.04, ARM) with Flagsmith's official `docker-compose.yml` and the official Flagsmith CLI v2.0.0 release binary (checksum verified).

The first plan uses `--features all` and shows that `debug-panel` would be promoted too; the second excludes it, which is the one that gets rehearsed and applied.

```
$ promote.py plan -p promote-demo --from Staging --to Production --features all
plan f4164d36  Staging -> Production  5 features, 8 changes  run 20261127T063341Z-f4164d36
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
  debug-panel        default off -> on
next: rehearse  [5 CLI calls, 4s]

$ promote.py plan -p promote-demo --from Staging --to Production --features all --exclude debug-panel
plan cd25a59e  Staging -> Production  4 features, 7 changes  run 20261127T063344Z-cd25a59e
  checkout-v2        default off -> on
  checkout-v2        + override beta-testers on
  checkout-v2        reorder beta-testers > enterprise
  banner-text        default value "Welcome" -> "Welcome to the new checkout"
  banner-text        + override eu-customers on, value "Willkommen"
  max-items          default value 10 -> 25
  pricing-layout     default weights annual 0 -> 50
not selected: debug-panel (also differ, left alone)
next: rehearse  [5 CLI calls, 4s]

$ promote.py rehearse
rehearse cd25a59e on clone promote-rehearsal-cd25a59e-1795761225 of Production
  apply 7/7 ok | config matches plan: PASS
  probes 5 users x 5 flags: 0 unexpected
  rollback 6/6 ok | clone back to snapshot: PASS
  clone deleted
APPROVAL REQUIRED: write 7 changes (banner-text, checkout-v2, max-items, pricing-layout) to Production
  apply:    python skills/flagsmith-promote/scripts/promote.py apply --run 20261127T063344Z-cd25a59e --approve cd25a59e
  rollback: python skills/flagsmith-promote/scripts/promote.py rollback --run 20261127T063344Z-cd25a59e --approve cd25a59e
STOP: show the plan and this block to the human. Run apply only after they approve this token.
[33 CLI calls, 61s]

$ promote.py apply --approve cd25a59e
applied 7/7 changes to Production
  production matches plan: PASS
  probes 5 users resolve like Staging: PASS
  record: .flagsmith-promote/20261127T063344Z-cd25a59e/record.md
[19 CLI calls, 39s]

```

## The record `apply` wrote

## Promotion cd25a59e: Staging -> Production

- When: 2026-11-27 06:35Z
- Project: promote-demo
- Features: banner-text, checkout-v2, max-items, pricing-layout
- Rehearsal: clone `promote-rehearsal-cd25a59e-1795761225`, config PASS, 0 unexpected probe results, rollback PASS
- Applied: 7/7 changes; verification PASS

### Changes

| Feature | Change | CLI |
|---|---|---|
| checkout-v2 | default off -> on | `flagsmith flag update checkout-v2 --enable` |
| checkout-v2 | + override beta-testers on | `flagsmith flag update checkout-v2 --segment beta-testers --enable` |
| checkout-v2 | reorder beta-testers > enterprise | `flagsmith flag reorder checkout-v2 beta-testers enterprise` |
| banner-text | default value "Welcome" -> "Welcome to the new checkout" | `flagsmith flag update banner-text --enable --value Welcome to the new checkout --type string` |
| banner-text | + override eu-customers on, value "Willkommen" | `flagsmith flag update banner-text --segment eu-customers --enable --value Willkommen --type string` |
| max-items | default value 10 -> 25 | `flagsmith flag update max-items --enable --value 25 --type integer` |
| pricing-layout | default weights annual 0 -> 50 | `flagsmith flag update pricing-layout --weight annual=50` |

### Rollback

`python promote.py rollback --run 20261127T063344Z-cd25a59e --approve cd25a59e` restores the target to
`target-snapshot.json` (raw document: `target-snapshot-document.json`).
