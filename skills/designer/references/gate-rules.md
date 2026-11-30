# Gate rules (§7, single source)

What a §7 gate must be. The template §7 comment, the designer handoff checklist, the implementer file checklist and validator preflight check 2/2b point here instead of restating it. Rules marked **(lint)** are enforced by `scripts/harness_lint.py`.

## 1. Deterministic checks are executable and fail by exit code (lint)

A check that is a count, threshold, regex/form, path shape, presence or resolution MUST be a command or a `scripts/` invocation that **exits non-zero when the check fails**. Never prose for the model to "verify", and never a command that only *prints* its verdict — `... && echo BLOCK || echo OK` exits 0 either way, so anything that chains gates by exit code reads BLOCK as a pass (`E-PRINT-GATE`). An orchestrator design with no §7 code block fails (`E-S7-NO-GATE`).

Real failure behind this rule: a content harness marked items "done" while failing word-count and grounding checks that existed only as prose.

## 2. Human-judgment gates are labeled

Fidelity, brand, pedagogy, UX: write them as **"§8 judgment gate"** so the implementer does not fake a command for them. They surface at the §8 sign-off.

## 3. Copy-paste-ready

One placeholder convention (e.g. `<spec-path>`, `<base>`), each defined once; no mix of concrete paths and placeholders for the same argument across §7 and the orchestrator `SKILL.md`. Commands record **where to run** (repo root vs worktree), required **env/baseURL**, and the real **filter mechanism** (flag vs env var). Watch runner ignore globs (`testIgnore: ['**/.worktrees/**']` → "No tests found" inside a worktree). Derive all of it from the real target repo (designer step 3), never from a generic guess.

## 4. Scope lock

Fails (exit 1) if anything changed since `<base>` outside the allowed paths, where `<base>` is a **SHA** the orchestrator records with `git rev-parse HEAD` before each item's work (a branch name can move mid-run). It must see:

- changes already **committed** since `<base>` (a delegate or a throwaway commit can leave `git status` clean),
- **untracked** files,
- **both sides of a rename**.

`git status --porcelain` alone misses committed changes and lets a rename out of scope pass; `git diff --name-only` alone misses untracked files. Prefer the implementer's portable `scripts/scope_lock.py` (which uses NUL-separated `git diff --name-only --no-renames -z <base>` + `git ls-files --others --exclude-standard --full-name -z` and works on POSIX and Windows).

Gates that *run* code leave artifacts (`__pycache__/`, build output, coverage files). They are untracked, so the scope lock blocks them unless the target's `.gitignore` covers them — check that in recon and record any needed ignore entry as a §8 setup checkpoint, rather than widening the allowed paths. (The worked example's end-to-end test caught exactly this.)

## 5. Migration / porting

- **Fidelity parity:** every source assertion/behavior is represented in the target or explicitly waived with a reason. A deterministic proxy (e.g. assertion count before vs after) is a script gate; the full review is a §8 judgment gate.
- **Data/dependency mapping:** source fixtures/data/env map to target equivalents; on **no equivalent**, the item is `blocked` and escalated — never fabricated.

## 6. Executable artifacts

When the deliverable runs (codemod, transform, generator, script): an **execution gate** (it runs green on its own fixtures) and a **dependency-reality check** (every pinned version resolves to a published release). Presence-only definitions of done are rejected — a shape check once scored a codemod 6/6 that threw on every input and pinned a version that did not exist.

## 7. Flakiness

Test gates repeat the run (e.g. `--repeat-each=5`) before an item counts as done.

## 8. Bounded retries

An item that fails its gates gets at most **N attempts** (default 2, set in §3); then it is marked `blocked` with the reason and the loop moves on. A loop that retries forever is a design defect. The implementer's `scripts/plan.py start --max-attempts N` enforces it.

## 9. Gate sensitivity (recommended)

Prove each deterministic gate can fail: run it once against a deliberately broken input (an out-of-scope file, a leftover pattern, a removed assertion) and confirm a non-zero exit. A gate that has never failed proves nothing.
