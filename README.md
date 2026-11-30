# Agent Harness Framework

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> Design, build, and run **gate-verified agent graphs** — harness orchestrators whose runtime is a directed graph of verified delegate steps.

Meta-skills and design catalog for building **gate-verified orchestrator workflows** in Claude Code, Cursor, Gemini CLI, and other agent CLIs that follow the open Agent Skills standard (`SKILL.md`). The harness is the mechanism (gates, primitives, verification wrapping the model); the **instance** it produces is a graph of delegate sub-workflows.

Domain skills (code review, req-doc generation, Playwright migration, etc.) live in a **sibling repository** with a `skills/` tree (for example `../agent-skills/`). This repo owns the **pipeline** that designs, builds, validates, and improves harness orchestrators.

> **Hosting:** clone or fork to your own remote; paths below assume a local sibling layout.

## Prerequisites

| Need | Why | Notes |
|------|-----|-------|
| **Python 3.8+** | The skills' scripts (`harness_lint.py`, `scaffold_orchestrator.py`, `package_skill.py`, `plan.py`, …) — stdlib only, no `pip` | Windows: `python3` is usually **not** on PATH. Use `python` or `py -3` (e.g. `py -3 skills/designer/scripts/harness_lint.py skill skills/<name>`). |
| **POSIX shell** | `scripts/install.sh` | Windows: run under **Git Bash** or **WSL**. |

## Install

**Claude Code (recommended) — as a plugin.** One step on Claude Code 2.1.275+:

```text
/plugin install harness-framework --marketplace Ticlla/agent-harness-framework
```

Or in two steps: `/plugin marketplace add Ticlla/agent-harness-framework`, then `/plugin install harness-framework@agent-harness-framework`. The skills load namespaced — `harness-framework:designer`, `:implementer`, `:validator`, `:enhancer`, `:prompt-engineering` — so they never collide with same-named skills you already have. Update with `/plugin update harness-framework`, remove with `/plugin uninstall harness-framework`.

**Cursor, Gemini CLI, or Claude Code without plugins:** use the installer — see [Installing skills locally](#installing-skills-locally).

**Pick one per runtime.** Installing the plugin *and* running `install.sh --target claude` loads every skill twice (`harness-framework:designer` and `designer`); `install.sh` warns when it sees the plugin.

## Quick start

To *develop* the framework or run the worked example, clone this repo. Clone domain-skill repos next to it as **siblings** so delegate discovery works:

```text
your-workspace/
├── agent-harness-framework/   ← this repo (meta-skills + harness-designs/)
└── <domain-skills-repo>/     ← delegate skills (e.g. agent-skills)
```

**Visual guide:** open [docs/harness-framework/visual/harness-framework-overview.html](docs/harness-framework/visual/harness-framework-overview.html) in a browser.

**Presentation slides:** [docs/harness-framework/visual/harness-framework-slides.html](docs/harness-framework/visual/harness-framework-slides.html) — full-screen deck (arrow keys / Space).

**New here?** [What is a harness?](docs/harness-framework/what-is-a-harness.md) · [Should I use this?](docs/harness-framework/should-i-use-this.md) · [Pipeline stages](docs/harness-framework/README.md)

## Pipeline

```text
designer → implementer → validator → run → (enhancer on failure)
```

![Meta-pipeline — animated](docs/harness-framework/pipeline.gif)

| Skill | Role |
|-------|------|
| `designer` | Writes `harness-designs/<orchestrator>/HARNESS_DESIGN.md` (§13+§14) |
| `implementer` | Builds `<home>/<orchestrator>/`: `scaffold_orchestrator.py` for the mechanical parts, then the judgment parts, lint, package |
| `validator` | Smoke-runs one worklist item; writes `VALIDATION_REPORT.md` |
| `enhancer` | Repairs design/build from failure signals |

**Optional — Anthropic's official `skill-creator`.** Not needed to build harnesses. Installed, it adds skill evals that `validator` (does the orchestrator's description trigger on the right requests?) and `enhancer` (A/B before vs after a patch) use, and it is the tool for authoring a missing delegate. Claude Code: `/plugin marketplace add anthropics/skills`, then `/plugin install example-skills@anthropic-agent-skills`.

Load the skill index from [AGENTS.md](AGENTS.md) before running any meta-skill.

### Two layers, two shapes

This framework has two distinct layers — don't confuse them:

| Layer | Shape | What it is |
|-------|-------|------------|
| **Meta-pipeline** (`designer → implementer → validator → enhancer`) | Linear | How you *build* a harness |
| **Instance** (the built orchestrator that actually runs) | **Graph** | What the end user loads and executes |

The product you ship is the **instance**, and an instance is a **directed graph**: nodes are delegate sub-workflows, edges are control flow, with branches (gates, human-in-the-loop) and back-edges (retry on failure). "Harness" names the mechanism — the gates, primitives, and verification that wrap the model. "Graph" names the runtime topology of what gets built.

```text
runtime.mmd (an instance):
Start → Intake → Setup → {More work?}
                             │ yes
                             ▼
                       Delegate sub-workflow → §7 gate → Pass?
                              ▲                                │ no
                              │────────  record failure  ──────┘
                              │ yes → Human review → PR/merge
```

See [docs/harness-framework/runtime.mmd](docs/harness-framework/runtime.mmd) and the [primitives reference](skills/designer/references/primitives.md).

![Orchestrator runtime — animated](docs/harness-framework/runtime.gif)

## Repository layout

```text
skills/                  Meta-skills + vendored prompt-engineering
harness-designs/         Canonical designs + validation reports (catalog in README.md)
.claude-plugin/          Claude Code plugin + marketplace manifests (plugin `harness-framework`)
examples/                Worked example: orchestrator + delegate skills + demo target repo
tests/                   harness_lint, contract-drift, installer and example end-to-end tests
docs/harness-framework/  Onboarding docs, diagrams, visual HTML guide
```

Orchestrator **runtime skills** may be authored here or in another repo — §13 **Orchestrator home** in each `HARNESS_DESIGN.md` records where the implementer scaffolds. **Delegate skills** resolve **by name from the target runtime's skills roots** (e.g. `~/.claude/skills`) — sibling `../*/skills/` repos are for **discovery only**: install or symlink a delegate into a root and record that resolved path in the design §6. Single source: [`skills/designer/references/delegate-resolution.md`](skills/designer/references/delegate-resolution.md).

## Invocation parameters

Meta-skills are prompts, so these are values you state when loading a skill (e.g. "Load implementer with `HARNESS_DESIGN_PATH=…`"), not shell environment variables.

| Parameter | Purpose |
|-----------|---------|
| `HARNESS_DESIGN_PATH` | Which design implementer/validator/enhancer work on — always `harness-designs/<orchestrator>/HARNESS_DESIGN.md` |
| `UPDATE_IN_PLACE=true` | Implementer updates an existing orchestrator without asking (set by the enhancer repair loop) |

## Worked example

[`examples/`](examples/README.md) holds a complete, CI-tested harness: the design [`harness-designs/unittest-alias-harness/`](harness-designs/unittest-alias-harness/HARNESS_DESIGN.md), its orchestrator and delegate skills, and a small target repo. `tests/test_example_e2e.py` replays the orchestrator's documented commands end to end — worklist, `PLAN.md` state, bounded retries, `blocked` on an item that has no safe conversion, resume, every gate (including proof that each can fail) and worktree teardown.

## Validate & test

```bash
python3 skills/designer/scripts/harness_lint.py skill skills/designer   # each skill you touched (frontmatter)
python3 skills/designer/scripts/harness_lint.py design harness-designs/<orch>/HARNESS_DESIGN.md
python3 skills/designer/scripts/harness_lint.py orchestrator <home>/<orch> --design harness-designs/<orch>/HARNESS_DESIGN.md
python3 skills/designer/scripts/harness_lint.py report harness-designs/<orch>/VALIDATION_REPORT.md --design harness-designs/<orch>/HARNESS_DESIGN.md
python3 -m unittest discover -s tests -v   # lint, contract drift, worked-example end to end
bash tests/test_install.sh                 # install.sh scenarios (temp dirs only)
python3 scripts/check_mermaid.py           # every mermaid diagram renders (needs Node.js)
```

`harness_lint.py` machine-checks the deterministic parts of a design (sections, §13 fields, name = folder, §14 diagrams vs §6 delegates, resolved delegate paths, placeholders, print-only gates); `designer` runs it before handoff, `implementer` on the built orchestrator, `validator` in preflight and on its report (a `validated` report goes stale automatically when the design's content hash changes). [CI](.github/workflows/ci.yml) runs all of the above on Python 3.8 and 3.12, plus shellcheck, a render of every mermaid diagram, and the `install.ps1` scenarios (`tests/test_install.ps1`) under Windows PowerShell 5.1 and PowerShell 7.

## Installing skills locally

For runtimes without plugins (Cursor, Gemini CLI) — or Claude Code without them — the bundled installer copies the framework skills (the four meta-skills plus the vendored `prompt-engineering` advisory skill) into your agent runtime. On Claude Code, prefer the [plugin](#install).

```bash
./scripts/install.sh                          # copy into ~/.claude/skills (default)
./scripts/install.sh install --target cursor  # copy into ~/.cursor/skills
./scripts/install.sh install --target gemini  # copy into ~/.gemini/skills
./scripts/install.sh status                   # show what is installed where
./scripts/install.sh uninstall -y             # remove them (leaves other skills alone)
```

Copies are self-contained — you can move or delete this repo afterwards and the
skills keep working. Update later with `git pull && ./scripts/install.sh`.

Options: `--link` (symlink to this repo instead of copying, tracks `git pull` live),
`--target <path>` (any directory), `--skills a,b,c` (subset), `--force` (see below), `--help`.

**Existing skills are never deleted.** Re-running the installer replaces only the copies/links
it created itself — that is the update path. If the target already holds a same-named skill from
anywhere else (e.g. your own `validator`), that skill is **skipped**, and the run ends with a
summary and exit code `1`: your agent keeps loading the existing skill under that name. Pass
`--force` to replace it anyway — the existing one is first moved to `~/.ahf-backups/<timestamp>/`,
outside the skills dir so it is not loaded as a duplicate. `-y` never implies `--force`.

**Windows (PowerShell):** use the bundled [`scripts/install.ps1`](scripts/install.ps1) mirror — same actions and flags, dash-style (`-Target`, `-Link`, `-Skills`, `-Force`, `-Yes`).

```powershell
./scripts/install.ps1 install                  # copy into %USERPROFILE%\.claude\skills (default)
./scripts/install.ps1 install -Target cursor   # copy into %USERPROFILE%\.cursor\skills
./scripts/install.ps1 install -Target gemini   # copy into %USERPROFILE%\.gemini\skills
./scripts/install.ps1 status
./scripts/install.ps1 uninstall -Yes
```

`-Link` creates symlinks; on Windows that may require **Administrator** rights or **Developer Mode** enabled. The script falls back to a copy if it cannot create the symlink.

Works in Windows PowerShell 5.1 (built into Windows 10/11) and PowerShell 7+. If Windows says *running scripts is disabled on this system* (the default ExecutionPolicy), run it without changing any policy:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 install
```

<details><summary>Manual install (no script)</summary>

```bash
# Cursor example — symlink each meta-skill into your skills dir
for s in designer implementer validator enhancer prompt-engineering; do
  ln -sfn "$(pwd)/skills/$s" ~/.cursor/skills/$s
done
```

</details>

`prompt-engineering` is **vendored** (not authored here) so a fresh clone is
self-contained — meta-skills consult its references on demand (model-specific
guides, the 8-dimension prompt audit, the failure taxonomy) and designed
harnesses may delegate to it at runtime. Source and sync steps:
[`skills/prompt-engineering/PROVENANCE.md`](skills/prompt-engineering/PROVENANCE.md).

Also install domain skills from your sibling delegate repo when a harness references them.

## Related repos

| Repo | Contents |
|------|----------|
| Sibling `*/skills/` repo | Domain skills used as harness delegates — install them into your runtime's skills dir; §6 records the resolved path |
| Target app repos | Optional home for built orchestrator skills (§13) |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow. In short:

1. Design changes → `harness-designs/<orchestrator>/HARNESS_DESIGN.md` (canonical; never edit generated copies under `<home>/<orchestrator>/references/` by hand).
2. Meta-skill changes → `skills/{designer,implementer,validator,enhancer}/`.
3. Run `harness_lint.py skill` on touched skills and the tests before opening a PR.

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md) code of conduct.

## License

[MIT](LICENSE) — © 2026 Alcides Ticlla.
