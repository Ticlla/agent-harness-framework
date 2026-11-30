---
name: implementer
description: Builds or resyncs an orchestrator skill from an existing HARNESS_DESIGN.md (§13+§14; HARNESS_DESIGN_PATH). Scaffolds the target skill directory with scaffold_orchestrator.py (generated design copy, §14 diagrams, runtime scripts), fills the judgment parts, lints, packages. Also handles rules-only harnesses (AGENTS.md / .cursor/rules). Not for writing the design (designer) or smoke-validation (validator).
---

# Harness implementer

Turn **`harness-designs/<orchestrator>/HARNESS_DESIGN.md`** (§13 + §14) into a runnable **orchestrator skill** under `<home>/<orchestrator>/` (§13 home; default `skills/`). Works as the second step after **`designer`**. Layout: `../designer/references/harness-design-layout.md`.

## Input contract (from designer)

| Section | Required | Output in orchestrator |
|---------|----------|-------------------------|
| §13 | Yes | `SKILL.md`, templates, `AGENTS.md` row |
| §14 | Yes (or derive + backfill) | `assets/workflow.mermaid.md`, `## Workflow diagrams` in `SKILL.md` |

See `references/parse-design-input.md` and `../designer/references/design-implementer-handoff.md`.

## When to use

- User finished `designer` and wants the orchestrator built
- Design exists at `HARNESS_DESIGN_PATH` or `harness-designs/<orchestrator>/HARNESS_DESIGN.md` with §13

Do **not** use for: writing `HARNESS_DESIGN.md` (`designer`), feedback-driven pipeline fixes (`enhancer` — except when enhancer delegates sync here), running the orchestrator, or editing delegate skills without explicit request.

## Prerequisites

- **Python 3.8+** on PATH (stdlib only — no `pip` packages). **Detect the interpreter before running any script**: try `python3 --version`, then `python --version`, then `py -3 --version`; use the first that reports `Python 3.`. If none works, **stop and tell the user to install Python 3** — do not scaffold by hand. Windows: `python3` is usually absent — use `python` or `py -3`.
- The `designer` skill installed next to this one: `scripts/scaffold_orchestrator.py` and `scripts/package_skill.py` import its `scripts/harness_lint.py` (siblings in a clone, an install dir and the plugin alike).
- Design file readable at `HARNESS_DESIGN_PATH`. If unset, resolve from §13 orchestrator name: `harness-designs/<name>/HARNESS_DESIGN.md`. Designs live only under `harness-designs/<name>/`.

`<this skill>` below = this skill's directory, written out as a path (e.g. `skills/implementer` in a clone, `~/.claude/skills/implementer` when installed).

## Workflow

### 1. Load and validate design (§13 + §14)

1. Read `HARNESS_DESIGN.md`.
2. Parse §13 — `references/parse-section-13.md`.
3. Parse §14 — `references/parse-design-input.md`.
4. If §13 missing → stop; run `designer`.
5. If §13 `rules-only` → follow `references/rules-only.md` to completion (artifacts in the target repo, update `harness-designs/README.md` Status per step 5's catalog rule, report the handoff), then **STOP — do not run steps 2–6**. No scaffold script, no `assets/workflow.mermaid.md`, no packaging. The rest of this workflow is orchestrator-skill mode only.
6. If §14 missing → derive Mermaid per `../designer/references/mermaid-diagrams.md`, then **append §14 to `HARNESS_DESIGN.md`** (the scaffold script refuses a design without it).
7. If orchestrator exists → **update in place** without asking when invoked with `UPDATE_IN_PLACE=true` (the enhancer/validator repair loop sets this so it does not stall). Otherwise ask: update in place or abort.
8. Run consistency checks in `parse-design-input.md` (§3 ↔ §14 batch flow, §6 ↔ bundle diagram).

### 2. Scaffold or resync (mechanical — one command)

**Steps 2–6 are orchestrator-skill mode only.** Resolve the **orchestrator home** from §13 (`Orchestrator home`; default `skills/` in this repo, may be another skills repo), then:

```bash
python3 <this skill>/scripts/scaffold_orchestrator.py --design harness-designs/<orchestrator>/HARNESS_DESIGN.md --home <home>
```

It refuses a design that fails `harness_lint.py design` (fix it first — `designer` or `enhancer`) and does every mechanical step, so none of them depends on the model's care:

| File | What the script does |
|------|----------------------|
| `references/HARNESS_DESIGN.md` | Always regenerated: banner + exact copy of the canonical design |
| `assets/workflow.mermaid.md` | Always regenerated from §14 (every subsection with a mermaid block) |
| `scripts/plan.py`, `revert_item.py`, `scope_lock.py` | Copied from `assets/scripts/` (batch harnesses; `scope_lock.py` also when §7 uses it) |
| `SKILL.md` | **New:** from `assets/orchestrator-SKILL.template.md` with name, description (§13 AGENTS line), batch flow (§14), gates (§7) and bootstrap (§2) filled in. **Existing:** kept; only its embedded batch flow is resynced to §14 |
| `references/skill-delegation.md` | **New:** §6 delegate table. Existing: kept |
| `references/harness-spec.md` | **New:** stub with a placeholder. Existing: kept |

It ends by listing what `harness_lint.py orchestrator` still reports — that list is the input for step 3.

### 3. Fill the judgment parts (§3, §6, §7, §8, §13)

Work through the remaining `{PLACEHOLDERS}` and errors the scaffold listed:

| Where | Write |
|-------|-------|
| `SKILL.md` | Triggers / anti-triggers (§13), delegate call and input contract (§3 + §6), max attempts (§3), workflow steps (§13 graph), human checkpoints (§8), fail-closed rules (§3 + §9) — keep the template's Preflight, State & resume, Per-item loop and Retry policy sections |
| `references/harness-spec.md` | Condensed §3–§9 |
| `references/skill-delegation.md` | When to load each delegate; for transform delegates, one line on the input contract |
| Other `scripts/*` | One script per deterministic §7 gate that is not a one-line command (`../designer/references/gate-rules.md`) — the lint names every `scripts/<file>` the gates reference but that does not exist yet |
| Other `assets/*` | §12/§13 templates; enforcement snippets declared in §4 (`../designer/references/runtime-enforcement.md`) |

Do **not** copy delegate skill bodies; confirm each §6 delegate resolves at the path §6 records (`../designer/references/delegate-resolution.md`) and flag gaps in the handoff. Never hand-edit the generated files — fix the design and re-run step 2. Use `references/orchestrator-file-checklist.md` for the judgment items.

### 4. Lint until clean

```bash
python3 <designer skill>/scripts/harness_lint.py orchestrator <home>/<orchestrator-name> --design harness-designs/<orchestrator>/HARNESS_DESIGN.md
python3 <designer skill>/scripts/harness_lint.py skill <home>/<orchestrator-name>
```

Both **must exit 0**. The orchestrator lint checks required files and sections, name = folder, that `references/HARNESS_DESIGN.md` is the canonical design plus the generated banner, that the embedded batch flow matches §14, that every §6 delegate is in `skill-delegation.md`, that referenced `scripts/` exist, and that no placeholder or print-only gate is left; the skill lint checks the frontmatter.

### 5. Register and package

```bash
python3 <this skill>/scripts/package_skill.py <home>/<orchestrator-name> --out dist
```

It lints the skill again and writes `dist/<orchestrator-name>.zip` (`dist/` is gitignored). Always update `harness-designs/README.md` (the design lives in this repo regardless of home) — **create it from the Catalog template in `../designer/references/harness-design-layout.md` if missing**, and set this orchestrator's row Status to `built`. Update **this repo's** `AGENTS.md` skill index (§13 line) only when the orchestrator home **is** this repo; if home is an external repo, add the index line to **that repo's** `AGENTS.md` instead and note it in the handoff.

### 6. Install and hand off

Make the orchestrator loadable by name before validation (`../designer/references/delegate-resolution.md` rule 4), e.g. `ln -s "$PWD/<home>/<orchestrator-name>" ~/.claude/skills/<orchestrator-name>`.

Report:

- `<home>/<orchestrator-name>/` and the scaffold's created/updated/kept list
- `assets/workflow.mermaid.md` created/updated
- `HARNESS_DESIGN.md` §14 backfilled (yes/no)
- Zip path under `dist/`
- Runtime trigger phrase from §13
- Delegate gaps (e.g. external skills)

**Next:** hand off to `validator` to smoke-run the orchestrator on one §3 item (worktree + §7 gates + human sign-off) before it is trusted in production:

```text
Load validator with:
  HARNESS_DESIGN_PATH=harness-designs/<orchestrator>/HARNESS_DESIGN.md
```

## Fail-closed rules

- Never ship an orchestrator unless `harness_lint.py orchestrator` and `skill` exit 0.
- Never create or edit the generated files (`references/HARNESS_DESIGN.md`, `assets/workflow.mermaid.md`, copied `scripts/`) by hand — fix the design, re-run `scaffold_orchestrator.py`.
- Never skip backfilling §14 on the design file when it was derived.
- Never modify delegate skills unless user explicitly requests.
- The bundled `<home>/<orchestrator>/references/HARNESS_DESIGN.md` is a **generated, read-only copy** (banner `<!-- GENERATED COPY — do not edit. Canonical: harness-designs/<orchestrator>/HARNESS_DESIGN.md -->`) — the canonical source is `harness-designs/<orchestrator>/HARNESS_DESIGN.md`.

## Relationship to other skills

| Skill | Role |
|-------|------|
| `designer` | Produces §13 + §14 |
| `implementer` | This skill |
| `validator` | Smoke-runs the built orchestrator before runtime; routes failures back via `enhancer` |
| `enhancer` | Patches design/meta; delegates sync re-run to this skill |
| `skill-creator` (official, optional) | Not used to build. For authoring a missing delegate (a §13 gap) with evals — `/plugin install example-skills@anthropic-agent-skills` |
| Orchestrator | Runtime (step 3 of pipeline) |

## Resources

| Path | Purpose |
|------|---------|
| `references/parse-design-input.md` | §13 + §14 extraction |
| `references/parse-section-13.md` | §13 table fields |
| `references/orchestrator-file-checklist.md` | Includes Mermaid files |
| `references/rules-only.md` | No orchestrator path |
| `scripts/scaffold_orchestrator.py` | Step 2: build/resync the orchestrator's mechanical parts |
| `scripts/package_skill.py` | Step 5: lint + zip a skill into `dist/` |
| `assets/orchestrator-SKILL.template.md` | SKILL skeleton (filled by the scaffold script) |
| `assets/scripts/plan.py` | Copied into batch orchestrators: PLAN.md state + bounded attempts + stop-guard |
| `assets/scripts/revert_item.py` | Copied into batch orchestrators: revert one item to `<base>`, keeping PLAN.md |
| `assets/scripts/scope_lock.py` | Copied into orchestrators with a §7 scope lock: portable NUL-safe scope gate |
| `../designer/references/mermaid-diagrams.md` | Diagram rules |
| `../designer/references/design-implementer-handoff.md` | Shared checklist |
