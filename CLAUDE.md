# Agent Harness Framework

See [README.md](README.md) and [AGENTS.md](AGENTS.md) for orientation.

## Repository role

This repo is the **home for harness framework meta-skills** and the **canonical `harness-designs/` catalog**. Domain delegate skills live in a sibling repo (see README).

## Key paths

| Path | Role |
|------|------|
| `skills/designer/` | Design harnesses → `harness-designs/<orch>/HARNESS_DESIGN.md` |
| `skills/implementer/` | Build orchestrator skills from §13+§14 |
| `skills/validator/` | Smoke validation → `VALIDATION_REPORT.md` |
| `skills/enhancer/` | Repair loop from failure signals |
| `skills/skill-creator/` | Init/package orchestrators (implementer dependency) |
| `skills/prompt-engineering/` | Vendored advisory skill — prompt techniques, audit checklist, model guides; consulted on demand (see its `PROVENANCE.md`) |
| `harness-designs/` | Canonical designs; generated copies under `skills/<orch>/references/` are read-only |
| `docs/harness-framework/` | Onboarding and visual guide |

## Conventions

- **Canonical design:** edit only `harness-designs/<orchestrator>/HARNESS_DESIGN.md`.
- **Orchestrator home:** §13 may point to this repo's `skills/` or an external repo.
- **Delegates:** discovery scans sibling `../*/skills/` + install dirs; **resolution is install-dir-authoritative** (`~/.claude/skills`, `~/.cursor/skills`) — §6 records the resolved install path, validated exactly.
- **Validate skills:** `python3 skills/skill-creator/scripts/quick_validate.py skills/<name>` (Python 3 required — stdlib only; Windows: use `python` or `py -3`, since `python3` is rarely on PATH)
- **Lint designs:** `python3 skills/designer/scripts/harness_lint.py design harness-designs/<orch>/HARNESS_DESIGN.md` (exit 0 required before handoff)
- **Tests:** `python3 -m unittest discover -s tests -v` and `bash tests/test_install.sh`; CI (`.github/workflows/ci.yml`) also runs shellcheck and `tests/test_install.ps1` on Windows PowerShell 5.1 + 7

## Do not commit unless asked

Wait for explicit user confirmation before `git commit` or `git push`.

## Commit attribution

Do **not** add Claude as an author. No `Co-Authored-By: Claude` trailer, no `Generated with Claude Code` line, no Claude attribution anywhere in commit messages, PR bodies, or changelog entries. Commits are authored by the repo's git user only.
