#!/usr/bin/env python3
"""check_mermaid.py - render every mermaid diagram in the repo; fail if one does not parse.

Scans git-tracked *.md files (```mermaid blocks) and *.mmd files, and renders each
diagram with mermaid-cli (`mmdc`). Template placeholders such as {DELEGATE_1} are
rendered as plain words, so templates are checked too. A block whose whole body is a
placeholder ({EMBED_...}) or an ellipsis is an instruction, not a diagram: it is
reported as SKIP.

Usage:
    python3 scripts/check_mermaid.py

Needs Node.js. Uses `mmdc` from PATH (CI: `npm install -g @mermaid-js/mermaid-cli@11`),
else falls back to `npx -y @mermaid-js/mermaid-cli@11` (slower: one download).
Chromium runs with --no-sandbox, as GitHub's Ubuntu runners require.

Exit codes: 0 = every diagram rendered; 1 = at least one failed; 2 = no mermaid-cli.
Stdlib only, Python 3.8+. Windows: use `python` or `py -3`.
"""

import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
BLOCK = re.compile(r"^[ \t]*```mermaid[ \t]*\n(.*?)^[ \t]*```[ \t]*$", re.M | re.S)
# Match only framework template placeholders (same convention as harness_lint.py),
# never Mermaid decision diamonds like `Check{Valid}` or hexagons `H{{Ready}}`.
PLACEHOLDER = re.compile(r"\{([A-Z][A-Z0-9_]{2,}|proposed-skill-name|orchestrator)\}")
NOT_A_DIAGRAM = re.compile(r"^(\{[^{}\n]+\}|\.\.\.)$")


def sanitize_source(source):
    return PLACEHOLDER.sub(r"\1", source)


def tracked(*patterns):
    out = subprocess.run(["git", "ls-files", "-z", "--", *patterns], cwd=str(REPO),
                         capture_output=True, check=True).stdout
    return sorted(p.decode("utf-8") for p in out.split(b"\0") if p)


def diagrams():
    """[(label, source)] for every diagram; labels look like path#N."""
    found = []
    for rel in tracked("*.md"):
        text = (REPO / rel).read_text(encoding="utf-8")
        for i, m in enumerate(BLOCK.finditer(text)):
            found.append(("%s#%d" % (rel, i), m.group(1)))
    for rel in tracked("*.mmd"):
        found.append((rel, (REPO / rel).read_text(encoding="utf-8")))
    return found


def mermaid_cli():
    # Return the resolved executable path so Windows invokes mmdc.cmd / npx.cmd without shell=True.
    mmdc = shutil.which("mmdc")
    if mmdc:
        return [mmdc]
    npx = shutil.which("npx")
    if npx:
        return [npx, "-y", "@mermaid-js/mermaid-cli@11"]
    return None


def main():
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    cli = mermaid_cli()
    if cli is None:
        print("check_mermaid.py: no mmdc or npx on PATH (install Node.js)", file=sys.stderr)
        return 2

    ok = failed = skipped = 0
    with tempfile.TemporaryDirectory(prefix="mermaid-check-") as tmp:
        tmp = Path(tmp)
        config = tmp / "puppeteer.json"
        config.write_text('{"args": ["--no-sandbox", "--disable-setuid-sandbox"]}', encoding="utf-8")
        for n, (label, source) in enumerate(diagrams()):
            if NOT_A_DIAGRAM.match(source.strip()):
                skipped += 1
                print("  SKIP  %s (placeholder, not a diagram)" % label)
                continue
            src = tmp / ("d%03d.mmd" % n)
            src.write_text(sanitize_source(source), encoding="utf-8")
            proc = subprocess.run(cli + ["-q", "-i", str(src), "-o", str(src.with_suffix(".svg")),
                                         "-p", str(config)], capture_output=True, text=True,
                                  encoding="utf-8", errors="replace")
            if proc.returncode == 0:
                ok += 1
                print("  OK    %s" % label)
            else:
                failed += 1
                print("  FAIL  %s" % label)
                for line in (proc.stdout + proc.stderr).strip().splitlines()[:15]:
                    print("        " + line)

    print("\nRESULT: %d rendered, %d failed, %d skipped" % (ok, failed, skipped))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
