# Smoke-run in an isolated worktree

Run the orchestrator on the one picked item in a **throwaway** worktree of the §2 target repo. Nothing reaches a shared branch; the worktree is discarded regardless of outcome.

## Choose the isolation mechanism

Default to a **plain git worktree**. Use a domain-specific worktree skill **only when the design's §2/§13 names one** — the validator is a meta skill and must not assume any particular stack.

- **Otherwise (default)** → plain git worktree on a **detached HEAD**:
  ```bash
  # <target> = §2 target repo path; <base> = §2 branch, or any commit-ish (origin/main, a SHA)
  # <wt> = /tmp/hv-<orchestrator>-<timestamp>, e.g. /tmp/hv-my-harness-20261129213000
  git -C <target> worktree add --detach <wt> <base>
  ```
  - **`--detach` is required.** Git refuses to check out a branch that another worktree already has checked out, and the operator's checkout is usually on `<base>` (`fatal: '<base>' is already used by worktree …`). A detached HEAD needs no branch, so the smoke-run shares no branch with the operator's checkout.
  - **Never** get around that error with `-f`/`--force`, or by switching the operator's checkout to another branch. Two worktrees on one branch means every commit in the smoke-run moves the operator's real branch, and their checkout then shows phantom staged changes.
  - Choose `<wt>` once and reuse that literal path in every later command and in the report — shell variables do not survive between agent tool calls.
- **Design names a worktree skill** (e.g. one that also assigns a deterministic dev-server port) → follow that skill's SKILL.md instead.

## Run

1. **Record `<base>`** — right after creating the worktree, run `git -C <wt> rev-parse HEAD` and keep that SHA (also in the report). It is the `<base>` for the §7 scope-lock gate: diffing against it catches every change the smoke-run makes, committed or not.
2. **Bootstrap** — run the §2 `Worktree bootstrap` commands inside `<wt>` (a fresh worktree has none of the untracked deps/env files: `node_modules`, `.venv`, `.env`). A bootstrap failure is an environment failure, recorded as such — not a harness failure.
3. Operate **inside the worktree path** — every orchestrator action and every §7 gate runs there. The orchestrator must be loadable by name (`../../designer/references/delegate-resolution.md` rule 4).
4. Run the orchestrator on the picked item(s) only (not the full worklist) — **in a fresh session**. Your own context already holds the design, the gates and the outcome you expect, so a run inside it proves less than it seems and never shows whether the orchestrator loads by name. With Claude Code:
   ```bash
   python3 <this skill>/scripts/smoke_run.py --wt <wt> --skill <orchestrator> \
     --delegate <§6 delegate> [--delegate ...] [--model sonnet] \
     --request "<§13 trigger phrase, whole-repo>. This is the harness's own validation run: go ahead without a validation report, and work in this throwaway checkout as it is (detached HEAD, commit here, no new branch). Process only the first 2 items of the plan, then stop."
   ```
   **Pre-authorize what the operator would answer.** A headless session has nobody to answer it. An orchestrator that correctly asks "not validated — go on?" (its Preflight) or "detached HEAD — create a work branch?" would stop there and do nothing, so the request carries those answers as fixed operator pre-authorizations: proceed without a validation report (this run *is* the validation), and work on the detached throwaway checkout. They grant nothing else — no item names, no expected outcome, no push. Only include them with the operator's OK; record the exact request in the report. A session that still stops to ask leaves the worktree untouched and the script fails it with `Work done: none`.
   **Scope the request by count, never by naming items.** "Fix tests/a.py and tests/b.py" reads as per-file work, which is the delegate's job (orchestrator descriptions say "for a single file use <delegate>"), so the session loads the delegate directly and skips the plan, the gates and the per-item commits. That is a real trigger failure of the request, not of the harness, and it proves nothing. Use the whole-repo trigger phrase and limit the run to the first one or two items of the plan (`pick-worklist-item.md`).
   The session gets only that request; it may read, edit and run commands in `<wt>`, never `git push` or `gh`, and has no MCP servers. The script writes `<wt>.transcript.jsonl` (outside the worktree, swept by the preflight glob) and prints the lines to copy into the report: `Session`, `Orchestrator loaded by name`, skills loaded, tool calls, turns, how it ended. Exit 1 = it did not load the orchestrator, loaded a `--delegate` before it (the delegate was used directly, bypassing the harness), changed nothing (`Work done: none`), errored or timed out — a `failed` validation (root cause `runtime mismatch`; not loading by name usually means the orchestrator's `description` or its install). Each run uses the operator's Claude Code login and plan usage.
   Without Claude Code (Cursor, Gemini CLI), run the orchestrator in-session and record `Session: in-session (no Claude Code CLI)` — the report then cannot claim an independent run.
5. Honor the §7 authoring gotchas the designer recorded:
   - run from the location §7 specifies (repo root vs worktree),
   - set required env / baseURL (avoid connection-refused against a dead localhost),
   - use the real filter mechanism (flag vs env var; the wrapper may reject `--grep`),
   - beware test-runner ignore globs (`testIgnore: ['**/.worktrees/**']` → "No tests found" if you run from an ignored path).

## Hard limits

- **Never** `git push`, open a PR, or commit to a shared branch.
- A local throwaway commit inside the worktree is fine if a gate needs it: on the detached HEAD it moves no branch, and it becomes unreachable once the worktree is removed.

## Teardown (always)

```bash
git -C <target> worktree remove <wt> --force
git -C <target> worktree prune
```

**Branches the run created.** Many orchestrators create a branch per item; in the target repo those branches outlive the worktree. Snapshot before creating the worktree and compare after teardown:

```bash
git -C <target> for-each-ref --format='%(refname:short)' refs/heads > <wt>.refs-before   # before worktree add
git -C <target> for-each-ref --format='%(refname:short)' refs/heads | grep -vxF -f <wt>.refs-before   # after teardown: new branches
```

List any new branch in the report; delete them (`git -C <target> branch -D <name>`) only with the operator's OK, then remove `<wt>.refs-before` (the preflight sweep's `/tmp/hv-<orchestrator>-*` glob also catches it).

For a design-named worktree skill, follow its own teardown. Confirm the target repo working tree is clean afterward and record the worktree path (now removed) in the report.

If a run is interrupted before this teardown runs, the worktree leaks under `/tmp/hv-<orchestrator>-*`. Teardown here is the primary cleanup; the next validation's preflight sweep (`preflight-checklist.md` check 0) is the backstop that clears orphans scoped to the orchestrator.
