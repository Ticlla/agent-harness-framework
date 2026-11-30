# Orchestrator skill file checklist

After `scaffold_orchestrator.py --design <design> --home <home>` (step 2). The script writes the generated files; `harness_lint.py orchestrator` (designer skill) machine-checks the items marked **(lint)**; the rest need judgment.

## Required

- [ ] `SKILL.md` — frontmatter `name` (= folder) + `description` (from §13 AGENTS line) **(lint)**; `**Spec:** references/HARNESS_DESIGN.md` (the installed skill has no `harness-designs/`)
- [ ] `SKILL.md` sections from `assets/orchestrator-SKILL.template.md`: `## Preflight`, `## State & resume`, `## Per-item loop`, `## Retry policy`, `## Workflow diagrams`, `## Verification gates`, `## Fail-closed rules` **(lint)**
- [ ] §7 gates follow `../../designer/references/gate-rules.md`: copy-paste-ready (no unresolved `<placeholder>` mixed with concrete paths for the same arg); **verified-runnable**, not just a `package.json` script name — state where to run (main checkout vs worktree; runner ignore globs like `**/.worktrees/**`), required env/baseURL, real filter mechanism; scope lock diffs against the recorded `<base>` SHA plus untracked files; every gate exits non-zero on failure (no print-only gate) **(lint: print-only)**
- [ ] `references/harness-spec.md` — operational summary (not full design paste) **(lint: present)**
- [ ] `references/skill-delegation.md` — when to load each delegate; every §6 delegate named **(lint)**; for transform delegates, one line per delegate on the **input contract** (orchestrator passes X unchanged → delegate emits Y)
- [ ] `references/HARNESS_DESIGN.md` — first line `<!-- GENERATED COPY — do not edit. Canonical: harness-designs/<orchestrator>/HARNESS_DESIGN.md -->`, rest identical to the canonical design **(lint)**

## Required (diagrams — §14 contract)

- [ ] `assets/workflow.mermaid.md` — full copy of design §14 (all mermaid blocks) **(lint: ≥2 blocks)**
- [ ] `SKILL.md` section `## Workflow diagrams` — batch `flowchart TD` identical to §14's **(lint)**
- [ ] Source design §14 present (backfilled if the implementer derived it)
- [ ] Skill-bundle diagram lists `designer`, `implementer`, orchestrator, §6 delegates, and `validator` (dashed smoke-run edge)

## Required for batch harnesses (§2 Batch shape = batch)

- [ ] `scripts/plan.py`, `scripts/revert_item.py` copied from the implementer's `assets/scripts/` **(lint: scripts referenced by SKILL.md exist)**; `PLAN.md` is the only progress record; max attempts from §3

## Optional (per §13 / §4)

- [ ] `scripts/scope_lock.py` (copy) or another script per deterministic §7 gate. A deterministic check left as prose ("verify every claim has a citation") is a **build defect** — go back to the design, do not fake a command. Prose gates are legitimate only when the design labels them "§8 judgment gate".
- [ ] `assets/*.template.md` — repo artifacts the orchestrator copies to the worktree
- [ ] Enforcement snippets declared in §4 (`../../designer/references/runtime-enforcement.md`), e.g. a Claude Code Stop hook running `scripts/plan.py stop-guard`

## Must not include

- Copied phases from delegate skills
- Full design rationale / §11 notes (they stay in the design and its generated copy)
- Duplicate `designer` or `implementer` workflows
- Unfilled template placeholders **(lint)**

## Quality bar

- Orchestrator `SKILL.md` under ~150 lines
- Description triggers distinct from delegates (batch/loop/gates vs single conversion)
