# HARNESS_DESIGN.md

> **Output path:** `harness-designs/{ORCHESTRATOR_NAME}/HARNESS_DESIGN.md`
> Harness architecture for: **{TASK_SUMMARY}**
> Domain profile: **{DOMAIN}**
> Version: 1 | Designed: {DATE}

<!-- Bump "Version" on every behavioral change (enhancer does this); the validator
     report pins the design by content hash, so an edited design makes it stale. -->

## 1. Objective

<!-- What "done" means for this agent/workflow. One short paragraph. -->

## 2. Constraints

| Dimension | Choice |
|-----------|--------|
| Primary domain | {DOMAIN} |
| Target runtime | <!-- Claude Code / Cursor / Gemini CLI / other: decides resolution roots (references/delegate-resolution.md) and enforcement levers (references/runtime-enforcement.md) --> |
| Batch shape | batch / single <!-- pick one: "batch" = a worklist of many items (the validator then smoke-runs TWO items); "single" = one unit of work --> |
| Source repo(s) (read) | <!-- real path(s) + branch, from recon; or N/A --> |
| Target repo(s) (write) | <!-- real path(s) + branch, from recon; or N/A --> |
| Worktree bootstrap | <!-- commands that make a FRESH worktree runnable (untracked deps/env are absent): e.g. `npm ci`, `cp ../main/.env .env`, `uv sync`; or `none` --> |
| Risk tolerance | low / medium / high |
| Autonomy level | suggest-only / execute-with-gates / autonomous |
| Session length | single-turn / multi-session |

## 3. Agent behaviors (target)

<!--
Observable behaviors the harness must produce. For batch harnesses state:
- the DETERMINISTIC worklist/selection source found in recon (tag, header, directory
  convention, manifest, suite file, grep) — never "ask the user"; verify it across the
  FULL tree and record the count; flag any inferred mapping for human confirmation;
- skip-already-done (prior art in the target, and items already `done` in PLAN.md);
- resume: progress lives in PLAN.md (implementer's scripts/plan.py), never only in context;
- per item: record `<base>` (git rev-parse HEAD) before the work, then gates;
- bounded retries: max attempts per item (default 2), then `blocked` with the reason;
- what the orchestrator passes to each delegate unchanged (see §6 input contract).
-->

-

## 4. Primitive stack

<!-- For each primitive you enable, explain WHY for this domain. "Runtime lever" = how the
     §2 target runtime implements it: rules, skills, subagents, hooks, files, permissions.
     Enforcement (hooks that block "done" until gates pass): references/runtime-enforcement.md -->

| Primitive | Role in this harness | Runtime lever |
|-----------|----------------------|---------------|
| Agent loop | | |
| Context delivery | | |
| Tool design | | |
| Permissions | | |
| Planning | | |
| Verification | | |
| Human-in-the-loop | | |
| Memory | | |
| Other | | |

## 5. Context strategy

<!-- What enters context, what stays in files, compaction approach. Batch harnesses:
     one subagent per item with a fresh context when the runtime supports it; the
     orchestrator keeps only PLAN.md state and gate results. -->

## 6. Tool & skill surface

<!-- Split delegate vs orchestrator. Do not duplicate delegate skill procedures here. -->

### Delegate skills (existing — load on demand)

<!-- Location = the RESOLVED path in a resolution root of the §2 target runtime (e.g.
     `~/.claude/skills/<name>`), per references/delegate-resolution.md. A delegate found
     only in a sibling repo is an environment gap: record its install fix and flag it in §8. -->

| Skill | Role in this harness | Location | When to load | Input contract |
|-------|----------------------|----------|--------------|----------------|
| | | | | <!-- If the delegate transforms its input: what the orchestrator passes vs what the delegate emits (e.g. a notify skill that prepends its own @mention — the orchestrator must not add one too). Blank only when pass-through. --> |

### Avoid

<!-- Tools/skills/commands out of scope for this harness. -->

## 7. Verification & completion gates

<!--
Every rule for gates lives in references/gate-rules.md. In short:
- deterministic checks = commands/scripts that EXIT NON-ZERO on failure — never prose,
  never print-only (`... && echo BLOCK || echo OK` exits 0); harness_lint rejects both;
- human-judgment checks are labeled "§8 judgment gate";
- one placeholder convention, each defined once; record where to run, env, filter syntax,
  all derived from the real target repo (recon), not guessed;
- scope lock = every change since `<base>` (committed, untracked, both sides of renames);
- migration/porting: fidelity parity + data mapping that escalates, never fabricates;
- executable artifacts: execution gate + dependency-reality check;
- bounded retries; prove each gate can fail (gate sensitivity).
If a gate needs a script, list it in §13's assets/ row so the implementer ships it.
-->

```bash
# Example: run + flake gate + scope lock. Placeholders (define once):
#   <spec-path> = spec under test
#   <base>      = SHA recorded with `git rev-parse HEAD` before the item's work started
# Every gate exits non-zero on failure; printing BLOCK/FAIL alone is not a gate.
npx playwright test <spec-path>
npx playwright test <spec-path> --repeat-each=5
# Scope lock: exit 1 if anything changed since <base> outside the allowed paths —
# committed, staged, unstaged or untracked; a rename counts on both sides.
# A git error (e.g. bad <base>) also fails; safe under `set -euo pipefail`.
changed="$(git -c core.quotePath=false diff --name-only --no-renames <base>)" || exit 1
untracked="$(git -c core.quotePath=false ls-files --others --exclude-standard)" || exit 1
oos="$(printf '%s\n%s\n' "$changed" "$untracked" | grep -vE '^$|^(tests/|fixtures/)' || true)"
if [ -n "$oos" ]; then printf 'BLOCK: out-of-scope changes:\n%s\n' "$oos"; exit 1; fi
echo "OK: scope lock"
```

## 8. Human checkpoints

<!--
Where the human must approve, review, or override.
MIGRATION/PORTING harnesses: include (a) a data/dependency-strategy approval
(source fixture/data → target equivalent, or escalate when none exists — never
fabricate) and (b) a fidelity-parity review (source check → target assertion map;
not "done" until each is represented or waived with reason).
Environment gaps from §6 (delegates to install) are setup checkpoints here.
-->

## 9. Risks & anti-patterns

<!-- What will fail if misconfigured; known failure modes from similar harnesses. -->

## 10. Expiry table

<!-- For each component: what model or tooling improvement would make it removable. -->

| Component | Exists because | Remove when |
|-----------|----------------|-------------|
| | | |

## 11. Design notes / prior art (optional)

<!-- Optional. Rationale, prior harnesses in this repo, or internal references that informed this design. No external documentation dependency required. -->

-

## 12. Repo artifacts (optional)

<!-- Durable files in the target repo/worktree (not skills). -->

| Artifact | Purpose |
|----------|---------|
| `PLAN.md` | <!-- batch: per-item status table managed by the orchestrator's scripts/plan.py — item, status (todo/in-progress/done/skipped/blocked), attempts, note + progress count --> |
| `AGENTS.md` | |
| Other | |

**Existing conventions / prior art (target, from recon):** <!-- test layout, page-object/fixture pattern, annotation conventions, work already done to reuse/skip -->.

## 13. Skill implementation plan (required)

<!-- How to implement this harness via implementer + skill-creator. See references/implementation-via-skills.md -->

| Item | Value |
|------|--------|
| Implementation mode | orchestrator skill / rules-only |
| New orchestrator skill name | `{proposed-skill-name}` |
| Orchestrator home (repo/path) | <!-- where the implementer scaffolds: default this repo `skills/`, or another skills repo. Delegates still resolve from the runtime's roots (references/delegate-resolution.md), not from this home. --> |
| Orchestrator owns | <!-- loop, gates, HITL, worklist, delegation order --> |
| Delegate skills (reference only) | <!-- names from §6 — do not copy their workflows --> |
| New skills needed (gaps) | <!-- none, or list --> |
| assets/ templates | <!-- e.g. PLAN.template.md, gate scripts --> |
| AGENTS.md index line | <!-- one-line description for skill table --> |

<!-- Designer step 6a self-report, one line:
Prompt engineering: guide consulted = <which | none — model not pinned>; audit = <clean | N Critical / M Warning fixed> -->

### Orchestrator workflow graph (summary)

```
<!-- Short ASCII summary optional; full diagram required in §14 -->
```

## 14. Workflow diagrams (Mermaid)

<!-- Required for orchestrator-skill mode. See references/mermaid-diagrams.md -->

### Skill bundle

```mermaid
flowchart LR
  HD[designer] --> HI[implementer]
  HI --> OR[{proposed-skill-name}]
  HV[validator] -.->|smoke-runs| OR
  OR --> D1[{DELEGATE_1}]
```

### Orchestrator batch flow

```mermaid
flowchart TD
  Start([Start]) --> Resume[Read PLAN.md: resume at first in-progress or todo]
  Resume --> Loop{More work?}
  Loop -->|yes| Base[Record base SHA]
  Base --> Work[Delegate: {DELEGATE_1} on one item]
  Work --> Gates[§7 gates]
  Gates --> Pass{Pass?}
  Pass -->|no, attempts left| Revert[Revert item to base] --> Work
  Pass -->|no, attempts spent| Blocked[Mark blocked + reason]
  Pass -->|yes| Done[Mark done]
  Blocked --> Loop
  Done --> Loop
  Loop -->|no| HITL[Human review]
  HITL --> End([End])
```

### Verification gates (optional)

```mermaid
flowchart LR
  G1[gate 1] --> G2[gate 2] --> OK([done])
```

### Delegation graph

```mermaid
flowchart TD
  ORCH[{proposed-skill-name}]
  ORCH --> D1[{DELEGATE_1}]
```

### implementer next steps

1. Run `scripts/harness_lint.py design` on this file (exit 0), then the `references/design-implementer-handoff.md` checklist.
2. Load **`implementer`** with `HARNESS_DESIGN_PATH=harness-designs/{orchestrator}/HARNESS_DESIGN.md`.
3. Implementer scaffolds `<home>/{orchestrator}/` (§13 home): §14 → `assets/workflow.mermaid.md`, this file → `references/HARNESS_DESIGN.md` (generated copy), batch flow embedded in `SKILL.md`, state/gate scripts in `scripts/`.
4. Do **not** implement from `designer` — use `implementer` only.

---

*Generated with designer skill.*
