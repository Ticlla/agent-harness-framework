# Meta vs instance classification

## Definitions

**Meta** — skills and references that define **how every harness is designed, built and validated**:

- `skills/designer/` (template, contracts in `references/` — gate rules, delegate resolution, runtime enforcement — profiles, §14 rules, `scripts/harness_lint.py`)
- `skills/implementer/` (parse §13/§14, scaffold, orchestrator template, `assets/scripts/`, package)
- `skills/validator/` (preflight, smoke-run, report template)
- `skills/enhancer/` (this skill — classification, briefs, re-run rules)

**Instance** — **one** named orchestrator and its design:

- `harness-designs/<orchestrator>/HARNESS_DESIGN.md` (+ `VALIDATION_REPORT.md`)
- `<home>/<orchestrator>/` (SKILL.md, references, assets, scripts)
- Optional: `harness-designs/<orchestrator>/ENHANCEMENT.md`, `FEEDBACK.log`

`<orchestrator>` is kebab-case and matches the folder name (e.g. `unittest-alias-harness`, the worked example).

## Decision tree

```
Feedback about "the pipeline" or "always" or "every harness"?
  YES → meta (or full-loop if a specific harness is also broken)
  NO  → continue

Feedback names a specific orchestrator or HARNESS_DESIGN_PATH?
  YES → instance (or full-loop if a meta skill caused it)
  NO  → ask user which orchestrator, or treat as meta if about templates only
```

## Examples

| User says | Layer |
|-----------|--------|
| "§7 must always include shell commands in every design" | Meta |
| "unittest-alias-harness is missing the flake gate in SKILL.md" | Instance |
| "The implementer never copies §7 — fix that and update unittest-alias-harness" | full-loop |
| "The runbook already @mentions the team and the notify skill adds one too — double mention" | full-loop (§6 input contract + orchestrator pass-through rule) |
| "The generated reports are text-only — they need diagrams" | full-loop (§3 output contract + a §7 gate that checks it + report refresh) |
| "Add a human checkpoint before the PR in this harness" | Instance |
| "The handoff checklist should require two mermaid blocks" | Meta (and a `harness_lint` check) |
| "The validator should catch gates that only print BLOCK" | Meta |

## Both layers (full-loop)

Use **full-loop** when:

1. Instance is wrong **because** meta allowed or caused it (missing checklist item, weak lint or parse rule), and
2. Fixing only the instance would leave the next harness broken the same way.

Order: **meta first** (small, targeted patch — prefer a `harness_lint` check over a new checklist line when the rule is deterministic), then **instance** (design §§), then **implementer sync**, then **validator**.

## Out of scope for enhancer

| Topic | Use instead |
|-------|-------------|
| New harness from zero | `designer` |
| Converting one item by hand | the delegate skill named in §6 |
| Running the batch | `<orchestrator>` |
