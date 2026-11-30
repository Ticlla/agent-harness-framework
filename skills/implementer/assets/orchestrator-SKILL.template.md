---
name: {ORCHESTRATOR_NAME}
description: {FROM_SECTION_13_AGENTS_INDEX_LINE}
---

# {ORCHESTRATOR_TITLE}

Orchestrate **{TASK_SUMMARY}**. Owns worklist, state, loop, gates and handoff — not the delegate sub-workflows.

**Spec:** `references/HARNESS_DESIGN.md` (generated copy of the canonical design; read-only).

`<skill>` below = this skill's directory, written out as an absolute path in every command (shell variables do not survive between tool calls). Run scripts with the detected Python 3 interpreter (`python3` | `python` | `py -3`).

## When to use

{TRIGGERS_FROM_SECTION_13}

Do **not** use for: {ANTI_TRIGGERS — delegate skills, designer, implementer, skill-creator}

## Prerequisites

{DELEGATES_WITH_RESOLVED_PATHS_FROM_SECTION_6 — plus environment gaps and how to fix them}

## Preflight

1. **Validated?** If `harness-designs/{ORCHESTRATOR_NAME}/VALIDATION_REPORT.md` is reachable, run `python3 <designer skill>/scripts/harness_lint.py report <that report> --design <skill>/references/HARNESS_DESIGN.md`. Exit ≠ 0 (failed, stale, or missing sign-off) or no report → tell the operator this harness is **not validated for this design** and continue only on an explicit go.
2. **Target ready.** On a work branch of the §2 target repo, never the shared base branch. Run the §2 worktree bootstrap: {WORKTREE_BOOTSTRAP_FROM_SECTION_2}.

## State & resume

`PLAN.md` in the target repo is the **only** progress record — never keep progress only in context. It is managed by `scripts/plan.py`, so a new session (or one after compaction) resumes exactly where the last stopped:

```bash
python3 <skill>/scripts/plan.py init {WORKLIST_COMMAND_OUTPUT}   # idempotent: adds new items as todo, keeps existing statuses
python3 <skill>/scripts/plan.py next                            # first in-progress, else first todo; exit 1 = nothing left
python3 <skill>/scripts/plan.py summary
```

## Per-item loop

Repeat until `plan.py next` exits 1:

1. `item=$(plan.py next)`; `plan.py start <item> --max-attempts {MAX_ATTEMPTS}` — exit 2 means attempts are spent: the script already marked it `blocked`; go to the next item.
2. Clean any leftover dirty edits from an interrupted attempt (`python3 <skill>/scripts/revert_item.py HEAD`, keeping `PLAN.md`), then record `<base>`: `git rev-parse HEAD` (a SHA, kept for this item's gates and revert).
3. Delegate the item — {DELEGATE_CALL_FROM_SECTION_3_AND_6}. Pass the item exactly as §6's input contract says. Prefer a **subagent with a fresh context per item** when the runtime has one; it returns a short result, not its transcript.
4. Run every gate in **Verification gates** with this item's placeholders filled.
5. All gates pass → commit the item without `PLAN.md` (`git add -A -- . ':!PLAN.md' && { git diff --cached --quiet || git commit -m "{COMMIT_MESSAGE_PATTERN}"; }`, POSIX / Git Bash), then `plan.py set <item> done`. Nothing staged means an earlier attempt already committed the item before the session died — not a failure (assumes the delegate is idempotent on an already-converted item).
6. A gate fails → `python3 <skill>/scripts/revert_item.py <base>` (resets the item's changes, keeps `PLAN.md`), `plan.py note <item> "<gate>: <why>"`, and go back to step 1 for the same item.
7. A delegate reports that the item cannot be converted without inventing something (no equivalent, missing data) → `revert_item.py <base>` (drop any partial edit), then `plan.py set <item> blocked --reason "<why>"` immediately. Never fabricate.

## Retry policy

At most **{MAX_ATTEMPTS}** attempts per item (§3); `plan.py start` enforces it. A blocked item is reported in the handoff with its reason, never retried silently in a later run — unblocking is the operator's call (`plan.py set <item> todo`).

## Workflow

{WORKFLOW_GRAPH_AS_NUMBERED_STEPS — intake, setup, loop above, human review, handoff}

## Workflow diagrams

See `assets/workflow.mermaid.md` for all §14 diagrams. Canonical batch flow:

```mermaid
{EMBED_BATCH_FLOWCHART_FROM_SECTION_14}
```

## Verification gates

Every gate exits non-zero on failure (`gate-rules.md`); a failure is never overruled by reading its output as "close enough".

```bash
{COPY_FROM_HARNESS_DESIGN_SECTION_7}
```

## Human checkpoints

{FROM_SECTION_8}

## Fail-closed rules

- Never mark an item `done` unless every gate exited 0 in this attempt.
- Never push, merge or open a PR before the §8 human review.
- Never edit outside the §7 scope lock; never fabricate data, fixtures or mappings.
{FROM_SECTION_3_AND_9 — bullet list}

## Resources

| Path | Purpose |
|------|---------|
| `references/harness-spec.md` | Condensed spec |
| `references/skill-delegation.md` | Delegate loading rules + input contracts |
| `references/HARNESS_DESIGN.md` | Full design (generated copy) |
| `assets/workflow.mermaid.md` | All §14 diagrams |
| `scripts/plan.py` | PLAN.md state: init / next / start / set / note / summary / stop-guard |
| `scripts/revert_item.py` | Undo one item's changes back to `<base>`, keeping PLAN.md |
| `scripts/scope_lock.py` | Scope-lock gate (when §7 has a scope lock) |
