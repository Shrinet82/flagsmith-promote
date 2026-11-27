# Feature-flag vendors: agent skills, MCP servers and environment promotion

Researched 2026-11-27 from vendor docs and vendor GitHub repos only. Claims marked **(snippet)** come from a web-search summary of an official page that I did not read in full; treat them as unverified detail.

## Summary table

| Product | Official SKILL.md skills? | MCP server? | Built-in env promotion / copy / compare | Safety mechanisms | Token tactics |
|---|---|---|---|---|---|
| LaunchDarkly | Yes, large (`launchdarkly/ai-tooling`, ~40 skills, Claude/Cursor/Codex plugins) | Hosted + self-managed | Yes: Compare/copy UI, `POST .../copy` API | Approval requests, `confirm:true`, `writes` modes, audit comment | Toolsets, `writes` filter, summary-first tools |
| Unleash | Yes (`unleash-claude-skills`: featureops, migrate-gitlab-flags) | Yes (`unleash-mcp`, local and remote) | Clone environment (Enterprise); import/export | Change requests, read-only pre-approval, write prompts | Few consolidated tools, search/inspect split |
| Statsig | Yes, experimental (`statsig-io/agent-skills`) | Yes, v3 | No promote feature found in docs | Read/write keys, `confirmation`, reviews | 18 default tools, `discover_tools`, signed handles |
| GrowthBook | Yes (`growthbook/skills`, 4 skills, 27 workflows) | Yes, thin (4 tools) | Env inheritance at env creation only (Enterprise) | Draft revisions, approval, 202 confirmations | Router skills, lazy reference loading, skills served via MCP |
| PostHog | Yes (in-monorepo product skills) | Yes, official | Copy flag across projects (UI, API, MCP, skill) | `readonly`, project-scoped OAuth, safe copy defaults | CLI mode (`exec`), `features=`/`tools=` filters |
| ConfigCat | Plugin repo lists "agent skills" but contains none yet | Yes (`configcat/mcp-server`) | Copy values, Compare environments (news page) **(snippet)** | Change-request tools in MCP | None documented |
| Harness FME (Split) | Yes, 16 FME skills (`harness/harness-skills`) | Yes (`harness/mcp-server`) | "Copy from" env UI, overwrite script, promotion pipelines | Plan-then-STOP protocol, prod-last, risk-based elicitation, `HARNESS_READ_ONLY` | Compact schema, toolsets, forced pagination |
| DevCycle | No (prompt files only) | Yes, hosted | Copy targeting rule to another env (UI) **(snippet)** | Warning markers on write tools | None documented |
| Optimizely | One skill generator (agent emits SKILL.md) | Yes, hosted | Copy rule to another env (Draft); compare via MCP | Agent confirms project/env/details; apply-after-confirm | None documented |
| Eppo (now Datadog Experiments) | No flag skills | Datadog MCP `experiments` and `feature-flags` toolsets | Not documented | Update tool cannot touch production | Opt-in toolsets |
| Vercel Flags | Yes (`vercel/flags`: `vercel-flags`, `flags-sdk`) | No (CLI-first) | No copy; promote by per-env `set` | CLI confirmations, `--yes` only after approval | Skill routes to references |
| OpenFeature | No | Yes, 2 tools | n/a (spec) | Read-only evaluation, "review agent output" warning | Tiny surface |
| Flagsmith | No user-facing skills yet | Yes (hosted + generated repo) | Not researched here | Enterprise change requests | None documented |

## State of Agent Skills from flag vendors

- Skills exist at LaunchDarkly, Unleash, Statsig, GrowthBook, Harness, PostHog and Vercel. ConfigCat advertises them but its repo has only a plugin manifest and `.mcp.json`. I found no `SKILL.md` in DevCycle, Flipt, Eppo or Flagsmith user-facing repos.
- Pattern: skills hold the workflow and judgement, the MCP server or CLI holds the capability. Most skills state "requires the vendor MCP server".
- Distribution: Claude Code and Cursor plugin marketplaces (LaunchDarkly, Unleash, Harness), `npx skills add` (Statsig), skills bundled into the MCP server (GrowthBook).
- Skills are mostly lifecycle (create, target, roll out, clean up), not environment sync. The only dedicated copy/promote skills I found are PostHog's and Harness's.

## LaunchDarkly

**Artifacts**
- Skills repo: https://github.com/launchdarkly/ai-tooling (README lists feature-flags, release-autopilot, experiments, metrics, observability, agentcontrol; installs as Claude Code, Cursor and Codex plugin, `/plugin marketplace add launchdarkly/ai-tooling`).
- Hosted MCP: https://mcp.launchdarkly.com/mcp, docs https://launchdarkly.com/docs/home/getting-started/mcp-hosted. Self-managed server (EU/Federal only; hosted is recommended): https://github.com/launchdarkly/mcp-server.
- Relevant skills: `launchdarkly-flag-targeting`, `launchdarkly-flag-discovery`, `launchdarkly-flag-cleanup`, `launchdarkly-approval-requests`, `launchdarkly-guarded-rollout`, `flag-release`, `launchdarkly-experiment-*`, `launchdarkly-flag-drift` (all under `skills/feature-flags/` or `skills/experiments/`).

**Jobs**
- Promotion: the targeting skill lists `copy-flag-config` and a "Copy from staging, promote tested config to production" recipe with `includedActions` (`updateOn`, `updateRules`, `updateFallthrough`, `updateOffVariation`, `updateTargets`). https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/launchdarkly-flag-targeting/references/targeting-patterns.md
- Release: `flag-release` starts a flag release from a project release plan or per-environment plans and honours "hold" intent. https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/flag-release/SKILL.md
- Stale cleanup: `search-stale-flags` (`inactive_30d`, `launched_no_changes`), `get-flag-status-across-envs`, `get-flag-health`. https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/launchdarkly-flag-discovery/SKILL.md
- Experiments: experiment-guide, -setup, -hypothesis-builder skills (README).

**Safety**
- Every write tool and `copy-flag-config` requires `confirm: true`, passed only after the user agrees. A mutation returns `requiresApproval: true` in approval-gated environments; the agent must not bypass it (targeting SKILL.md, safety-checklist.md).
- Approval skill: agent requests and applies, never approves or declines; reviewers only as named by the user; no polling; apply only when `reviewStatus` is `approved`. https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/launchdarkly-approval-requests/SKILL.md
- Audit comment on every change, "especially production".
- Hosted MCP: `writes=none|additive|destructive` URL parameter. LaunchDarkly states this only narrows what the client sees and is not enforcement; real access is the authorising member's role. It also says to review tool calls and use a minimally scoped token per agent. https://launchdarkly.com/docs/home/getting-started/mcp-hosted

**Token tactics**
- `toolsets=flags,observability` URL parameter (toolsets: flags, approvals, agent-control, experiments, account, observability, releases, guides). Same page.
- "Most efficient entry point" tools return prioritised lists (`search-stale-flags`); `get-flag-health` merges status and config in one call. `flag-release` paginates plan lists with `hasMore`/`nextOffset`.

**Built-in env copy** (https://launchdarkly.com/docs/home/flags/compare-copy)
- UI: environment menu, "Compare to another environment", pick source and target, see differing flags, tick settings per flag, "Copy settings".
- Copied: targeting state, prerequisites, individual targets, default rule when on, off-variation, custom rules.
- Not copied: custom rules if any rule references a segment missing in the target (then no rules copy; same-named segments are distinct per environment, flagged with an icon). An active guarded or progressive rollout becomes a plain percentage rollout with its current allocations.
- Approval: if the target requires approval you are prompted to request it. Select plans only.
- API: `POST /api/v2/flags/{projectKey}/{featureFlagKey}/copy`; copies the whole configuration by default, limited with `includedActions`/`excludedActions`; optional `currentVersion` rejects the copy if the target changed (optimistic locking); Enterprise. https://launchdarkly.com/docs/api/feature-flags/copy-feature-flag
- The page does not document roles or general conflict handling beyond the segment rule.

## Unleash

**Artifacts**
- MCP: https://github.com/Unleash/unleash-mcp (also a remote server with browser login and 24h PAT). Tools: `search`, `inspect`, `evaluate`, `release`, `kill_switch`, `experiment`, `manage_flag`, `configure`, `audit`, `docs`, `send_feedback`.
- Skills: https://github.com/Unleash/unleash-claude-skills (`featureops`, `migrate-gitlab-flags`; plugin bundling the MCP config).

**Jobs**
- Rollout: `release` (audiences, split by value, release template; creates the flag if missing). `kill_switch`. `experiment` (A/B split).
- Per-environment order policy: development, staging, production; never production before staging without explicit confirmation. https://github.com/Unleash/unleash-claude-skills/blob/main/skills/featureops/references/rollout-guidance.md
- Cleanup: `references/remove-flag.md`, `audit-cadence.md`; `search` filters by lifecycle stage and staleness; `manage_flag` completes, marks stale, archives; it does not delete.
- Promotion by tool: none; the MCP changes one environment per call.

**Safety**
- `release`, `kill_switch`, `experiment` "open a change request where the environment requires one" (README).
- Plugin pre-approves only read tools (`search`, `inspect`, `evaluate`, `audit`, `docs`); every write tool always prompts. https://github.com/Unleash/unleash-claude-skills#security--permissions
- Skill rule: present the plan and wait for confirmation before any write and before removing a flag from code.
- Policy layering: project override `.unleash/featureops.md` over user over shipped defaults (rollout milestones, holds, halt thresholds).
- `audit` is capped to 31 days.

**Token tactics**: consolidated verbs instead of per-endpoint tools; `search` returns names, `inspect` reads one entity in full; references loaded per workflow step; `allowed-tools` lists only read tools.

**Built-in env features**
- Clone environment (Enterprise, v4.19+): copies flag strategies and their states and default visibility; optionally user permissions; afterwards the environments are independent. https://docs.getunleash.io/concepts/environments
- Import/export: https://docs.getunleash.io/concepts/import-export. Exports per environment to JSON (max 100 flags selected). Includes flags, tags, dependencies, strategies with constraints and segment references, variants, enabled state, context fields. Excludes segments, custom strategies (references only; must pre-exist) and release plans. Import has a Validate stage first (errors block, warnings do not). Conflicts: missing segment stops import; flag in another project rejected; archived flags rejected; context-field legal values must be a subset. If change requests are enabled the import creates a draft change request; pending change requests in the target block the import. File max 500 kB. Needs "Update feature flags" plus others.

## Statsig

- Skills: https://github.com/statsig-io/agent-skills (labelled experimental): `statsig` (MCP), `statsig-dashboard`, `statsig-create-cloud-metric`. Install `npx skills add statsig-io/agent-skills`.
- MCP v3 (`https://api.statsig.com/v3/mcp`): 18 default tools: `get_context`, `search`, `fetch`, `gate_read`, `experiment_read`, `dynamic_config_read`, `metric_read`, `log_read`, `*_create`, `*_update`, `discover_tools` plus `api_read`/`api_write`/`api_destructive`. https://docs.statsig.com/integrations/mcp
- Safety: read-only keys can still use read tools; write tools need write keys; update tools and `api_destructive` need a `confirmation`; project review policies still apply and "approving a review doesn't commit its changes". Skill: honour required reviews, "a created review is a proposed change, not an applied update", read before full replacement. https://github.com/statsig-io/agent-skills/blob/main/skills/statsig/references/statsig-mcp.md
- Tokens: discovery instead of 100s of tools; `discover_tools` returns short-lived, credential-bound signed `operationHandle`s; "paginate or narrow large responses".
- Jobs: gates, experiments, results, audit log, stale gates (example prompt). No promotion tool.
- Env feature: none. Statsig has per-environment SDK keys and rules can be scoped with "Specify Environments"; the environments page describes no promote/copy/compare. https://docs.statsig.com/guides/using-environments

## GrowthBook

- Skills: https://github.com/growthbook/skills. `feature-flags` (17 workflows), `experiments` (brainstorm, design, launch, analyze, stop, learnings), `analytics`, `gb-setup`. Calls the REST API through a bundled `gb-call` helper; "No MCP server required".
- MCP: https://github.com/growthbook/growthbook-mcp, thin: `growthbook_list_skills`, `growthbook_read_skill`, `growthbook_api_read` (GET only, `readOnlyHint`), `growthbook_api_write`. Skills are bundled at build time; `GB_SKILLS_ENABLED=false` removes skill tools; `/mcp/api` path exposes only the API tools.
- Safety: all flag writes go through a draft revision, then review/publish. 400 on publish means approval needed; 403 on side-effect publishes means the same; 409 means stale base, "do not auto-rebase", show the conflict; 422 means a publish gate blocks; 202 means a human must confirm in the UI (poll `confirmations/<id>`). Cleanup is archive, verify, then delete ("don't skip it even when the user sounds certain"). Print deep links, do not open them. https://github.com/growthbook/skills/blob/main/skills/feature-flags/SKILL.md
- Tokens: each skill is a router that reads one workflow file on demand; 60 rpm budget note, "cap loops explicitly".
- Jobs: toggle per environment, rules, schedule, ramp, guardrail-monitored rollout, experiment-ref rules, cleanup.
- Env feature: only environment inheritance at creation (parent env copies all its rules; no later sync; Enterprise; custom parents via API). No copy-between-existing-environments. https://docs.growthbook.io/features/environments

## PostHog

- MCP: https://github.com/PostHog/posthog/tree/master/services/mcp (hosted `https://mcp.posthog.com/mcp`). Flag tools include `feature-flag-get-all`, `feature-flag-get-definition`, `feature-flags-copy-dependencies-check`, `feature-flags-copy-flags-create`.
- Skills in the monorepo: `products/feature_flags/skills/` has `copying-flags-across-projects`, `cleaning-up-stale-feature-flags`, `finding-deleted-feature-flags`.
- **Copy skill** (closest analogue to an environment-promotion skill; projects act as environments): https://github.com/PostHog/posthog/blob/master/products/feature_flags/skills/copying-flags-across-projects/SKILL.md
  - Steps: resolve source (ask, never assume the active project) then targets (max 50 per call) then `copy-dependencies-check` (copies nothing) then summary, one confirmation for three options, execute, per-target success/failure report.
  - Safe defaults: `disable_copied_flag: true`, `copy_schedule: false`, `copy_dependencies: false`.
  - Server remaps cohorts, re-encrypts payloads under the target key; needs explicit `feature_flag:write` scope; same org only; one flag per call.
- Stale cleanup skill: stale = no evaluation 30+ days, or 30+ days old and 100% rolled out; "stale means cleanup candidate, never proof"; order is fixed: clean code, wait for deploy, then change the flag. Disabled flags are not stale.
- Safety: `x-posthog-read-only: true` or `?readonly=true` removes write tools; OAuth limited to chosen projects; the FAQ says no built-in write confirmation, advises reviewing calls. https://posthog.com/docs/model-context-protocol/faq.md
- Tokens: CLI mode exposes one `exec` tool (list/search/inspect/call on demand), default for Claude clients; `?features=flags,...` and `?tools=a,b` filters (union); `resources=none`. Same FAQ.
- UI copy: flag's Projects tab, pick destination, Copy or Update; dynamic cohorts copied if no same-named cohort exists, static cohorts copied empty; "Copy schedules" copies pending schedules only. Docs do not say if the copy is enabled by default or what Update overwrites. https://posthog.com/docs/feature-flags/multi-project-feature-flags

## ConfigCat

- https://github.com/configcat/mcp-server (hosted `https://mcp.configcat.com/mcp`) wraps the Management API: products, configs, environments, segments, SDK keys, audit logs, `list-staleflags`, settings and values (v1/v2, incl. bulk `get-setting-values`/`post-setting-values`), 16 change-request tools including `create-change-request`, `apply-change-request`, `resolve-change-request-setting-conflicts`, `get-sdk-documentation`.
- https://github.com/configcat/agent-plugin: description says "agent skills, agent plugins", but the repo contains only `.claude-plugin/plugin.json` and `.mcp.json` (checked via GitHub API).
- Env feature **(snippet)**: the news page https://configcat.com/docs/news/ announces copying flag values (segment, targeting, percentage rules) between environments for an entire config or selected flags, and a May 2026 "compare between environments" diff. I found no standalone how-to page.

## Harness FME (formerly Split)

- Skills: https://github.com/harness/harness-skills `skills/fme/`: `create-feature-flag`, `update-flag-targeting`, `manage-flag-lifecycle`, `cleanup-feature-flags`, `discover-feature-flags`, `explain-flag`, `fme-pipeline`, `manage-experiments`, `create-experiment`, `review-experiment-results`, metric and segment skills.
- MCP: https://github.com/harness/mcp-server, 11 generic tools (`harness_list/get/create/execute...`) over 276 resource types in 45 toolsets.
- Promotion: `update-flag-targeting` has a "Copy one env's definition to another" operation (check segments and IN_SPLIT parents exist in the target). `fme-pipeline` generates promotion pipelines: one stage per environment (non-prod first via `isProduction`), approval/Wait/Jira/ServiceNow/metric gates, and an "R4 config promotion" scenario. https://github.com/harness/harness-skills/blob/main/skills/fme/fme-pipeline/SKILL.md
- **Write-safety protocol** (best written safety spec found): https://github.com/harness/harness-skills/blob/main/references/fme/write-safety.md
  - Resolve scope, read current state (environments, definitions, dependents), experiment check (ACTIVE gates, PAUSED warns, COMPLETED ignored).
  - Present plan with before/after per environment, then STOP; only an explicit yes to this plan counts; production gets special wording; production environments last and shown separately.
  - Execute one environment at a time, non-production first, stop at first failure; re-read before dependent write; audit comment `"<skill>: <what> - <why>"`.
  - Killed flag: update targeting while killed, read back, restore only on approval.
- MCP safety: `HARNESS_READ_ONLY`; `HARNESS_AUTO_APPROVE_RISK` (`none` to `all`; sessions can only lower it); elicitation prompts for writes; audit events with risk level. Tokens: `HARNESS_SCHEMA_MODE=compact` (about half the tool-list size), `HARNESS_TOOLSETS` with `+name`/`-name`; skills force full pagination (`filters.limit: 100`, advance `offset`). https://github.com/harness/mcp-server
- Product: UI "Copy from" when a flag has no definition in an environment; an Admin API Python example that copies and overwrites a definition between environments; v4 API needs a definition POST per environment. **(snippet)** https://developer.harness.io/feature-management-experimentation/management-and-administration/api-best-practices/examples/copy-flag-definition

## DevCycle

- MCP docs: https://docs.devcycle.com/cli-mcp/mcp-reference/ . Tools in six groups: features (`list_features` with `staleness` filter, `create/update/update_feature_status/delete_feature`, `cleanup_feature`, audit log), variables, SDK install, project, self-targeting overrides, evaluation counts. No environment copy tool; no read-only or toolset filter documented.
- Safety: warning markers on tools that "can affect production"; double marker (extra confirmation) only on deletes.
- Repo `DevCycleHQ/AI-Prompts-And-Rules` holds prompt files (install, insert variable, cleanup), not SKILL.md.
- Env feature **(snippet)**: Targeting Overview has a "Copy Targeting Rule" button with destination environment; copy is identical except "(Copy)" in the name; no whole-feature copy found. https://docs.devcycle.com/platform/feature-flags/targeting/targeting-overview/

## Optimizely

- Hosted Experimentation MCP (released 2026-04-29): query, manage, implement tools; OAuth via Opti ID; same access as the user; "confirms the target project, environment, and details before committing"; no read-only mode; can compare configurations across environments. https://docs.optimizely.com/experimentation-strategy/docs/optimizely-experimentation-mcp-server-overview
- Release notes: "Feature Flag Implementation agent" emits a portable SKILL.md (Sept 3); Governance agent report is read-only, later offers promote rules, conclude, archive "only after you confirm" (Nov 10); copy a rule to another environment within a flag, arriving in Draft (Apr 28). https://docs.optimizely.com/feature-experimentation/release-notes/2026-optimizely-feature-experimentation-release-notes
- No public skills repo found under github.com/optimizely.

## Eppo (Datadog Experiments)

- No Eppo-specific MCP. Datadog MCP has opt-in `experiments` toolset (`get_experiment_diagnostics`, `get_metric_definition`, `explore_experiment_results`) https://docs.datadoghq.com/experiments/mcp_tools/ and a `feature-flags` toolset (`create/list/check_implementation`, `list_..._environments`, `update_datadog_feature_flag_environment`). The update tool **cannot modify flags in production environments**; no confirmation step documented. https://docs.datadoghq.com/feature_flags/feature_flag_mcp_server.md
- https://github.com/datadog-labs/agent-skills has many `dd-*` skills; none for feature flags in the listing.

## Vercel Flags

- Skills: https://github.com/vercel/flags `skills/vercel-flags`, `skills/flags-sdk`. CLI-first (`vercel flags ...`), no MCP.
- Promote = deploy to preview, set flag in preview, verify, deploy, then change production; "each environment keeps its own configuration"; no copy. https://github.com/vercel/flags/blob/main/skills/vercel-flags/references/cli.md
- Safety: `archive`, `unarchive`, `rm`, `update --remove-variant` prompt; agent passes `--yes` only after user approval; `rm` needs an archived flag; verify with `evaluations --since` before archiving; `versions` for history. Skill tells the agent to run CLI steps itself, not leave them as "next steps".

## OpenFeature

- https://github.com/open-feature/mcp: two tools, `install_openfeature_sdk` and `ofrep_flag_eval` (read-only remote evaluation). Labelled active development; warns agents are non-deterministic, review changes. No skills, no management.

## Flagsmith (check requested)

- No user-facing skills. `Flagsmith/AGENTS.md` is an internal agent-rules repo (code, test, PR conventions), not skills. `Flagsmith/flagsmith-mcp/.agents/skills/` has six skills (`speakeasy-context`, `generate-mcp-server`, `improve-sdk-naming`, `configure-sdk-options`, `diagnose-generation-failure`, `generate-terraform-provider`), all Speakeasy generator tooling for maintainers. Org-wide code search for `SKILL.md` finds only those. The repo README still says "not yet ready for production use".
- Docs: hosted MCP `mcp.flagsmith.com` with about 47 core and 7 enterprise tools (release pipelines, change requests, roles); v1 and v2-versioning environment tools including `create_environment_feature_change_request`; OAuth or `Api-Key`; no read-only mode or toolset filter documented. https://docs.flagsmith.com/integrating-with-flagsmith/mcp-server
- Flagsmith blog says experimentation, releaser and RBAC skills are planned, not shipped. https://www.flagsmith.com/blog/ai-cli-feature-flags

## Other

- Flipt: https://github.com/flipt-io/mcp-server-flipt (v1 and v2 packages, Flipt v2 has environments); not studied further.
- Amplitude `builder-skills` has product skills, none for flags/experiments in the search result.

## Ideas worth borrowing for a Flagsmith environment-promotion skill

1. **Safe-by-default copy options, one confirmation.** Default to copying disabled, no schedules, no dependencies; user overrides explicitly. PostHog copy skill (https://github.com/PostHog/posthog/blob/master/products/feature_flags/skills/copying-flags-across-projects/SKILL.md).
2. **Zero-write preflight tool.** A dependency check that copies nothing and returns warnings, run on every copy. PostHog, same file. Unleash import "Validate" stage is the same idea (https://docs.getunleash.io/concepts/import-export).
3. **Select what to copy, like LaunchDarkly `includedActions`.** Let the user pick targeting state, rules, fallthrough, off-variation, individual targets. https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/launchdarkly-flag-targeting/references/targeting-patterns.md
4. **Segment existence precondition.** Segments are environment-scoped; if a rule references a missing segment, LaunchDarkly copies no rules (https://launchdarkly.com/docs/home/flags/compare-copy), Unleash stops the import, Harness checks segments and IN_SPLIT parents first. Flagsmith skill should check segments (and any multivariate/identity references) in the target and report gaps before writing.
5. **Optimistic locking.** Send the target's current version so the copy fails if it changed since the diff (`currentVersion`, https://launchdarkly.com/docs/api/feature-flags/copy-feature-flag). Flagsmith v2 versioning maps naturally; on conflict, stop and show it, never auto-rebase (GrowthBook 409 rule, https://github.com/growthbook/skills/blob/main/skills/feature-flags/SKILL.md).
6. **Draft or change request as the landing zone.** Copied rules arrive as Draft (Optimizely release notes), import becomes a draft change request when CRs are on (Unleash), LaunchDarkly creates an approval request when the target needs one. Use Flagsmith v2 versions or change requests so promotion never publishes directly to production.
7. **Agent never approves.** Create, hand over URL, stop; apply only when approved and the user asks. LaunchDarkly approval skill (https://github.com/launchdarkly/ai-tooling/blob/main/skills/feature-flags/launchdarkly-approval-requests/SKILL.md); Statsig "a created review is a proposed change" (https://github.com/statsig-io/agent-skills/blob/main/skills/statsig/references/statsig-mcp.md).
8. **Plan, then STOP, with before/after per environment.** Exact wording for production ("This changes live production traffic in X"), production last, only an explicit yes to this plan counts. Harness write-safety (https://github.com/harness/harness-skills/blob/main/references/fme/write-safety.md).
9. **Re-read state immediately before the write.** If state changed since approval, re-plan. Harness, same file.
10. **Diff-first.** Read both environments, show only changed fields plain-language (Harness update-flag-targeting; LaunchDarkly Compare UI; Optimizely MCP "compare configurations across environments").
11. **Read tools pre-approved, write tools always prompt.** `allowed-tools` lists only reads (https://github.com/Unleash/unleash-claude-skills#security--permissions).
12. **Read-only and production-exclusion modes.** `readonly=true` (PostHog FAQ), `HARNESS_READ_ONLY`, `writes=none` (LaunchDarkly, which admits it is not enforcement); Datadog's flag tool refuses production writes entirely (https://docs.datadoghq.com/feature_flags/feature_flag_mcp_server.md). A skill can default to "propose only" for the production environment.
13. **Mandatory audit comment** on each write, in a fixed format (Harness `"<skill>: <what> - <why>"`; LaunchDarkly "always add a comment").
14. **Ordered environments with promotion gates.** Dev, staging, production; production only after staging soak; override only on explicit confirmation. Unleash rollout-guidance (https://github.com/Unleash/unleash-claude-skills/blob/main/skills/featureops/references/rollout-guidance.md); Harness one stage per environment.
15. **Per-target partial-failure report.** Process targets independently, report success and failure arrays, ask before retry (PostHog). Harness: one environment at a time, stop at first failure.
16. **Experiment guard.** Check ACTIVE/PAUSED experiments on the flag before changing the target environment (Harness write-safety).
17. **Policy file overrides.** Project-level file for environment order and rules, user file, shipped defaults (Unleash `.unleash/featureops.md`).
18. **Token control.** Router skill reads one workflow reference at a time (GrowthBook, https://github.com/growthbook/skills/blob/main/skills/feature-flags/SKILL.md); fixed pagination recipe (Harness); summary-first tools (LaunchDarkly `get-flag-health`); a few consolidated tools or a single `exec` plus on-demand discovery (PostHog, Statsig); compact schemas (Harness); toolset filters (LaunchDarkly, PostHog, Harness).
19. **Cap loops and state the call budget** for bulk comparisons (GrowthBook 60 rpm note).
20. **Say what was not copied.** Per-environment segments, release plans, schedules and rollout state are commonly excluded; report them (LaunchDarkly rollout becomes percentage; Unleash release plans excluded; PostHog static cohorts empty).
