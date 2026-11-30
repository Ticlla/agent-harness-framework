# EnhancementBrief

> Date: {YYYY-MM-DD}
> Mode: meta-only | instance-only | full-loop
> Orchestrator: {name-or-none}
> Trigger: user | system

## Problem

{What is wrong?}

## Root cause

{meta gap | instance drift | runtime mismatch | unclear spec}

## Target files

- {path}
- {path}

## Out of scope

- {explicit non-goals}

## Patches (numbered)

1. {concrete edit}
2. {concrete edit}

## Re-run plan

| Skill | Run? | Scope |
|-------|------|-------|
| designer | yes/no | {sections or none} |
| implementer | yes/no | HARNESS_DESIGN_PATH=... UPDATE_IN_PLACE=true |
| validator | yes/no | re-validate after a behavioral change (old report → stale) |

## Validation

- [ ] `harness_lint.py design` / `orchestrator` exit 0 (if instance)
- [ ] Handoff checklist judgment items (if instance)
- [ ] Repo tests pass (if meta)
- [ ] `package_skill.py` (implementer `scripts/`, if orchestrator changed)
- [ ] User confirmation (if large change)

## Source messages (summary)

- {bullet}
- {bullet}

## Lesson for meta (optional)

{Should this instance fix become a designer/implementer rule?}
