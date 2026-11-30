# Worked example: `unittest-alias-harness`

A complete harness built with this framework, small enough to read in ten minutes and run in CI with the Python standard library only.

**The job:** Python 3.12 removed the old `unittest` aliases (`assertEquals`, `failUnless`, `assert_`, `assertRegexpMatches`, …). Migrate every test file of a repo that still uses them — one file at a time, gated, resumable, and without inventing a replacement where none is safe.

| Piece | Path | Role |
|-------|------|------|
| Design (canonical) | [`harness-designs/unittest-alias-harness/HARNESS_DESIGN.md`](../harness-designs/unittest-alias-harness/HARNESS_DESIGN.md) | What `designer` produces: §1–§14, lint-clean |
| Orchestrator | [`skills/unittest-alias-harness/`](skills/unittest-alias-harness/SKILL.md) | What `implementer` produces (§13 home = `examples/skills/`) |
| Delegate | [`skills/unittest-alias-fixer/`](skills/unittest-alias-fixer/SKILL.md) | Rewrites one file; refuses what it cannot convert safely |
| Target repo | [`demo-target/`](demo-target/README.md) | What the harness runs on |
| Replay | [`tests/test_example_e2e.py`](../tests/test_example_e2e.py) | Runs the documented commands end to end in CI |

## What the run does to the demo target

| Item | Outcome | Why |
|------|---------|-----|
| `tests/test_calc.py` | `done` | Aliases replaced; all five gates pass; committed |
| `tests/test_text.py` | `done` | Same |
| `tests/test_config.py` | `blocked` | Uses `assertDictContainsSubset`, which has no drop-in replacement: the delegate refuses, the orchestrator reverts and blocks — a human decides. The replay interrupts the session right after this item starts; the next session resumes it |
| `tests/test_legacy.py` | `blocked` after 2 attempts | The test fails because of a bug in `demo/legacy.py`, which is outside the scope lock: the run gate fails, the item is reverted and retried once, then blocked (bounded retries) |
| `tests/test_clean.py` | not in the worklist | Already uses modern names |

## What it demonstrates

- **Deterministic worklist** — `scripts/aliases.py list`, not "ask the user".
- **State outside the model** — `PLAN.md` via `scripts/plan.py`: resume after an interrupted session, idempotent re-runs, `start --max-attempts` enforcing the retry bound, and `stop-guard` for a Claude Code Stop hook.
- **Gates that fail by exit code** — run (deprecation warnings as errors), flake ×3, no-alias, assertion parity (fidelity proxy) and scope lock; the end-to-end test proves each of them *can* fail.
- **Never fabricate** — a delegate refusal becomes `blocked` with its reason.
- **Validator mechanics** — detached worktree, `<base>` SHA, teardown that leaves no branch behind, all taken verbatim from `skills/validator/references/smoke-run-worktree.md`.

## Try it

```bash
# Lint the design and the orchestrator (what designer / implementer / validator run):
python3 skills/designer/scripts/harness_lint.py design harness-designs/unittest-alias-harness/HARNESS_DESIGN.md
python3 skills/designer/scripts/harness_lint.py orchestrator examples/skills/unittest-alias-harness \
  --design harness-designs/unittest-alias-harness/HARNESS_DESIGN.md

# Replay the whole run without a model:
python3 -m unittest tests.test_example_e2e -v
```

To run it **with a model**, make both skills loadable by name and point a session at a copy of the demo target:

```bash
ln -s "$PWD/examples/skills/unittest-alias-harness" ~/.claude/skills/unittest-alias-harness
ln -s "$PWD/examples/skills/unittest-alias-fixer"   ~/.claude/skills/unittest-alias-fixer
cp -r examples/demo-target /tmp/demo && cd /tmp/demo && git init -q && git add -A && git commit -qm demo
# then, in Claude Code inside /tmp/demo: "migrate the deprecated unittest aliases in this repo"
```

Then load `validator` with `HARNESS_DESIGN_PATH=harness-designs/unittest-alias-harness/HARNESS_DESIGN.md` to produce a real `VALIDATION_REPORT.md`. The catalog lists this harness as `built`, not `validated`: the replay proves the commands and scripts, not that a model follows `SKILL.md` — that takes a real run and an operator's sign-off.
