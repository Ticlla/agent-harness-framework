# Skill delegation — unittest-alias-harness

| Delegate | Resolved path (§6) | When | Input contract |
|----------|--------------------|------|----------------|
| `unittest-alias-fixer` | `~/.claude/skills/unittest-alias-fixer` | Once per attempt, step 3 of the per-item loop, in a fresh subagent | Pass the repo-relative test path **unchanged**; it rewrites only that file. Exit 0 = converted; exit 3 = refused (no safe replacement), file untouched → revert + `blocked` with its stderr line; exit 2 = usage error |

Load the delegate by name; never copy its mapping into this skill. In this repo it lives at `examples/skills/unittest-alias-fixer` — symlink it into `~/.claude/skills/` (design §6 environment gap).
