<!-- GENERATED COPY — do not edit. Canonical: harness-designs/unittest-alias-harness/HARNESS_DESIGN.md -->
# HARNESS_DESIGN.md

> **Output path:** `harness-designs/unittest-alias-harness/HARNESS_DESIGN.md`
> Harness architecture for: **Replace the unittest aliases Python 3.12 removed, in every test file of a repo**
> Domain profile: **migration**
> Version: 1 | Designed: 2026-11-30

Worked example of the framework (see `examples/README.md`). The target is `examples/demo-target/`; `tests/test_example_e2e.py` replays this design's commands on a copy of it.

## 1. Objective

Every test file of the target repo that calls a `unittest` alias removed in Python 3.12 (`assertEquals`, `failUnless`, `assert_`, …) is converted to the modern name and passes with deprecation warnings as errors — or is `blocked` with a reason a human can act on. No test loses an assertion, nothing outside `tests/` changes.

## 2. Constraints

| Dimension | Choice |
|-----------|--------|
| Primary domain | migration |
| Target runtime | Claude Code |
| Batch shape | batch |
| Source repo(s) (read) | same as target (in-place migration) |
| Target repo(s) (write) | `examples/demo-target` (copied into a git repo by the e2e test); real use: any Python repo, on a work branch |
| Worktree bootstrap | none (stdlib only) |
| Risk tolerance | low |
| Autonomy level | execute-with-gates |
| Session length | multi-session (state in `PLAN.md`) |

## 3. Agent behaviors (target)

- Worklist: `python3 <skill>/scripts/aliases.py list` — every git-tracked `tests/**/*.py` that calls a removed alias (deterministic; 4 files in the demo target, `tests/test_clean.py` excluded because it is already modern).
- State: `PLAN.md` via `scripts/plan.py`; resume at the first `in-progress`, else `todo`; items already `done`/`blocked` are never redone.
- Per item: clean any dirty state from an interrupted attempt (`revert_item.py HEAD`, keeping `PLAN.md`), record `<base>` (`git rev-parse HEAD`), run the delegate on the item, run the §7 gates.
- Gates pass → commit the item without `PLAN.md` (`git add -A -- . ':!PLAN.md'`), skipping the commit when nothing is staged (the item was committed before an interrupted session could mark it), mark `done`. Gates fail → `revert_item.py <base>`, note the failing gate, retry. **Max 2 attempts**, then `blocked` (attempts exhausted).
- Delegate exits 3 (an alias with no safe replacement, e.g. `assertDictContainsSubset`) → revert, mark `blocked` with the delegate's reason immediately. Never hand-write a replacement.
- The orchestrator passes the item path to the delegate unchanged and never edits application code: a test that fails for an app bug (e.g. `tests/test_legacy.py`) ends `blocked`, not "fixed".

## 4. Primitive stack

| Primitive | Role in this harness | Runtime lever |
|-----------|----------------------|---------------|
| Agent loop | One item per iteration, bounded retries | Orchestrator skill + `plan.py start --max-attempts 2` |
| Planning | Deterministic worklist, resumable state | `aliases.py list`, `PLAN.md` via `plan.py` |
| Context delivery | Only the current test file in context | One subagent per item (Claude Code Agent tool) |
| Verification | Run, flake, no-alias, assertion parity, scope lock | Gate scripts in `scripts/` |
| Permissions | No pushes during a run | `.claude/settings.json` deny `Bash(git push:*)` |
| Human-in-the-loop | Blocked items + final diff review | §8 |
| Memory | Progress survives sessions | `PLAN.md` + Stop hook `plan.py stop-guard` |

## 5. Context strategy

The orchestrator keeps only `PLAN.md` and gate results. Each item runs in a fresh subagent that sees one test file and the delegate's instructions, and returns a one-line result.

## 6. Tool & skill surface

### Delegate skills (existing — load on demand)

| Skill | Role in this harness | Location | When to load | Input contract |
|-------|----------------------|----------|--------------|----------------|
| `unittest-alias-fixer` | Rewrites one test file | `~/.claude/skills/unittest-alias-fixer` | Per item | Receives the repo-relative test path unchanged; rewrites only that file; exit 3 = refuses (no safe replacement), file untouched |

Environment gap: the delegate ships in this repo at `examples/skills/unittest-alias-fixer`; install it with `ln -s "$PWD/examples/skills/unittest-alias-fixer" ~/.claude/skills/unittest-alias-fixer` (§8 setup checkpoint).

### Avoid

- Editing anything outside `tests/` and `PLAN.md`; "fixing" application code to make a test pass.
- `sed`-style bulk rewrites across the repo — one item at a time, gated.

## 7. Verification & completion gates

```bash
# Placeholders (define once):
#   <skill>  = absolute path of the unittest-alias-harness skill directory
#   <item>   = the test file being migrated, e.g. tests/test_calc.py
#   <module> = <item> as a dotted module, e.g. tests.test_calc
#   <base>   = SHA recorded with `git rev-parse HEAD` before the item's work started
# Run every gate from the target repo root; each exits non-zero on failure.
python3 -W error::DeprecationWarning -m unittest <module>
python3 -c "import subprocess, sys; [subprocess.run([sys.executable, '-W', 'error::DeprecationWarning', '-m', 'unittest', '<module>'], check=True) for _ in range(3)]"
python3 <skill>/scripts/aliases.py check <item>
python3 <skill>/scripts/assert_parity.py <base> <item>
python3 <skill>/scripts/scope_lock.py <base> --allow '^tests/' --allow '^PLAN\.md$'
```

The run gate fails on any leftover alias on every Python version (removed in 3.12; a `DeprecationWarning` turned error before that). `assert_parity.py` is the deterministic fidelity proxy (same number of `self.assert*`/`self.fail*` calls as at `<base>`); reading the converted file is the **§8 judgment gate**.

## 8. Human checkpoints

- Setup: install the delegate (§6 environment gap) and make the orchestrator loadable by name.
- Every `blocked` item: decide the replacement (e.g. `assertDictContainsSubset` → an explicit `assertEqual` on the subset) or fix the app bug, then `plan.py set <item> todo` to retry it.
- Fidelity review of the full diff before merge (§8 judgment gate).

## 9. Risks & anti-patterns

- A converted call that is still wrong (e.g. `assert_(x, msg)` → `assertTrue(x, msg)` is correct, but an alias with different argument order would not be) — that is why aliases without a drop-in replacement are refused, not mapped.
- "Fixing" a failing test by editing app code — prevented by the scope lock.
- Infinite retry on a test that fails for unrelated reasons — prevented by the attempt bound.

## 10. Expiry table

| Component | Exists because | Remove when |
|-----------|----------------|-------------|
| Flake gate | Repeated runs catch order-dependent tests | Target suite proven deterministic |
| Assertion-parity script | Models occasionally drop or merge assertions while rewriting | The delegate is a pure codemod with its own tests |
| Whole harness | Python 3.12 removed the aliases | The target repo no longer has any |

## 11. Design notes / prior art (optional)

- Worked example for the framework: chosen because it runs with the Python standard library only, so CI replays it end to end.

## 12. Repo artifacts (optional)

| Artifact | Purpose |
|----------|---------|
| `PLAN.md` | Per-item status table managed by `scripts/plan.py`: item, status (todo/in-progress/done/skipped/blocked), attempts, note, progress count |

**Existing conventions / prior art (target, from recon):** `unittest` tests under `tests/`, app code under `demo/`; `tests/test_clean.py` already uses modern names.

## 13. Skill implementation plan (required)

| Item | Value |
|------|--------|
| Implementation mode | orchestrator skill |
| New orchestrator skill name | `unittest-alias-harness` |
| Orchestrator home (repo/path) | `examples/skills/` in this repo |
| Orchestrator owns | worklist, PLAN.md state, per-item loop with bounded retries, gates, blocked handoff |
| Delegate skills (reference only) | `unittest-alias-fixer` |
| New skills needed (gaps) | none |
| assets/ templates | `scripts/plan.py`, `scripts/revert_item.py`, `scripts/scope_lock.py` (implementer assets); `scripts/aliases.py`, `scripts/assert_parity.py` (gates for this harness) |
| AGENTS.md index line | Migrates every test file still using unittest aliases removed in Python 3.12, one gated item at a time, blocking what has no safe replacement |

```text
Prompt engineering: guide consulted = none — model not pinned; audit = not run (worked example)
```

### Orchestrator workflow graph (summary)

```
worklist -> PLAN.md -> loop(next -> start -> base -> fixer -> gates -> done | revert+retry | blocked) -> human review
```

## 14. Workflow diagrams (Mermaid)

### Skill bundle

```mermaid
flowchart LR
  HD[designer] --> HI[implementer]
  HI --> OR[unittest-alias-harness]
  HV[validator] -.->|smoke-runs| OR
  OR --> D1[unittest-alias-fixer]
```

### Orchestrator batch flow

```mermaid
flowchart TD
  Start([Start]) --> Resume[plan.py init + next: resume at first in-progress or todo]
  Resume --> Loop{More work?}
  Loop -->|yes| Attempt{Attempts left?}
  Attempt -->|no| Blocked[Mark blocked + reason]
  Attempt -->|yes| Base[Record base SHA]
  Base --> Work[unittest-alias-fixer on one test file]
  Work --> Safe{Safe replacement?}
  Safe -->|no| Blocked
  Safe -->|yes| Gates[§7 gates]
  Gates --> Pass{Pass?}
  Pass -->|no| Revert[revert_item.py to base] --> Loop
  Pass -->|yes| Done[Commit + mark done]
  Blocked --> Loop
  Done --> Loop
  Loop -->|no| HITL[Human review of blocked items + diff]
  HITL --> End([End])
```

### Delegation graph

```mermaid
flowchart TD
  ORCH[unittest-alias-harness]
  ORCH --> D1[unittest-alias-fixer]
```
