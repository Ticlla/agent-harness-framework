# Agent Harness Framework — Skills

Meta-skills for designing, building, validating, and improving harness orchestrators. Load this index before any Agent Harness Framework work.

Domain delegate skills (e.g. `code-review`, `generate-req-doc`) live in a sibling repo with a `skills/` directory — clone it next to this repo (for example `../agent-skills/`).

## Skill index

| Skill | Description |
|-------|-------------|
| `designer` | Designs — does not build — repeatable, gate-verified batch workflows (migration, porting, mass refactor, fleet upgrade) over many tests, files, or repos. Produces `harness-designs/<name>/HARNESS_DESIGN.md` (§13+§14) for `implementer`. Not for scaffolding `skills/`, running the orchestrator, or feedback-driven fixes. |
| `implementer` | Builds or resyncs an orchestrator skill from an existing `HARNESS_DESIGN.md` (§13+§14; `HARNESS_DESIGN_PATH`). Builds `<home>/<name>/` with `scaffold_orchestrator.py` (generated design copy, §14 diagrams, runtime scripts), then fills the judgment parts, lints and packages. Also handles rules-only harnesses (`AGENTS.md` / `.cursor/rules`). Not for writing the design (`designer`) or smoke-validation (`validator`). |
| `validator` | Proves a built or resynced harness before production trust. Smoke-runs one real §3 worklist item in a throwaway git worktree (or static review for rules-only), executes §7 gates, records human sign-off in `VALIDATION_REPORT.md`. On failure, emits `enhancer` signal. Not for design, build, or full batch runtime. |
| `enhancer` | Improves meta pipeline skills and/or one harness instance from user feedback or failure signals (`VALIDATION_REPORT` fail, implementer preflight, design↔skill drift, runtime mismatch). Writes `EnhancementBrief`, patches targeted files, delegates `designer` / `implementer` / `validator` re-runs. Not for greenfield design or first-time build. |
| `prompt-engineering` | **Vendored** advisory skill (see `skills/prompt-engineering/PROVENANCE.md`) — universal prompt-engineering techniques, an 8-dimension prompt-audit checklist, model-specific guides (Claude/Fable 5–5.1, GPT-5/5.6/6 Astra, Gemini 3), and a failure taxonomy. Consulted on demand by `designer` (crafting/auditing the orchestrator prompt), `validator` (prompt-audit dimension), and `enhancer` (failure→prompt-fix mapping); not a hard dependency. |

Worked example: `examples/` (orchestrator `unittest-alias-harness` + delegate `unittest-alias-fixer` + demo target repo; design in `harness-designs/unittest-alias-harness/`). Earlier built instances live in standalone sibling repos: `harness-study` → `harness-study-pipeline`; `notebooklm-study-pack` → `notebooklm-harness-framework`.

**Optional, not in this repo:** Anthropic's official `skill-creator` (Claude Code: `/plugin install example-skills@anthropic-agent-skills`) — skill evals used by `validator` (trigger accuracy) and `enhancer` (A/B), and the tool for authoring a missing delegate.

Installed as the Claude Code plugin `harness-framework`, these skills are namespaced: `harness-framework:designer`, `harness-framework:implementer`, and so on. A handoff that says "load implementer" means the namespaced skill there.

## Loading strategy

1. Match the task to a skill in the table above.
2. Load `skills/<skill-name>/SKILL.md`.
3. Load `references/` files only when the skill directs you to.
4. Delegate skills load by name from the runtime's skills dir; the design §6 records the resolved path (`skills/designer/references/delegate-resolution.md`). A sibling repo is only where you find and install them.

## Documentation

| Path | Purpose |
|------|---------|
| [docs/harness-framework/README.md](docs/harness-framework/README.md) | Pipeline stages and diagrams |
| [docs/harness-framework/what-is-a-harness.md](docs/harness-framework/what-is-a-harness.md) | Skill vs harness |
| [docs/harness-framework/should-i-use-this.md](docs/harness-framework/should-i-use-this.md) | Three-question decision rule |
| [harness-designs/README.md](harness-designs/README.md) | Design catalog |
| [examples/README.md](examples/README.md) | Worked example, end to end |

## Pipeline order

```text
designer → implementer → validator → (enhancer on failure)
```
