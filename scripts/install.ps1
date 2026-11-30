<#
.SYNOPSIS
  install.ps1 - install / uninstall / inspect Agent Harness Framework skills (Windows / PowerShell).

.DESCRIPTION
  Default action: copy the framework skills into $env:USERPROFILE\.claude\skills (self-contained;
  the repo can be moved or deleted afterwards and the skills keep working). The default set is the
  four meta-skills plus `prompt-engineering` (a vendored advisory skill).

  PowerShell mirror of scripts/install.sh. Run on Windows PowerShell 5.1+ or PowerShell 7+.
  Keep this file pure ASCII: 5.1 reads BOM-less files as ANSI, and UTF-8 bytes of
  characters like a check mark or an em dash decode to quote characters that break parsing.
  If scripts are disabled (default ExecutionPolicy), run:
    powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 install

  Existing skills: install replaces only the copies/links it created itself (the update path).
  A same-named skill from anywhere else is never deleted: it is skipped (exit code 1) unless
  -Force, which first moves it to %USERPROFILE%\.ahf-backups\<timestamp>\ and then installs.
  -Yes never implies -Force.

  Retired skills (skill-creator, no longer shipped): copies/links this installer made earlier are
  removed by install and uninstall; a skill-creator you installed yourself is left alone.
  Optional: Anthropic's official skill-creator adds skill evals (trigger + A/B) that validator and
  enhancer use when present. Claude Code: /plugin install example-skills@anthropic-agent-skills

.EXAMPLE
  # copy all into %USERPROFILE%\.claude\skills
  ./scripts/install.ps1 install

.EXAMPLE
  # copy all into %USERPROFILE%\.cursor\skills
  ./scripts/install.ps1 install -Target cursor

.EXAMPLE
  # symlink skills to this repo instead of copying (tracks git pull live; repo must stay in place)
  ./scripts/install.ps1 install -Link
  # NOTE: symlinks on Windows may require Administrator rights or Developer Mode enabled.

.EXAMPLE
  # subset only
  ./scripts/install.ps1 install -Skills designer,validator

.EXAMPLE
  # replace a same-named skill this installer did not create (it is backed up first)
  ./scripts/install.ps1 install -Skills validator -Force

.EXAMPLE
  ./scripts/install.ps1 uninstall -Yes
  ./scripts/install.ps1 status
#>

[CmdletBinding()]
param(
  [Parameter(Position = 0)]
  [ValidateSet('install', 'uninstall', 'status')]
  [string]$Action = 'install',

  # claude = %USERPROFILE%\.claude\skills, cursor = %USERPROFILE%\.cursor\skills,
  # gemini = %USERPROFILE%\.gemini\skills, or any path.
  [string]$Target = 'claude',

  # Symlink skills to this repo instead of copying them.
  [switch]$Link,

  # (install) Also replace same-named skills this installer did not create; each is moved
  # to %USERPROFILE%\.ahf-backups\<timestamp>\ first. Without -Force they are skipped.
  [switch]$Force,

  # Comma-separated subset. Default: designer,implementer,validator,enhancer,prompt-engineering
  [string]$Skills,

  # Skip confirmation prompts (uninstall). Never implies -Force.
  [switch]$Yes
)

$ErrorActionPreference = 'Stop'

$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$DefaultSkills = 'designer,implementer,validator,enhancer,prompt-engineering'
# Skills earlier versions installed and this one no longer ships; managed copies are cleaned up.
$RetiredSkills = @('skill-creator')

# --- helpers ----------------------------------------------------------------

function Write-Info($m) { Write-Host "* $m" }
function Write-Ok($m)   { Write-Host "+ $m" -ForegroundColor Green }
function Write-Warn($m) { Write-Host "! $m" -ForegroundColor Yellow }
function Write-Err($m)  { Write-Host "x $m" -ForegroundColor Red }

function Resolve-TargetPath($t) {
  switch ($t) {
    'claude' { Join-Path $env:USERPROFILE '.claude\skills' }
    'cursor' { Join-Path $env:USERPROFILE '.cursor\skills' }
    'gemini' { Join-Path $env:USERPROFILE '.gemini\skills' }
    default  { $t }
  }
}

# Returns 'link' | 'copy' | 'foreign' | 'missing'
function Get-SkillClass($target, $skill) {
  $p = Join-Path $target $skill
  # Get-Item (not Test-Path) so a dangling link - e.g. to a retired skill - is still seen.
  $item = Get-Item -LiteralPath $p -Force -ErrorAction SilentlyContinue
  if (-not $item) { return 'missing' }
  if ($item.LinkType -eq 'SymbolicLink') {
    # .Target is a string[] on Windows PowerShell 5.1; take the first entry. We create links with
    # an absolute target, so the raw string identifies our links even when the target is gone.
    $raw = [string](@($item.Target)[0])
    $sep = [IO.Path]::DirectorySeparatorChar
    $prefix = "$Repo${sep}skills${sep}"
    if ($raw.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) { return 'link' }
    return 'foreign'
  }
  $sentinel = Join-Path $p '.ahf-installed'
  if ((Test-Path -LiteralPath $p -PathType Container) -and (Test-Path -LiteralPath $sentinel)) {
    return 'copy'
  }
  return 'foreign'
}

# Remove a skill this installer created: a link is deleted as a link (Remove-Item -Recurse on a
# directory symlink can delete the target's files on Windows PowerShell 5.1).
function Remove-ManagedSkill($target, $skill) {
  $p = Join-Path $target $skill
  if ((Get-SkillClass $target $skill) -eq 'link') { (Get-Item -LiteralPath $p -Force).Delete() }
  else { Remove-Item -LiteralPath $p -Recurse -Force }
}

# Retired skills: remove the copies/links this installer created earlier (never anyone else's).
function Remove-RetiredSkills($target) {
  foreach ($skill in $RetiredSkills) {
    if (@('link', 'copy') -contains (Get-SkillClass $target $skill)) {
      Remove-ManagedSkill $target $skill
      Write-Info "removed retired $skill (no longer shipped; see the README for the official one)"
    }
  }
}

# True when Claude Code already has this framework as the plugin `harness-framework`.
# Prefers installed_plugins.json so stale cache dirs after uninstall do not trigger false positives.
function Test-PluginInstalled {
  $reg = Join-Path $env:USERPROFILE '.claude\plugins\installed_plugins.json'
  if (Test-Path -LiteralPath $reg) {
    return [bool](Select-String -LiteralPath $reg -SimpleMatch '"harness-framework@' -Quiet)
  }
  $cache = Join-Path $env:USERPROFILE '.claude\plugins\cache'
  if (-not (Test-Path -LiteralPath $cache)) { return $false }
  $hit = Get-ChildItem -LiteralPath $cache -Directory -ErrorAction SilentlyContinue |
         ForEach-Object { Join-Path $_.FullName 'harness-framework' } |
         Where-Object { Test-Path -LiteralPath $_ } |
         Get-ChildItem -Directory -ErrorAction SilentlyContinue |
         Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'skills\designer') } | Select-Object -First 1
  return [bool]$hit
}

function Test-SkillCreator($target) {
  if (Test-Path -LiteralPath (Join-Path $target 'skill-creator\SKILL.md')) { return $true }
  $cache = Join-Path $env:USERPROFILE '.claude\plugins\cache'
  if (-not (Test-Path -LiteralPath $cache)) { return $false }
  $hit = Get-ChildItem -LiteralPath $cache -Recurse -Filter SKILL.md -ErrorAction SilentlyContinue |
         Where-Object { $_.Directory.Name -eq 'skill-creator' } | Select-Object -First 1
  return [bool]$hit
}

function Confirm-Action($msg) {
  if ($Yes) { return $true }
  $reply = Read-Host "$msg [y/N]"
  return ($reply -match '^(y|yes)$')
}

# --- actions ----------------------------------------------------------------

function Invoke-Install {
  $target = Resolve-TargetPath $Target
  New-Item -ItemType Directory -Path $target -Force | Out-Null
  $method = if ($Link) { 'link' } else { 'copy' }
  Write-Info "Installing into: $target  (method: $method)"

  # Python check (informational). The skills' scripts (lint, scaffold, PLAN.md state) need Python 3.
  # Get-Command with several names instead of '??' (PowerShell 7+ only; this script must parse on 5.1).
  $py = Get-Command python, python3, py -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $py) {
    Write-Warn "No Python 3 found on PATH: the skills' scripts (lint, scaffold, PLAN.md state) will fail until Python 3 is installed."
  }

  $rc = 0
  $installed = 0
  $skipped = @()
  $backupRoot = $null
  foreach ($skill in $SkillList) {
    $src = Join-Path $Repo "skills\$skill"
    $dst = Join-Path $target $skill
    $skillMd = Join-Path $src 'SKILL.md'
    if (-not (Test-Path $skillMd)) {
      Write-Warn "source skill not found, skipping: $skill (looked in $src)"
      $rc = 1; continue
    }

    # Never delete what this installer did not create (see the DESCRIPTION above).
    $kind = Get-SkillClass $target $skill
    if ($kind -eq 'foreign') {
      if (-not $Force) {
        Write-Warn "skipped ${skill}: $dst exists but was not installed by this script (-Force backs it up and replaces it)"
        $skipped += $skill; $rc = 1; continue
      }
      # Back up OUTSIDE the skills dir: a copy left in there would load as a duplicate skill.
      if (-not $backupRoot) {
        $backupRoot = Join-Path $env:USERPROFILE (Join-Path '.ahf-backups' (Get-Date -Format 'yyyyMMdd-HHmmss'))
        New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
      }
      $backup = Join-Path $backupRoot $skill
      Move-Item -LiteralPath $dst -Destination $backup
      Write-Warn "backed up existing $skill -> $backup"
    } elseif ($kind -eq 'link') {
      # Delete only the link. On Windows PowerShell 5.1, Remove-Item -Recurse on a directory
      # symlink can delete the files of its target (this repo's skill).
      (Get-Item -LiteralPath $dst -Force).Delete()
    } elseif ($kind -eq 'copy') {
      Remove-Item -LiteralPath $dst -Recurse -Force
    }
    # A leftover dir would make Copy-Item copy INTO it (nested skill) - stop instead.
    if (Test-Path -LiteralPath $dst) {
      Write-Err "could not clear $dst - remove it manually and re-run"
      exit 1
    }

    if ($Link) {
      try {
        New-Item -ItemType SymbolicLink -Path $dst -Target $src | Out-Null
        Write-Ok "linked  $skill"
      } catch {
        Write-Warn "could not symlink $skill (needs Administrator or Developer Mode). Falling back to copy."
        Copy-Item -Path $src -Destination $dst -Recurse -Force
        New-Item -Path (Join-Path $dst '.ahf-installed') -ItemType File -Force | Out-Null
        Write-Ok "copied  $skill (fallback)"
      }
    } else {
      Copy-Item -Path $src -Destination $dst -Recurse -Force
      New-Item -Path (Join-Path $dst '.ahf-installed') -ItemType File -Force | Out-Null
      Write-Ok "copied  $skill"
    }
    $installed++
  }
  Write-Host ''
  Remove-RetiredSkills $target
  if (($target.TrimEnd('\', '/') -eq (Join-Path $env:USERPROFILE '.claude\skills')) -and (Test-PluginInstalled)) {
    Write-Warn "The Claude Code plugin 'harness-framework' is also installed: every skill now loads twice"
    Write-Warn "  (harness-framework:designer and designer). Keep one: /plugin uninstall harness-framework, or install.ps1 uninstall."
  }
  Write-Info "Done. $installed skill(s) installed at $target ($method)."
  if (-not (Test-SkillCreator $target)) {
    Write-Info "Optional: Anthropic's skill-creator adds skill evals (trigger + A/B) for validator/enhancer."
    Write-Host "  Claude Code: /plugin marketplace add anthropics/skills, then /plugin install example-skills@anthropic-agent-skills"
  }
  if ($backupRoot) { Write-Info "Replaced skills were backed up to: $backupRoot" }
  if ($skipped.Count -gt 0) {
    $list = $skipped -join ','
    $again = "./scripts/install.ps1 install -Target '$Target' -Skills $list -Force"
    if ($Link) { $again += ' -Link' }
    Write-Warn "$($skipped.Count) skill(s) NOT installed - a same-named skill already exists: $list"
    Write-Warn "  Your agent keeps loading those existing skills, not this framework's versions."
    Write-Warn "  To replace them (each is backed up first): $again"
  }
  if ($Link) {
    Write-Host "  Note: -Link tracks this repo live; keep $Repo in place."
  } else {
    Write-Host "  Update later with: git pull; ./scripts/install.ps1 install -Target $Target"
  }
  if ($rc -ne 0) { exit $rc }
}

function Invoke-Uninstall {
  $target = Resolve-TargetPath $Target
  Write-Info "Target: $target"
  $toRemove = @()
  foreach ($skill in $SkillList) {
    $kind = Get-SkillClass $target $skill
    switch ($kind) {
      'missing' { Write-Host "  - $skill (not present)" -ForegroundColor DarkGray }
      'foreign' { Write-Warn "$skill exists at target but is not managed by this installer - leaving it untouched." }
      default   { $toRemove += $skill; Write-Host "  ? $skill ($kind)" -ForegroundColor Yellow }
    }
  }
  # Retired skills: remove our old copies/links too; never mention them otherwise.
  foreach ($skill in $RetiredSkills) {
    $kind = Get-SkillClass $target $skill
    if (@('link', 'copy') -contains $kind) {
      $toRemove += $skill; Write-Host "  ? $skill ($kind, retired)" -ForegroundColor Yellow
    }
  }
  if ($toRemove.Count -eq 0) {
    Write-Ok "Nothing to remove."
    return
  }
  Write-Host ''
  if (-not (Confirm-Action "Remove the $($toRemove.Count) skill(s) above from $target?")) {
    Write-Info "Aborted (nothing changed)."; return
  }
  foreach ($skill in $toRemove) {
    Remove-ManagedSkill $target $skill
    Write-Ok "removed $skill"
  }
  Write-Host ''
  Write-Info "Done. $($toRemove.Count) skill(s) removed."
}

function Invoke-Status {
  $target = Resolve-TargetPath $Target
  Write-Info "Target: $target"
  foreach ($skill in $SkillList) {
    $kind = Get-SkillClass $target $skill
    switch ($kind) {
      'link'    { Write-Ok ("{0,-16} link -> {1}" -f $skill, (Join-Path $Repo "skills\$skill")) }
      'copy'    { Write-Ok ("{0,-16} copy" -f $skill) }
      'missing' { Write-Host ("  x {0,-16} not installed" -f $skill) -ForegroundColor DarkGray }
      'foreign' { Write-Warn ("{0,-16} present but not managed by this installer" -f $skill) }
    }
  }
  if (($target.TrimEnd('\', '/') -eq (Join-Path $env:USERPROFILE '.claude\skills')) -and (Test-PluginInstalled)) {
    Write-Info "Claude Code plugin 'harness-framework' is installed (skills load namespaced as harness-framework:<name>)."
  }
}

# --- run --------------------------------------------------------------------

if ($Skills) {
  $SkillList = $Skills -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ }
} else {
  $SkillList = $DefaultSkills -split ','
}

switch ($Action) {
  'install'   { Invoke-Install }
  'uninstall' { Invoke-Uninstall }
  'status'    { Invoke-Status }
}
