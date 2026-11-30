# VALIDATION_REPORT — {ORCHESTRATOR_NAME}

> Validated: {YYYY-MM-DD}
> Orchestrator: {orchestrator-name}
> Design: harness-designs/{orchestrator-name}/HARNESS_DESIGN.md
> Design version validated: Version {N} @ {sha256:… — output of `harness_lint.py hash <design>`}
> Round: {N}
> Status: {validated | failed | stale}
> Mode: {orchestrator skill | rules-only}
> Scope: {one item — unit smoke | two items — batch-boundary smoke (§2 Batch shape: batch)}. Full-batch behavior (loop / dedup / termination at scale) NOT exercised.

<!-- Round: validator↔enhancer cycle; after 2 failed rounds escalate to the operator.
     Status=stale: the design changed after this report (the hash no longer matches;
     `harness_lint.py report --design` detects it). Re-validate before trusting it.
     `harness_lint.py report` must exit 0 before the report is final: every placeholder
     filled, one value per choice, and for `validated` every box ticked. -->

## Item(s) under test

- Worklist item 1: {id / path} — {canonical / smallest representative}
- Worklist item 2 (Batch shape: batch only): {id / path} — {dedup-skip case / next item} or `n-a`
- Selector from §3: {tag/header/dir/manifest/command}
- Batch-boundary result (two-item runs): {advanced past item 1, dedup/skip applied, terminated cleanly — pass / fail / n-a}

## Preflight (light, fail-fast)

- [ ] 0b `harness_lint.py design` (and `orchestrator`) exit 0 — warnings: {list or none}
- [ ] Orchestrator files present (`SKILL.md`, `assets/workflow.mermaid.md`, `references/`, `scripts/`)
- [ ] §7 gates runnable-shaped (command + where-to-run + filter syntax) and exit non-zero on failure
- [ ] §6 delegates resolve at the paths §6 records (readable `SKILL.md`; venv interpreter present if applicable)
- [ ] Declared dependency pins resolve (or: none declared)
- Environment dependencies (delegates installed outside this repo): {list paths, or "none"}

## Smoke-run

- Worktree: {path} (discarded after run)
- Base SHA (`<base>` for §7 scope gates): {`git -C <wt> rev-parse HEAD` right after creation}
- Bootstrap (§2): {commands run, or none}
- Session: {independent (claude -p, model …) via smoke_run.py | in-session (no Claude Code CLI)}
- Orchestrator loaded by name: {yes | no | n-a (in-session)}
- Request: {exact request given to the session, incl. operator pre-authorizations}
- Work done: {N commit(s), M uncommitted path(s) | none | n/a}
- Transcript: {path, or n-a}
- Orchestrator executed on item(s): {yes / no}
- Branches created by the run: {none, or names — deleted with operator OK yes/no}

## Gate results (§7)

| Gate | Command | Result |
|------|---------|--------|
| run | {cmd} | {pass / fail} |
| flake | {cmd} | {pass / fail} |
| scope-lock | §7 scope lock vs Base SHA (exit 1 = block) | {pass / fail} |
| fidelity-parity (migration only) | {cmd} | {pass / fail / n-a} |

## Prompt audit

Prompt audit: {n/a — skipped | clean | N Critical / M Warning — list}

## Trigger eval

Trigger eval: {n/a — skill-creator not installed / not Claude Code | N/M should-trigger, K/L should-not-trigger correct — proposed description, if any}

## Human sign-off (§8)

- [ ] Operator: gates passed + output looks correct — {name, date}
- Notes: {fidelity / brand / UX observations}

---

## Failure signal (only if Status = failed — delete this section otherwise)

> Drop-in compatible with `enhancer` ENHANCEMENT_BRIEF intake.

- Trigger: system
- Root cause: {failed handoff | drift | runtime mismatch}
- Symptom: {which §7 gate failed / which §8 check declined / preflight gap}
- Suggested mode: {instance-only | meta-only | full-loop}
- Target files: {paths}

Handoff: `Load enhancer with the failure signal above (Trigger: system).`
