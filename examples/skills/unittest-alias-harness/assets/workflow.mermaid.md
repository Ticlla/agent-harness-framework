# Workflow diagrams — unittest-alias-harness

> Generated copy of design §14 (canonical: `harness-designs/unittest-alias-harness/HARNESS_DESIGN.md`).


## Skill bundle

```mermaid
flowchart LR
  HD[designer] --> HI[implementer]
  HI --> OR[unittest-alias-harness]
  HV[validator] -.->|smoke-runs| OR
  OR --> D1[unittest-alias-fixer]
```

## Orchestrator batch flow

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

## Delegation graph

```mermaid
flowchart TD
  ORCH[unittest-alias-harness]
  ORCH --> D1[unittest-alias-fixer]
```
