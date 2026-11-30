#!/usr/bin/env bash
# install.sh — install / uninstall / inspect Agent Harness Framework skills.
#
# Default action: copy the framework skills into ~/.claude/skills (self-contained;
# the repo can be moved or deleted afterwards and the skills keep working). The
# default set is the four meta-skills plus `prompt-engineering` (a vendored
# advisory skill that meta-skills consult on demand; see
# skills/prompt-engineering/PROVENANCE.md).
#
# Usage:
#   scripts/install.sh install   [--target claude|cursor|gemini|<path>] [--link] [--skills a,b,c] [--force]
#   scripts/install.sh uninstall [--target claude|cursor|gemini|<path>] [--skills a,b,c] [-y]
#   scripts/install.sh status    [--target claude|cursor|gemini|<path>]
#   scripts/install.sh [--help|-h]
#
# Options:
#   --target claude|cursor|gemini|<path>   Where to install. claude=~/.claude/skills (default),
#                                   cursor=~/.cursor/skills, gemini=~/.gemini/skills, or any path.
#   --link                          Symlink skills to this repo instead of copying them.
#                                   Tracks `git pull` live, but the repo must stay in place.
#   --skills a,b,c                  Comma-separated subset. Default: designer,implementer,
#                                   validator,enhancer,prompt-engineering.
#   --force                         (install) Also replace same-named skills this installer did
#                                   not create; each is moved to ~/.ahf-backups/<timestamp>/ first.
#   -y                              Skip confirmation prompts (uninstall). Never implies --force.
#   --help, -h                      Show this help.
#
# Existing skills: install replaces only the copies/links it created itself (the update path).
# A same-named skill from anywhere else is never deleted: it is skipped (exit 1) unless --force.
# Retired skills (skill-creator, no longer shipped): copies/links this installer made earlier are
# removed by install and uninstall; a skill-creator you installed yourself is left alone.
#
# Optional: Anthropic's official skill-creator adds skill evals (trigger + A/B) that validator and
# enhancer use when present. Claude Code: /plugin install example-skills@anthropic-agent-skills
#
# Examples:
#   scripts/install.sh                                   # copy all into ~/.claude/skills
#   scripts/install.sh install --target cursor          # copy all into ~/.cursor/skills
#   scripts/install.sh install --link                   # symlink into ~/.claude/skills
#   scripts/install.sh install --skills validator --force   # replace a foreign one (backed up)
#   scripts/install.sh uninstall -y                     # remove all from ~/.claude/skills
#   scripts/install.sh status                           # show what is installed where
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_SKILLS="designer,implementer,validator,enhancer,prompt-engineering"
# Skills earlier versions installed and this one no longer ships; managed copies are cleaned up.
RETIRED_SKILLS="skill-creator"

# --- helpers ----------------------------------------------------------------

color() { printf '\033[%sm%s\033[0m' "$1" "${2-}"; }
say()  { printf '%s\n' "$*"; }
info() { printf '%s %s\n' "$(color '1;34' '•')" "$*"; }
ok()   { printf '%s %s\n' "$(color '1;32' '✓')" "$*"; }
warn() { printf '%s %s\n' "$(color '1;33' '!')" "$*" >&2; }
die()  { printf '%s %s\n' "$(color '1;31' '✗')" "$*" >&2; exit 1; }

resolve_target() {
  case "$1" in
    claude) printf '%s' "$HOME/.claude/skills" ;;
    cursor) printf '%s' "$HOME/.cursor/skills" ;;
    gemini) printf '%s' "$HOME/.gemini/skills" ;;
    *)      printf '%s' "$1" ;;
  esac
}

# Print "link" if $1/<skill> is a symlink resolving into $REPO/skills,
# "copy" if it is a real dir we manage (marked with our .ahf-installed sentinel),
# "foreign" if something exists that is not ours, "missing" otherwise.
classify() {
  local target="$1" skill="$2" p="$1/$2"
  if [ -L "$p" ]; then
    local real; real="$(cd "$p" 2>/dev/null && pwd -P)" || true
    case "$real" in "$REPO"/skills/*) echo "link"; return ;; esac
    # A link we made whose target was removed from the repo (a retired skill) dangles.
    case "$(readlink "$p")" in "$REPO"/skills/*) echo "link"; return ;; esac
    echo "foreign"; return
  fi
  if [ -d "$p" ] && [ -e "$p/.ahf-installed" ]; then
    echo "copy"; return
  fi
  if [ -e "$p" ] || [ -L "$p" ]; then echo "foreign"; else echo "missing"; fi
}

confirm() {
  [ "${ASSUME_YES:-0}" = 1 ] && return 0
  local reply
  printf '%s [y/N]: ' "$1" >&2
  read -r reply
  case "$reply" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

# Remove retired skills this installer created earlier (never someone else's copy).
retire_skills() {
  local target="$1" skill
  local retired=()
  IFS=',' read -r -a retired <<< "$RETIRED_SKILLS"
  for skill in "${retired[@]}"; do
    case "$(classify "$target" "$skill")" in
      link|copy)
        rm -rf "${target:?}/${skill:?}"
        info "removed retired $skill (no longer shipped; see the README for the official one)"
        ;;
    esac
  done
}

# True when Claude Code already has this framework as the plugin `harness-framework`.
# Prefers installed_plugins.json so stale cache dirs after uninstall do not trigger false positives.
plugin_installed() {
  local reg="$HOME/.claude/plugins/installed_plugins.json" d
  if [ -r "$reg" ]; then
    grep -q '"harness-framework@' "$reg" && return 0 || return 1
  fi
  for d in "$HOME"/.claude/plugins/cache/*/harness-framework/*/skills/designer; do
    [ -d "$d" ] && return 0
  done
  return 1
}

# True when some skill-creator is available: in the target dir, or as a Claude Code plugin skill.
skill_creator_present() {
  local f
  [ -r "$1/skill-creator/SKILL.md" ] && return 0
  for f in "$HOME"/.claude/plugins/cache/*/*/*/skills/skill-creator/SKILL.md; do
    [ -r "$f" ] && return 0
  done
  return 1
}

# --- actions ----------------------------------------------------------------

do_install() {
  local target; target="$(resolve_target "$TARGET")"
  mkdir -p "$target"
  info "Installing into: $target  (method: $METHOD)"

  # Informational only — installing skills does not need Python, but the skills' scripts
  # (harness_lint, scaffold_orchestrator, plan, ...) do. Surface the gap before the user hits it.
  case "$(uname -s)" in
    MINGW*|MSYS*|CYGWIN*)
      warn "Windows shell detected: install.sh works here, but the skills' scripts need Python 3 — use 'python' or 'py -3' (python3 is rarely on PATH on Windows)."
      ;;
  esac
  if ! command -v python3 >/dev/null 2>&1 && ! command -v python >/dev/null 2>&1 && ! command -v py >/dev/null 2>&1; then
    warn "No Python 3 found on PATH: the skills' scripts (lint, scaffold, PLAN.md state) will fail until Python 3 is installed."
  fi

  local skill src dst kind backup backup_root="" rc=0 installed=0
  local skipped=()
  for skill in "${SKILLS[@]}"; do
    src="$REPO/skills/$skill"
    dst="$target/$skill"
    if [ ! -r "$src/SKILL.md" ]; then
      warn "source skill not found, skipping: $skill (looked in $src)"
      rc=1; continue
    fi

    # Never delete what this installer did not create (see "Existing skills" in --help).
    kind="$(classify "$target" "$skill")"
    case "$kind" in
      foreign)
        if [ "$FORCE" != 1 ]; then
          warn "skipped $skill: $dst exists but was not installed by this script (--force backs it up and replaces it)"
          skipped+=("$skill"); rc=1; continue
        fi
        # Back up OUTSIDE the skills dir: a copy left in there would load as a duplicate skill.
        if [ -z "$backup_root" ]; then
          backup_root="$HOME/.ahf-backups/$(date +%Y%m%d-%H%M%S)"
          mkdir -p "$backup_root"
        fi
        backup="$backup_root/$skill"
        mv "$dst" "$backup" || die "could not back up $dst to $backup (nothing replaced)"
        warn "backed up existing $skill → $backup"
        ;;
      link|copy)
        rm -rf "$dst" 2>/dev/null || true
        ;;
    esac
    # A leftover dir would make `cp -R` copy INTO it (nested skill) — stop instead.
    if [ -e "$dst" ] || [ -L "$dst" ]; then
      die "could not clear $dst — remove it manually and re-run"
    fi

    if [ "$METHOD" = link ]; then
      ln -sfn "$src" "$dst"
      ok "linked  $skill"
    else
      cp -R "$src" "$dst"
      : > "$dst/.ahf-installed"   # sentinel so uninstall recognises our copy
      ok "copied  $skill"
    fi
    installed=$((installed + 1))
  done
  retire_skills "$target"
  if [ "${target%/}" = "$HOME/.claude/skills" ] && plugin_installed; then
    warn "The Claude Code plugin 'harness-framework' is also installed: every skill now loads twice"
    warn "  (harness-framework:designer and designer). Keep one: /plugin uninstall harness-framework, or scripts/install.sh uninstall."
  fi
  say ""
  info "Done. $installed skill(s) installed at $target ($METHOD)."
  if ! skill_creator_present "$target"; then
    info "Optional: Anthropic's skill-creator adds skill evals (trigger + A/B) for validator/enhancer."
    say "  Claude Code: /plugin marketplace add anthropics/skills && /plugin install example-skills@anthropic-agent-skills"
  fi
  if [ -n "$backup_root" ]; then
    info "Replaced skills were backed up to: $backup_root"
  fi
  if [ ${#skipped[@]} -gt 0 ]; then
    local list again
    list="$(IFS=,; printf '%s' "${skipped[*]}")"
    again="scripts/install.sh install --target $(printf '%q' "$TARGET") --skills $list --force"
    if [ "$METHOD" = link ]; then again="$again --link"; fi
    warn "${#skipped[@]} skill(s) NOT installed — a same-named skill already exists: $list"
    warn "  Your agent keeps loading those existing skills, not this framework's versions."
    warn "  To replace them (each is backed up first): $again"
  fi
  if [ "$METHOD" = link ]; then
    say "  Note: --link tracks this repo live; keep $REPO in place."
  else
    say "  Update later with: git pull && scripts/install.sh install --target ${TARGET}"
  fi
  return $rc
}

do_uninstall() {
  local target; target="$(resolve_target "$TARGET")"
  info "Target: $target"
  local skill kind to_remove=()
  for skill in "${SKILLS[@]}"; do
    kind="$(classify "$target" "$skill")"
    case "$kind" in
      missing) printf '  %s %s (not present)\n' "$(color '0;90' '-')" "$skill" ;;
      link|copy) to_remove+=("$skill"); printf '  %s %s (%s)\n' "$(color '1;33' '?')" "$skill" "$kind" ;;
      foreign)
        warn "$skill exists at target but is not managed by this installer — leaving it untouched."
        ;;
    esac
  done
  # Retired skills: remove our old copies/links too; never mention them otherwise.
  local retired=()
  IFS=',' read -r -a retired <<< "$RETIRED_SKILLS"
  for skill in "${retired[@]}"; do
    kind="$(classify "$target" "$skill")"
    case "$kind" in
      link|copy) to_remove+=("$skill"); printf '  %s %s (%s, retired)\n' "$(color '1;33' '?')" "$skill" "$kind" ;;
    esac
  done
  if [ ${#to_remove[@]} -eq 0 ]; then
    ok "Nothing to remove."
    return 0
  fi
  say ""
  if ! confirm "Remove the ${#to_remove[@]} skill(s) above from $target?"; then
    info "Aborted (nothing changed)."; return 0
  fi
  for skill in "${to_remove[@]}"; do
    rm -rf "${target:?}/${skill:?}"
    ok "removed $skill"
  done
  say ""
  info "Done. ${#to_remove[@]} skill(s) removed."
}

do_status() {
  local target; target="$(resolve_target "$TARGET")"
  info "Target: $target"
  local skill kind
  for skill in "${SKILLS[@]}"; do
    kind="$(classify "$target" "$skill")"
    case "$kind" in
      link)    printf '  %s %-16s link → %s\n' "$(color '1;32' '✓')" "$skill" "$REPO/skills/$skill" ;;
      copy)    printf '  %s %-16s copy\n'                "$(color '1;32' '✓')" "$skill" ;;
      missing) printf '  %s %-16s not installed\n'       "$(color '0;90' '×')" "$skill" ;;
      foreign) printf '  %s %-16s present but not managed by this installer\n' "$(color '1;33' '!')" "$skill" ;;
    esac
  done
  if [ "${target%/}" = "$HOME/.claude/skills" ] && plugin_installed; then
    info "Claude Code plugin 'harness-framework' is installed (skills load namespaced as harness-framework:<name>)."
  fi
}

# --- arg parsing ------------------------------------------------------------

ACTION="install"
TARGET="claude"
METHOD="copy"
ASSUME_YES=0
FORCE=0
SKILLS=()

# Print the whole comment header (line 2 up to the first non-comment line) — no hard-coded range.
show_help() { awk 'NR > 1 { if (!/^#/) exit; sub(/^# ?/, ""); print }' "${BASH_SOURCE[0]}"; exit 0; }

while [ $# -gt 0 ]; do
  case "$1" in
    install|uninstall|status) ACTION="$1" ;;
    --target) TARGET="${2:?--target needs a value}"; shift ;;
    --link)   METHOD="link" ;;
    --skills) IFS=',' read -r -a SKILLS <<< "${2:?--skills needs a value}"; shift ;;
    --force)  FORCE=1 ;;
    -y|--yes) ASSUME_YES=1 ;;
    -h|--help) show_help ;;
    *) die "unknown option: $1 (try --help)" ;;
  esac
  shift
done

[ ${#SKILLS[@]} -eq 0 ] && IFS=',' read -r -a SKILLS <<< "$DEFAULT_SKILLS"

case "$ACTION" in
  install)   do_install ;;
  uninstall) do_uninstall ;;
  status)    do_status ;;
esac
