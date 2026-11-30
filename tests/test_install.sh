#!/usr/bin/env bash
# Scenario tests for scripts/install.sh (POSIX side; tests/test_install.ps1 covers install.ps1).
# Usage: bash tests/test_install.sh        Exit 0 = all scenarios pass.
# Every install targets a temp dir and HOME is redirected, so nothing touches your real setup.
set -uo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
W="$(mktemp -d)"; trap 'chmod -R u+w "$W" 2>/dev/null; rm -rf "$W"' EXIT
mkdir -p "$W/home" "$W/ext"
export HOME="$W/home"            # backups land here, never in the real home
I="$REPO/scripts/install.sh"; T="$W/skills"
strip() { sed 's/\x1b\[[0-9;]*m//g'; }
pass=0; fail=0
check() { if eval "$2"; then echo "  PASS  $1"; pass=$((pass+1)); else echo "  FAIL  $1"; fail=$((fail+1)); fi; }
# shellcheck disable=SC2034  # out/rc are read inside the eval strings passed to check()
run() { out="$(bash "$I" "$@" 2>&1 | strip)"; rc=${PIPESTATUS[0]}; }

echo "== syntax"; check "bash -n" "bash -n '$I'"

echo "== help"; run --help
check "help shows --force"            "grep -q -- '--force' <<<\"\$out\""
check "help shows last example"       "grep -q 'show what is installed where' <<<\"\$out\""
check "help shows Existing skills"    "grep -q 'never deleted' <<<\"\$out\""
check "help has no code lines"        "! grep -q 'set -euo' <<<\"\$out\""

echo "== fresh install"; run install --target "$T"
check "exit 0" "[ $rc -eq 0 ]"; check "5 installed" "grep -q 'Done. 5 skill(s) installed' <<<\"\$out\""
check "sentinel present" "[ -e '$T/designer/.ahf-installed' ]"

echo "== reinstall over our copies"; run install --target "$T"
check "exit 0" "[ $rc -eq 0 ]"; check "no skip warning" "! grep -q skipped <<<\"\$out\""
check "no nesting" "[ ! -e '$T/designer/designer' ]"

echo "== foreign real dir (default: skip)"
rm -rf "$T/prompt-engineering"; mkdir -p "$T/prompt-engineering"; echo "MY OWN" > "$T/prompt-engineering/SKILL.md"
run install --target "$T"
check "exit 1" "[ $rc -eq 1 ]"
check "foreign content intact" "grep -q 'MY OWN' '$T/prompt-engineering/SKILL.md'"
check "summary names it" "grep -q 'NOT installed.*prompt-engineering' <<<\"\$out\""
check "rerun hint has --force" "grep -q -- '--skills prompt-engineering --force' <<<\"\$out\""
check "others installed" "grep -q 'Done. 4 skill(s) installed' <<<\"\$out\""
check "no backup dir yet" "[ ! -d '$HOME/.ahf-backups' ]"

echo "== foreign + -y (must still skip)"; run install --target "$T" -y
check "exit 1" "[ $rc -eq 1 ]"; check "still intact" "grep -q 'MY OWN' '$T/prompt-engineering/SKILL.md'"

echo "== foreign + --force (backup, then replace)"; run install --target "$T" --force
bk="$(find "$HOME/.ahf-backups" -mindepth 2 -maxdepth 2 -name prompt-engineering 2>/dev/null | head -1)"
check "exit 0" "[ $rc -eq 0 ]"
check "backup has original" "[ -n '$bk' ] && grep -q 'MY OWN' '$bk/SKILL.md'"
check "backup outside skills dir" "case '$bk' in '$T'/*) false ;; *) true ;; esac"
check "ours installed" "[ -e '$T/prompt-engineering/.ahf-installed' ] && grep -q 'name: prompt-engineering' '$T/prompt-engineering/SKILL.md'"
check "summary mentions backup" "grep -q 'backed up to' <<<\"\$out\""

echo "== copy -> link -> copy (repo must survive)"
run install --target "$T" --link
check "link exit 0" "[ $rc -eq 0 ]"; check "is symlink" "[ -L '$T/designer' ]"
run install --target "$T"
check "copy exit 0" "[ $rc -eq 0 ]"; check "link replaced by dir" "[ ! -L '$T/designer' ] && [ -d '$T/designer' ]"
check "repo skill intact" "[ -f '$REPO/skills/designer/SKILL.md' ] && [ -d '$REPO/skills/designer/references' ]"

echo "== foreign symlink to external dir"
mkdir -p "$W/ext/validator"; echo "EXT" > "$W/ext/validator/SKILL.md"
rm -rf "$T/validator"; ln -s "$W/ext/validator" "$T/validator"
run install --target "$T" --skills validator
check "skip exit 1" "[ $rc -eq 1 ]"; check "link untouched" "[ -L '$T/validator' ]"
run install --target "$T" --skills validator --force
check "force exit 0" "[ $rc -eq 0 ]"; check "external dir intact" "grep -q EXT '$W/ext/validator/SKILL.md'"
check "ours installed" "[ -e '$T/validator/.ahf-installed' ]"

echo "== retired skill-creator: our old copy/link is removed, a foreign one is kept"
mkdir -p "$T/skill-creator"; echo old > "$T/skill-creator/SKILL.md"; : > "$T/skill-creator/.ahf-installed"
run install --target "$T" --skills designer
check "managed copy removed" "[ ! -e '$T/skill-creator' ]"
check "says retired" "grep -q 'removed retired skill-creator' <<<\"\$out\""
ln -s "$REPO/skills/skill-creator" "$T/skill-creator"     # dangling link an older --link install left
run install --target "$T" --skills designer
check "dangling managed link removed" "[ ! -L '$T/skill-creator' ]"
mkdir -p "$T/skill-creator"; echo MINE > "$T/skill-creator/SKILL.md"
run install --target "$T" --skills designer
check "foreign skill-creator kept" "grep -q MINE '$T/skill-creator/SKILL.md'"
check "no optional hint when present" "! grep -q 'Optional: Anthropic' <<<\"\$out\""
rm -rf "$T/skill-creator"
run install --target "$T" --skills designer
check "optional hint when absent" "grep -q 'Optional: Anthropic' <<<\"\$out\""

echo "== plugin also installed: warn about double loading + report in status (claude target only)"
mkdir -p "$HOME/.claude/plugins/cache/agent-harness-framework/harness-framework/0.1.0/skills/designer"
run install --target "$HOME/.claude/skills" --skills designer
check "warns about the plugin" "grep -q \"plugin 'harness-framework' is also installed\" <<<\"\$out\""
run install --target "$HOME/.claude/skills/" --skills designer
check "warns with trailing slash" "grep -q \"plugin 'harness-framework' is also installed\" <<<\"\$out\""
run status --target claude
check "status reports plugin" "grep -q \"plugin 'harness-framework' is installed\" <<<\"\$out\""
run install --target "$T" --skills designer
check "no warning for other targets" "! grep -q 'also installed' <<<\"\$out\""
run status --target "$T"
check "status quiet for other targets" "! grep -q \"plugin 'harness-framework' is installed\" <<<\"\$out\""
printf '{"version":2,"plugins":{}}\n' > "$HOME/.claude/plugins/installed_plugins.json"
run install --target claude --skills designer
check "no false positive on stale cache" "! grep -q 'also installed' <<<\"\$out\""
run status --target claude
check "status ignores stale cache" "! grep -q \"plugin 'harness-framework' is installed\" <<<\"\$out\""
printf '{"version":2,"plugins":{"harness-framework@agent-harness-framework":[]}}\n' > "$HOME/.claude/plugins/installed_plugins.json"
run install --target claude --skills designer
check "warns when registered in installed_plugins.json" "grep -q \"plugin 'harness-framework' is also installed\" <<<\"\$out\""
rm -rf "$HOME/.claude"

echo "== uninstall leaves foreign alone"
mkdir -p "$T/mine-enhancer-test"; rm -rf "$T/enhancer"; mkdir -p "$T/enhancer"; echo MINE > "$T/enhancer/SKILL.md"
run uninstall --target "$T" -y
check "foreign enhancer kept" "grep -q MINE '$T/enhancer/SKILL.md'"; check "ours removed" "[ ! -e '$T/designer' ]"

echo "== cannot clear -> abort, no nesting"
if [ "$(id -u)" = 0 ]; then echo "  SKIP  (root can delete read-only dirs)"; else
run install --target "$T" --skills designer
mkdir -p "$T/designer/locked"; touch "$T/designer/locked/f"; chmod 555 "$T/designer/locked"
run install --target "$T" --skills designer
check "exit 1" "[ $rc -eq 1 ]"; check "clear error" "grep -q 'could not clear' <<<\"\$out\""
check "no nested copy" "[ ! -e '$T/designer/designer' ]"
chmod 755 "$T/designer/locked"
fi

echo "== status"; run status --target "$T"
check "status exit 0" "[ $rc -eq 0 ]"; check "foreign flagged" "grep -q 'enhancer.*not managed' <<<\"\$out\""

echo "== foreign symlink to dir with sentinel stays foreign"
ext_sentinel="$W/ext-sentinel"; mkdir -p "$ext_sentinel"
printf 'EXTERNAL\n' > "$ext_sentinel/SKILL.md"; : > "$ext_sentinel/.ahf-installed"
rm -rf "$T/validator"; ln -s "$ext_sentinel" "$T/validator"
run install --target "$T" --skills validator
check "skip exit 1" "[ $rc -eq 1 ]"
check "link kept" "[ -L '$T/validator' ]"
check "external untouched" "grep -q EXTERNAL '$ext_sentinel/SKILL.md'"

echo; echo "RESULT: $pass passed, $fail failed"; [ $fail -eq 0 ]
