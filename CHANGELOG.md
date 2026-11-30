# Changelog

All notable changes to this project are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/); versions follow
[Semantic Versioning](https://semver.org/) and match `version` in
`.claude-plugin/plugin.json`. Each release is tagged `v<version>`.

## [Unreleased]

## [0.2.0] - 2026-11-30

### Added

- `validator`: `scripts/smoke_run.py` smoke-runs the orchestrator in an independent headless
  Claude Code session (`claude -p`) that receives only a natural request, with `git push`, `gh`,
  web tools and MCP disabled. It saves the transcript and fails when the session does not load
  the orchestrator by name, loads a `--delegate` before it, changes nothing in the worktree,
  errors or times out. Without Claude Code the smoke runs in-session and the report says so. (#6)
- `VALIDATION_REPORT` template: `Session`, `Orchestrator loaded by name`, `Request`, `Work done`
  and `Transcript` lines; `harness_lint.py report` rejects a `validated` report whose orchestrator
  was not loaded by name and warns (`W-SMOKE-SESSION`) when the smoke-run was not independent. (#6)
- Trigger evals for `designer`, `implementer`, `validator` and `enhancer`: 24 cases under
  `evals/triggers/` (3 should-trigger, 3 near-miss per skill) graded deterministically with
  `claude plugin eval`; see `evals/README.md`. (#5)
- `prompt-engineering`: guides for Claude Fable 5.1 and GPT-6 Astra (refreshed from upstream
  `6813cbf`, see its `PROVENANCE.md`); `designer` lists them as model guides. (#7)

### Changed

- `validator`: smoke-run requests use the whole-repo trigger phrase, limit the run by count
  ("the first 2 items of the plan") instead of naming items, and carry the operator's
  pre-authorizations for the validation run. Naming files routed the request to the delegate;
  without the pre-authorizations a correct orchestrator stopped at its preflight. Both were found
  by validating the worked example for real. (#6)

## [0.1.0] - 2026-11-30

First versioned release, and the first shipped as a Claude Code plugin. The framework itself
dates from 2026-07-20; earlier changes are in the git history.

### Added

- Claude Code plugin `harness-framework` and marketplace `agent-harness-framework`
  (`.claude-plugin/`); skills load namespaced as `harness-framework:<skill>`. (#4)
- `skills/designer/scripts/harness_lint.py` with `design`, `orchestrator`, `report`, `hash` and
  `skill` subcommands, and CI running it on every catalog design, the example orchestrator and
  every skill.
- `implementer` scripts: `scaffold_orchestrator.py` builds or resyncs an orchestrator from the
  design (§13/§14), `package_skill.py` lints and zips a skill.
- Orchestrator runtime scripts copied into every batch orchestrator: `plan.py` (`PLAN.md` state,
  resume, bounded retries, Stop-hook guard), `revert_item.py`, `scope_lock.py`.
- Design template fields: §2 `Target runtime`, `Batch shape`, `Worktree bootstrap`, and a design
  `Version`; validation reports pin the design by content hash and go `stale` when it changes.
- Worked example: `harness-designs/unittest-alias-harness/`, `examples/skills/` (orchestrator and
  delegate) and `examples/demo-target/`, replayed end to end by `tests/test_example_e2e.py`.
- Single-source contracts in `skills/designer/references/` (`delegate-resolution`, `gate-rules`,
  `runtime-enforcement`), guarded against stale copies by `tests/test_contracts.py`.
- CI: Python 3.8 and 3.12, Windows PowerShell 5.1 and 7, shellcheck, PSScriptAnalyzer, every
  mermaid diagram rendered by `scripts/check_mermaid.py`, and `claude plugin validate`.

### Changed

- Anthropic's `skill-creator` is no longer vendored; the framework owns the three scripts it
  used, and the official `skill-creator` is an optional add-on for trigger and A/B evals. (#3)

### Fixed

- Installers no longer delete a same-named skill they did not install; `--force` moves it to
  `~/.ahf-backups/<timestamp>/` first.
- Validator smoke-run worktrees use `git worktree add --detach`, so they work when the
  operator's checkout is on the base branch; `-f` is forbidden.
- The scope-lock gate fails by exit code and sees commits, renames and untracked files since
  `<base>`.
- `install.ps1` runs on Windows PowerShell 5.1.
- Scripts run on Python 3.8 and write UTF-8 on Windows pipes.
- A per-item commit is skipped when nothing is staged, so resuming after a crash between commit
  and `done` no longer fails.

[Unreleased]: https://github.com/Ticlla/agent-harness-framework/compare/v0.2.0...HEAD
[0.2.0]: https://github.com/Ticlla/agent-harness-framework/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/Ticlla/agent-harness-framework/releases/tag/v0.1.0
