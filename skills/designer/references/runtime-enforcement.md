# Runtime enforcement (§4 "Runtime lever")

Gates in §7 are commands the orchestrator *runs*. A model can still skip one or stop early and say "done". Where the §2 target runtime offers hooks or permissions, use them so the runtime — not the model's goodwill — enforces the rules. Declare each lever you use in §4; the implementer ships the snippets as orchestrator `assets/`.

Minimal by default: add enforcement for the failure that would hurt (stopping mid-item, pushing during a run), not for every rule.

## Claude Code

Configured in the **target repo's** `.claude/settings.json` (project scope; commit it or keep it in `.claude/settings.local.json`). Verify the hook schema against the Claude Code version in use.

**Block stopping while an item is in progress.** The orchestrator's `scripts/plan.py stop-guard` reads the Stop-hook payload from stdin and exits 2 (which blocks the stop and feeds the reason back to the model) while `PLAN.md` has an `in-progress` item. It allows the stop when `stop_hook_active` is true, so it can never loop.

```json
{
  "hooks": {
    "Stop": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 ~/.claude/skills/<orchestrator>/scripts/plan.py --plan \"$CLAUDE_PROJECT_DIR/PLAN.md\" stop-guard"
          }
        ]
      }
    ]
  }
}
```

**Forbid pushes during a run** (the human pushes after §8 review):

```json
{ "permissions": { "deny": ["Bash(git push:*)"] } }
```

**One subagent per item.** Run each item's delegate work in a subagent with a fresh context (the Agent/Task tool); the orchestrator keeps only `PLAN.md` state and gate results. This keeps a 50-item batch from exhausting the context window and keeps one item's details from leaking into the next.

## Cursor / Gemini CLI / other runtimes

Use the runtime's own hook or rule mechanism if it has one. Runtime-agnostic fallback: a git `pre-commit` hook in the target repo that runs the deterministic §7 gates, so a commit that breaks them is refused no matter which agent made it.

## What not to enforce with hooks

Human-judgment gates (§8) — a hook cannot judge fidelity or brand. Keep them as explicit pause points.
