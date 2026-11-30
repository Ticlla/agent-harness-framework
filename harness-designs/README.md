# Harness designs catalog

| Orchestrator | Domain | Design | Home | Status |
|--------------|--------|--------|------|--------|
| unittest-alias-harness | migration | harness-designs/unittest-alias-harness/HARNESS_DESIGN.md | examples/skills/ | built |

One row per orchestrator; `designer` appends rows, `implementer` sets `built`, a `validated` status needs a current `VALIDATION_REPORT.md` (`harness_lint.py report --design` exits 0). Shape and status meanings: `skills/designer/references/harness-design-layout.md`. CI lints every `harness-designs/*/HARNESS_DESIGN.md`.

`unittest-alias-harness` is the worked example (`examples/README.md`): built and replayed end to end by `tests/test_example_e2e.py`, but not `validated` — that status needs a real validator run with an operator's sign-off.

Earlier instances live in standalone sibling repos and are not listed here: `harness-study` → `harness-study-pipeline`, `notebooklm-study-pack` → `notebooklm-harness-framework`.
