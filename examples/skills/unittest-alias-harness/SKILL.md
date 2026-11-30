---
name: unittest-alias-harness
description: Migrates every test file still using unittest aliases removed in Python 3.12 (assertEquals, failUnless, assert_, ...), one gated item at a time, blocking what has no safe replacement. Use for a whole repo or test suite; for a single file use unittest-alias-fixer directly.
---

# unittest alias harness

Orchestrate **the migration of every test file that calls a `unittest` alias removed in Python 3.12**. Owns worklist, state, loop, gates and handoff — the file rewrite belongs to the `unittest-alias-fixer` delegate. Worked example of the harness framework.

**Spec:** `references/HARNESS_DESIGN.md` (generated copy of the canonical design; read-only).

`<skill>` below = this skill's directory, written out as an absolute path in every command (shell variables do not survive between tool calls). Run scripts with the detected Python 3 interpreter (`python3` | `python` | `py -3`). Run everything from the target repo root.

## When to use

- "Migrate the deprecated unittest aliases in this repo", "make these tests run on Python 3.12", "remove assertEquals everywhere".

Do **not** use for: one file (`unittest-alias-fixer`), fixing failing application code, designing or building harnesses (`designer`, `implementer`).

## Prerequisites

- Delegate `unittest-alias-fixer` at `~/.claude/skills/unittest-alias-fixer` (in this repo: `examples/skills/unittest-alias-fixer`; symlink it there).
- A git work branch of the target repo — never the shared base branch.

## Preflight

1. **Validated?** If `harness-designs/unittest-alias-harness/VALIDATION_REPORT.md` is reachable, run `python3 <designer skill>/scripts/harness_lint.py report <that report> --design <skill>/references/HARNESS_DESIGN.md`. Exit ≠ 0 or no report → tell the operator this harness is **not validated for this design** and continue only on an explicit go.
2. **Target ready.** On a work branch; worktree bootstrap: none (stdlib only).

## State & resume

`PLAN.md` in the target repo is the **only** progress record, managed by `scripts/plan.py`:

```bash
python3 <skill>/scripts/aliases.py list | python3 <skill>/scripts/plan.py init -   # idempotent
python3 <skill>/scripts/plan.py next      # first in-progress, else first todo; exit 1 = nothing left
python3 <skill>/scripts/plan.py summary
```

## Per-item loop

Repeat until `plan.py next` exits 1:

1. `plan.py start <item> --max-attempts 2` — exit 2 means attempts are spent: it is now `blocked`; go to the next item.
2. Clean any leftover edits from an interrupted attempt (`python3 <skill>/scripts/revert_item.py HEAD`, keeping `PLAN.md`), then record `<base>`: `git rev-parse HEAD`.
3. In a **fresh subagent**, load `unittest-alias-fixer` and run `python3 ~/.claude/skills/unittest-alias-fixer/scripts/fix_aliases.py <item>`, passing `<item>` unchanged. The subagent returns its exit code and one line.
4. Delegate exit **3** (no safe replacement) → `python3 <skill>/scripts/revert_item.py <base>`, then `plan.py set <item> blocked --reason "<delegate's stderr line>"`. Never write a replacement yourself.
5. Run every gate in **Verification gates** with `<item>`, `<module>` and `<base>` filled.
6. All pass → `git add -A -- . ':!PLAN.md' && { git diff --cached --quiet || git commit -m "Migrate unittest aliases in <item>"; }`, then `plan.py set <item> done`. Nothing staged means a previous attempt already committed this item before the session died — that is not a failure.
7. A gate fails → `python3 <skill>/scripts/revert_item.py <base>`, `plan.py note <item> "<gate>: <why>"`, back to step 1 for the same item.

## Retry policy

At most **2** attempts per item; `plan.py start` enforces it. A crashed or interrupted attempt counts. Blocked items stay blocked across runs — unblocking is the operator's call (`plan.py set <item> todo`).

## Workflow

1. Preflight (above).
2. Build or resume the plan (State & resume).
3. Per-item loop until `next` exits 1.
4. `plan.py summary`; final scope lock against the run's first `<base>`.
5. Human review: blocked items with reasons, and the full diff (§8). Do not push.

## Workflow diagrams

See `assets/workflow.mermaid.md` for all §14 diagrams. Canonical batch flow:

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

## Verification gates

Every gate exits non-zero on failure; a failure is never overruled by reading its output as "close enough".

```bash
# <item> e.g. tests/test_calc.py · <module> e.g. tests.test_calc · <base> = SHA from step 2
python3 -W error::DeprecationWarning -m unittest <module>
python3 -c "import subprocess, sys; [subprocess.run([sys.executable, '-W', 'error::DeprecationWarning', '-m', 'unittest', '<module>'], check=True) for _ in range(3)]"
python3 <skill>/scripts/aliases.py check <item>
python3 <skill>/scripts/assert_parity.py <base> <item>
python3 <skill>/scripts/scope_lock.py <base> --allow '^tests/' --allow '^PLAN\.md$'
```

## Human checkpoints

- Each `blocked` item: choose the replacement or fix the app bug, then `plan.py set <item> todo`.
- Review the full diff before merge (fidelity: §8 judgment gate).

## Fail-closed rules

- Never mark an item `done` unless every gate exited 0 in this attempt.
- Never push, merge or open a PR before the human review.
- Never edit outside `tests/` and `PLAN.md`; never "fix" application code to make a test pass.
- Never hand-write a replacement for an alias the delegate refused.

## Resources

| Path | Purpose |
|------|---------|
| `references/harness-spec.md` | Condensed spec |
| `references/skill-delegation.md` | Delegate loading rules + input contract |
| `references/HARNESS_DESIGN.md` | Full design (generated copy) |
| `assets/workflow.mermaid.md` | All §14 diagrams |
| `scripts/plan.py` | PLAN.md state: init / next / start / set / note / summary / stop-guard |
| `scripts/revert_item.py` | Undo one item's changes back to `<base>`, keeping PLAN.md |
| `scripts/scope_lock.py` | Scope-lock gate |
| `scripts/aliases.py` | Worklist (`list`) and no-alias gate (`check`) |
| `scripts/assert_parity.py` | Fidelity proxy: same assertion count as at `<base>` |
