# Plugin evals

Run with Claude Code's `claude plugin eval` against this repo as the plugin `harness-framework`.

## `triggers/` — does each skill fire on its own requests, and only on those?

24 cases: for each of `designer`, `implementer`, `validator`, `enhancer`, three requests that are its job (`*--should-trigger--*`) and three near-misses that are not (`*--should-not--*`: "design a landing page", "validate this form", "improve this prompt", ...). Each grader is a deterministic `tool_used` check on `Skill` with `input_match: "harness-framework:<skill>"`, so no judge model is involved. Sessions get only the `Skill` tool and 3 turns: the run measures the decision to load a skill, not the work after it.

```bash
# quick pass (1 run per case); --ablation none makes the Skill grader count toward the score
claude plugin eval . --model sonnet --runs 1 -j 4 --ablation none --no-publish --trust-plugin --max-cost-usd 5
# full pass (default 3 runs per case) before a release or after editing a skill's description
claude plugin eval . --model sonnet -j 4 --ablation none --no-publish --trust-plugin --max-cost-usd 15
claude plugin eval . --case 'designer--*' ...   # one skill only
```

Each run is a real `claude` session on your login: with a claude.ai subscription it uses your plan's usage limits; the `costUsd` it reports is an API-price estimate. A run that ends with "Reached maximum number of turns (3)" is expected — the decision is already recorded.

When a case fails, fix the skill's `description` (that is what decides triggering), not the case.

| Date | Model | Runs/case | Result |
|------|-------|-----------|--------|
| 2026-11-30 | Sonnet | 1 | 24/24 |
