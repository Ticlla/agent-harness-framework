# Harness spec — unittest-alias-harness (condensed)

Full design: `references/HARNESS_DESIGN.md`.

- **Done means:** every test file that called a unittest alias removed in Python 3.12 is converted and passes with `-W error::DeprecationWarning`, or is `blocked` with a reason; no assertion lost; nothing outside `tests/` + `PLAN.md` changed.
- **Worklist:** `scripts/aliases.py list` (git-tracked `tests/**/*.py` calling a removed alias).
- **State:** `PLAN.md` via `scripts/plan.py`; resume = `plan.py next`.
- **Per item:** `start --max-attempts 2` → record `<base>` → delegate → gates → commit + `done`, or `revert_item.py <base>` + retry, or `blocked`.
- **Gates (§7):** run, flake ×3, `aliases.py check`, `assert_parity.py <base>`, `scope_lock.py <base> --allow '^tests/' --allow '^PLAN\.md$'` — all exit non-zero on failure.
- **Blocked by design:** aliases with no safe replacement (`assertDictContainsSubset`) and tests failing for app bugs (out of scope).
- **Human (§8):** decide blocked items; review the full diff before merge.
