<!-- Thanks for contributing! Keep the title concise. -->

## Summary

<!-- What does this change do, and why? Link any relevant design/doc. -->

## Motivation

<!-- The problem this solves. If it traces to a design section, cite it (e.g. §7 gates). -->

## Change type

- [ ] Bug fix (non-breaking)
- [ ] New feature / reference (non-breaking)
- [ ] Breaking change (changes a meta-skill contract or design section)
- [ ] Docs only

## Checklist

- [ ] I read [AGENTS.md](../AGENTS.md) and matched the surrounding style.
- [ ] I edited the **canonical** design (`harness-designs/<orch>/HARNESS_DESIGN.md`), not a generated copy under `skills/<orch>/references/`.
- [ ] I ran `python3 skills/designer/scripts/harness_lint.py skill skills/<name>` for every skill I touched and the tests (`python3 -m unittest discover -s tests`), and they passed. (Windows: use `python` or `py -3` in place of `python3`.)
- [ ] No secrets, tokens, or local settings (`.claude/`) are included in this PR.
- [ ] I updated docs where the change affects behavior.

## Verification

<!-- How did you confirm it works? Command(s), output summary, or smoke-run reference. -->
