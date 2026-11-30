<#
.SYNOPSIS
  install.ps1 - install / uninstall / inspect Agent Harness Framework skills (Windows / PowerShell).

.DESCRIPTION
  Default action: copy the framework skills into $env:USERPROFILE\.claude\skills (self-contained;
  the repo can be moved or deleted afterwards and the skills keep working). The default set is the
  five meta-skills plus `prompt-engineering` (a vendored advisory skill).

  PowerShell mirror of scripts/install.sh. Run on Windows PowerShell 5.1+ or PowerShell 7+.
  Keep this file pure ASCII: 5.1 reads BOM-less files as ANSI, and UTF-8 bytes of
  characters like a check mark or an em dash decode to quote characters that break parsing.
  If scripts are disabled (default ExecutionPolicy), run:
    powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1 install

  Existing skills: install replaces only the copies/links it created itself (the update path).
  A same-named skill from anywhere else is never deleted: it is skipped (exit code 1) unless
  -Force, which first moves it to %USERPROFILE%\.ahf-backups\<timestamp>\ and then installs.
  -Yes never implies -Force.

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
  ./scripts/install.ps1 install -Skills skill-creator -Force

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

  # Comma-separated subset. Default: designer,implementer,validator,enhancer,skill-creator,prompt-engineering
  [string]$Skills,

  # Skip confirmation prompts (uninstall). Never implies -Force.
  [switch]$Yes
)

$ErrorActionPreference = 'Stop'

$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$DefaultSkills = 'designer,implementer,validator,enhancer,skill-creator,prompt-engineering'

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
  if (Test-Path $p) {
    $item = Get-Item $p -Force
    if ($item.LinkType -eq 'SymbolicLink') {
      # .Target is a string[] on Windows PowerShell 5.1; take the first entry.
      $real = (Resolve-Path @($item.Target)[0] -ErrorAction SilentlyContinue).Path
      if ($real -and ($real -eq $Repo -or $real.StartsWith("$Repo$([IO.Path]::DirectorySeparatorChar)"))) {
        return 'link'
      }
    }
    $sentinel = Join-Path $p '.ahf-installed'
    if ((Test-Path $p -PathType Container) -and (Test-Path $sentinel)) {
      return 'copy'
    }
    return 'foreign'
  }
  return 'missing'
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

  # Python check (informational). skill-creator scripts (init/package/quick_validate) need Python 3.
  # Get-Command with several names instead of '??' (PowerShell 7+ only; this script must parse on 5.1).
  $py = Get-Command python, python3, py -ErrorAction SilentlyContinue | Select-Object -First 1
  if (-not $py) {
    Write-Warn "No Python 3 found on PATH: skill-creator init/package/validate scripts will fail until Python 3 is installed."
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
  Write-Info "Done. $installed skill(s) installed at $target ($method)."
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
  if ($toRemove.Count -eq 0) {
    Write-Ok "Nothing to remove."
    return
  }
  Write-Host ''
  if (-not (Confirm-Action "Remove the $($toRemove.Count) skill(s) above from $target?")) {
    Write-Info "Aborted (nothing changed)."; return
  }
  foreach ($skill in $toRemove) {
    $p = Join-Path $target $skill
    # Links: delete the link only (Remove-Item -Recurse can empty the target on 5.1).
    if ((Get-SkillClass $target $skill) -eq 'link') { (Get-Item -LiteralPath $p -Force).Delete() }
    else { Remove-Item -LiteralPath $p -Recurse -Force }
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
