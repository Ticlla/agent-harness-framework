---
name: unittest-alias-fixer
description: Replaces unittest assertion aliases that Python 3.12 removed (assertEquals, failUnless, assert_, assertRegexpMatches, ...) with their modern names in ONE test file. Refuses files that use an alias with no drop-in replacement (assertDictContainsSubset) instead of inventing one. Delegate of the unittest-alias-harness example; for a whole repo use that orchestrator.
---

# unittest alias fixer

Converts **one** Python test file. The worked example's delegate: the orchestrator (`unittest-alias-harness`) owns the worklist, gates and state; this skill only rewrites the file it is given.

## Input contract

- Input: one repo-relative path to a `*.py` test file, passed **unchanged** by the orchestrator.
- Output: that file rewritten in place, nothing else touched.

## Run

```bash
python3 <this skill's dir>/scripts/fix_aliases.py <test-file>
```

| Exit | Meaning | Caller does |
|------|---------|-------------|
| 0 | Every alias replaced (or none present) | run the gates |
| 3 | The file uses an alias with **no safe replacement** (listed on stderr); the file is left **unchanged** | stop: mark the item `blocked` with that reason — never hand-write a replacement |
| 2 | Usage error / unreadable file | fix the call |

## Mapping

| Removed alias | Replacement |
|---------------|-------------|
| `assertEquals`, `failUnlessEqual` | `assertEqual` |
| `assertNotEquals`, `failIfEqual` | `assertNotEqual` |
| `assertAlmostEquals`, `failUnlessAlmostEqual` | `assertAlmostEqual` |
| `assertNotAlmostEquals`, `failIfAlmostEqual` | `assertNotAlmostEqual` |
| `assert_`, `failUnless` | `assertTrue` |
| `failIf` | `assertFalse` |
| `failUnlessRaises` | `assertRaises` |
| `assertRegexpMatches` | `assertRegex` |
| `assertNotRegexpMatches` | `assertNotRegex` |
| `assertRaisesRegexp` | `assertRaisesRegex` |
| `assertDictContainsSubset` | **none** — its argument order and semantics differ from any replacement; a human decides |
