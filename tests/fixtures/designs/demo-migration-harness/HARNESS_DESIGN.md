# HARNESS_DESIGN.md

> **Output path:** `harness-designs/demo-migration-harness/HARNESS_DESIGN.md`
> Harness architecture for: **Migrate every Jest spec in a demo app to Vitest**
> Domain profile: **migration**
> Designed: 2026-11-29

Test fixture for `skills/designer/scripts/harness_lint.py`: a small but complete
design that must lint clean. `tests/test_harness_lint.py` breaks copies of it on
purpose.

## 1. Objective

Every `*.test.js` file under `src/` runs green under Vitest with the same
assertions it had under Jest; Jest is no longer referenced.

## 2. Constraints

| Dimension | Choice |
|-----------|--------|
| Primary domain | migration |
| Target runtime | Claude Code |
| Batch shape | batch |
| Source repo(s) (read) | `../demo-app` @ `main` |
| Target repo(s) (write) | `../demo-app` @ `main` (one branch per item) |
| Worktree bootstrap | `npm ci` |
| Risk tolerance | low |
| Autonomy level | execute-with-gates |
| Session length | multi-session |

## 3. Agent behaviors (target)

- Worklist: `git ls-files 'src/**/*.test.js'` (deterministic; 12 files at design time).
- Skip items already listed as `done` in `PLAN.md`.
- Record `git rev-parse HEAD` as `<base>` before each item's work.
- Delegate the conversion of one file to `jest-to-vitest`; pass the file path unchanged.
- Run the §7 gates; on failure retry once, then mark the item `blocked`.

## 4. Primitive stack

| Primitive | Role in this harness | Lever |
|-----------|----------------------|-------|
| Agent loop | One item per iteration, bounded retry | Orchestrator skill |
| Verification | §7 gates after every item | Gate commands |
| Human-in-the-loop | Fidelity review before merge | §8 |
| Memory | `PLAN.md` status table | Repo file |

## 5. Context strategy

Only the current spec and its imports enter context; progress lives in `PLAN.md`.

## 6. Tool & skill surface

### Delegate skills (existing — load on demand)

| Skill | Role in this harness | Location | When to load | Input contract |
|-------|----------------------|----------|--------------|----------------|
| `jest-to-vitest` | Converts one spec file | `~/.claude/skills/jest-to-vitest` | Per item | Receives the spec path unchanged; edits that file only |

### Avoid

- Rewriting application code under `src/` outside `*.test.js` files.

## 7. Verification & completion gates

```bash
# Placeholders (define once):
#   <spec-path> = spec under test
#   <base>      = SHA recorded with `git rev-parse HEAD` before the item's work started
npx vitest run <spec-path>
npx vitest run <spec-path> --repeat=4
changed="$(git -c core.quotePath=false diff --name-only --no-renames <base>)" || exit 1
untracked="$(git -c core.quotePath=false ls-files --others --exclude-standard)" || exit 1
oos="$(printf '%s\n%s\n' "$changed" "$untracked" | grep -vE '^$|\.test\.js$|^PLAN\.md$' || true)"
if [ -n "$oos" ]; then printf 'BLOCK: out-of-scope changes:\n%s\n' "$oos"; exit 1; fi
echo "OK: scope lock"
```

Fidelity parity (every Jest assertion has a Vitest counterpart) is a **§8 judgment gate**.

## 8. Human checkpoints

- Approve the Jest → Vitest mapping of custom matchers before the first item.
- Fidelity-parity review of each converted spec before merge.

## 9. Risks & anti-patterns

- Snapshot files silently regenerated instead of compared.

## 10. Expiry table

| Component | Exists because | Remove when |
|-----------|----------------|-------------|
| Flake gate | Vitest timing differs from Jest | Specs stay green for a month |

## 11. Design notes / prior art (optional)

- None.

## 12. Repo artifacts (optional)

| Artifact | Purpose |
|----------|---------|
| `PLAN.md` | Per-item status table: spec, status (todo/in-progress/done/skipped/blocked), progress count |

## 13. Skill implementation plan (required)

| Item | Value |
|------|--------|
| Implementation mode | orchestrator skill |
| New orchestrator skill name | `demo-migration-harness` |
| Orchestrator home (repo/path) | this repo `skills/` |
| Orchestrator owns | worklist, loop, gates, PLAN.md, HITL |
| Delegate skills (reference only) | `jest-to-vitest` |
| New skills needed (gaps) | none |
| assets/ templates | `PLAN.template.md` |
| AGENTS.md index line | Migrates every Jest spec of a repo to Vitest, one gated item at a time |

```text
Prompt engineering: guide consulted = none — model not pinned; audit = clean
```

### Orchestrator workflow graph (summary)

```
intake -> setup -> loop(item -> jest-to-vitest -> gates) -> human review
```

## 14. Workflow diagrams (Mermaid)

### Skill bundle

```mermaid
flowchart LR
  HD[designer] --> HI[implementer]
  HI --> OR[demo-migration-harness]
  OR --> HV[validator]
  OR --> D1[jest-to-vitest]
```

### Orchestrator batch flow

```mermaid
flowchart TD
  Start([Start]) --> Intake[Read PLAN.md]
  Intake --> Loop{More work?}
  Loop -->|yes| Work[jest-to-vitest on one spec]
  Work --> Gates[§7 gates]
  Gates --> Pass{Pass?}
  Pass -->|no, retry left| Work
  Pass -->|no, retries spent| Blocked[Mark blocked]
  Blocked --> Loop
  Pass -->|yes| Loop
  Loop -->|no| HITL[Human review]
  HITL --> End([End])
```

### Delegation graph

```mermaid
flowchart TD
  ORCH[demo-migration-harness]
  ORCH --> D1[jest-to-vitest]
```
