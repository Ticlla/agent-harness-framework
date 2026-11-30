# Workflow diagrams — {ORCHESTRATOR_NAME}

> Template for HARNESS_DESIGN.md §14. The implementer copies the filled §14 to `<home>/{ORCHESTRATOR_NAME}/assets/workflow.mermaid.md`.

## Skill bundle

```mermaid
flowchart LR
  HD[designer] -->|HARNESS_DESIGN.md| HI[implementer]
  HI -->|creates| OR[{ORCHESTRATOR_NAME}]
  HV[validator] -.->|smoke-runs| OR
  OR --> D1[{DELEGATE_1}]
  OR --> D2[{DELEGATE_2}]
```

## Orchestrator batch flow

```mermaid
flowchart TD
  Start([Start]) --> Resume[Read PLAN.md: resume at first in-progress or todo]
  Resume --> Setup[Setup worktree + bootstrap]
  Setup --> Loop{More work?}
  Loop -->|yes| Base[Record base SHA]
  Base --> Work[Delegate sub-workflow on one item]
  Work --> Gates[§7 gates]
  Gates --> Pass{Pass?}
  Pass -->|no, attempts left| Revert[Revert item to base] --> Work
  Pass -->|no, attempts spent| Blocked[Mark blocked + reason]
  Pass -->|yes| Done[Mark done]
  Blocked --> Loop
  Done --> Loop
  Loop -->|no| HITL[Human review]
  HITL --> End([End])
```

## Verification gates (optional)

```mermaid
flowchart LR
  G1[gate 1] --> G2[gate 2] --> OK([done])
```

## Delegation graph

```mermaid
flowchart TD
  ORCH[{ORCHESTRATOR_NAME}]
  ORCH --> D1[{DELEGATE_1}]
  ORCH --> D2[{DELEGATE_2}]
```
