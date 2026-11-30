# Delegate resolution (single source)

Where delegate skills come from and what §6 must record. Designer step 2, template §6/§13, implementer step 3 (gap check) and validator preflight check 3 point here instead of restating it; `harness_lint.py design` enforces the sibling-path rule (`E-S6-SIBLING`).

## Discovery vs resolution

- **Discovery** (design time, to find what exists): scan this repo's `skills/` + `AGENTS.md`, the resolution roots below, and sibling repos `../*/skills/`.
- **Resolution** (run time, what actually loads): the agent runtime loads a skill **by name from its resolution roots**. It never scans sibling repos. A delegate is usable only if it is present in a root of the §2 target runtime.

## Resolution roots (defaults this framework assumes)

| Target runtime (§2) | Roots, by skill name |
|---------------------|----------------------|
| Claude Code | `~/.claude/skills/<name>` (user) · `<target repo>/.claude/skills/<name>` (project) · plugin skills, referenced as `<plugin>:<name>` |
| Cursor | `~/.cursor/skills/<name>` |
| Gemini CLI | `~/.gemini/skills/<name>` |
| Other | the runtime's documented skills directory — name it explicitly in §6 |

`scripts/install.sh` / `install.ps1` install into the user roots (`--target claude|cursor|gemini`). On Claude Code the framework itself ships as the plugin `harness-framework`; its meta-skills then resolve as `harness-framework:<name>`.

## Rules

1. **§6 records the resolved path** of each delegate (root + name, e.g. `~/.claude/skills/jest-to-vitest`, or `<plugin>:<name>` for a plugin skill). Validator preflight check 3 resolves exactly that path and requires a readable `SKILL.md`.
2. **Sibling-only = environment gap.** A delegate found only in `../<repo>/skills/<name>` gets its *install fix* recorded in §6 (e.g. `ln -s ../<repo>/skills/<name> ~/.claude/skills/<name>`) and a setup checkpoint in §8. Never record the sibling path as the location — the lint rejects `../` locations.
3. **Shadowing.** If one name exists in several roots, record which copy the target runtime actually loads (verify by loading the skill by name in that runtime) and list the duplicates. Never rely on scan order.
4. **The orchestrator resolves the same way.** After the implementer scaffolds `<home>/<orchestrator>/`, make it loadable by name before validation — install or symlink it into a root (e.g. `ln -s "$PWD/<home>/<orchestrator>" ~/.claude/skills/<orchestrator>`).
5. **Delegates with their own interpreter.** If a delegate ships `scripts/` + `.venv`, its `.venv` interpreter must exist at the resolved path (preflight check 3).
