# demo-target

Tiny Python project used as the **target repo** of the `unittest-alias-harness` worked example.
Its tests still use `unittest` aliases that Python 3.12 removed (`assertEquals`, `failUnless`, …).

`tests/test_example_e2e.py` copies this folder into a temp git repo and replays the harness on it:

- `tests/test_calc.py`, `tests/test_text.py` — convertible → end `done`
- `tests/test_config.py` — uses `assertDictContainsSubset`, which has no drop-in replacement → `blocked` (never fabricated)
- `tests/test_legacy.py` — fails because of a bug in `demo/legacy.py`, which is out of scope → gates fail twice → `blocked`
- `tests/test_clean.py` — already modern → not in the worklist

Run the tests: `python -m unittest discover -s tests -t .`
