# Agent Harness Framework

See [README.md](README.md) and [AGENTS.md](AGENTS.md) for orientation.

## Repository role

This repo is the **home for harness framework meta-skills** and the **canonical `harness-designs/` catalog**. Domain delegate skills live in a sibling repo (see README).

## Key paths

| Path | Role |
|------|------|
| `skills/designer/` | Design harnesses → `harness-designs/<orch>/HARNESS_DESIGN.md` |
| `skills/implementer/` | Build orchestrator skills from §13+§14 (`scripts/scaffold_orchestrator.py`, `scripts/package_skill.py`) |
| `skills/validator/` | Smoke validation → `VALIDATION_REPORT.md` |
| `skills/enhancer/` | Repair loop from failure signals |
| `skills/prompt-engineering/` | Vendored advisory skill — prompt techniques, audit checklist, model guides; consulted on demand (see its `PROVENANCE.md`) |
| `harness-designs/` | Canonical designs; generated copies under `<home>/<orch>/references/` are read-only |
| `examples/` | Worked example orchestrator + delegate + demo target repo |
| `tests/` | `harness_lint`, contract-drift, installer and example e2e tests (run by CI) |
| `docs/harness-framework/` | Onboarding and visual guide |
| `.claude-plugin/` | Claude Code plugin `harness-framework` + marketplace manifests (bump `version` on releases) |
| `CHANGELOG.md` | Release notes: add changes under `[Unreleased]`; on a release, move them under the new version (= `plugin.json` `version`) and tag `v<version>` |

## Conventions

- **Canonical design:** edit only `harness-designs/<orchestrator>/HARNESS_DESIGN.md`.
- **Orchestrator home:** §13 may point to this repo's `skills/` or an external repo.
- **Contracts (single source):** delegate resolution, §7 gate rules and runtime enforcement live in `skills/designer/references/{delegate-resolution,gate-rules,runtime-enforcement}.md`; other files point there instead of restating them (`tests/test_contracts.py` fails on known stale phrases).
- **Worked example:** `examples/` + `harness-designs/unittest-alias-harness/`; `tests/test_example_e2e.py` replays it.
- **Validate skills:** `python3 skills/designer/scripts/harness_lint.py skill skills/<name>` (Python 3 required — stdlib only; Windows: use `python` or `py -3`, since `python3` is rarely on PATH)
- **Plugin manifests:** `claude plugin validate .` (no `--strict`: it flags this CLAUDE.md, which is for contributors, not plugin context)
- **Lint designs:** `python3 skills/designer/scripts/harness_lint.py design harness-designs/<orch>/HARNESS_DESIGN.md` (exit 0 required before handoff)
- **Tests:** `python3 -m unittest discover -s tests -v` (lint, contracts, example e2e) and `bash tests/test_install.sh`; CI (`.github/workflows/ci.yml`) also runs shellcheck, `scripts/check_mermaid.py` (renders every mermaid diagram) and `tests/test_install.ps1` on Windows PowerShell 5.1 + 7

## Do not commit unless asked

Wait for explicit user confirmation before `git commit` or `git push`.

## Commit attribution

Do **not** add Claude as an author. No `Co-Authored-By: Claude` trailer, no `Generated with Claude Code` line, no Claude attribution anywhere in commit messages, PR bodies, or changelog entries. Commits are authored by the repo's git user only.
