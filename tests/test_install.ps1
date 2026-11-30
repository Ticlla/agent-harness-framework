<#
.SYNOPSIS
  Scenario tests for scripts/install.ps1 (mirror of tests/test_install.sh).

.DESCRIPTION
  Runs install.ps1 as a child process under the given PowerShell (powershell = Windows
  PowerShell 5.1, pwsh = PowerShell 7) against a temp target, with USERPROFILE redirected
  so backups never touch the real profile. Exit 0 = all scenarios pass.
  Keep this file pure ASCII and 5.1-compatible, like install.ps1.

.EXAMPLE
  ./tests/test_install.ps1 -Shell powershell
  ./tests/test_install.ps1 -Shell pwsh
#>
param(
  [ValidateSet('powershell', 'pwsh')]
  [string]$Shell = 'powershell'
)

$ErrorActionPreference = 'Stop'
$Repo = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$Installer = Join-Path $Repo 'scripts\install.ps1'
$W = Join-Path ([IO.Path]::GetTempPath()) ("ahf-test-" + [guid]::NewGuid().ToString('N'))
$T = Join-Path $W 'skills'
$FakeProfile = Join-Path $W 'profile'
New-Item -ItemType Directory -Path $T, $FakeProfile -Force | Out-Null
$RealProfile = $env:USERPROFILE
$env:USERPROFILE = $FakeProfile

$script:pass = 0
$script:fail = 0
function Check($name, [bool]$cond) {
  if ($cond) { Write-Host "  PASS  $name"; $script:pass++ }
  else { Write-Host "  FAIL  $name" -ForegroundColor Red; $script:fail++ }
}
function Run-Installer {
  $script:out = (& $Shell -NoProfile -ExecutionPolicy Bypass -File $Installer @args 2>&1 | Out-String)
  $script:rc = $LASTEXITCODE
}
function Skill($name) { Join-Path $T $name }

try {
  Write-Host "== $Shell $(& $Shell -NoProfile -Command '$PSVersionTable.PSVersion.ToString()')"

  Write-Host '== fresh install'
  Run-Installer install -Target $T
  Check 'exit 0' ($rc -eq 0)
  Check '5 installed' ($out -match 'Done\. 5 skill\(s\) installed')
  Check 'sentinel present' (Test-Path (Join-Path (Skill 'designer') '.ahf-installed'))

  Write-Host '== reinstall over our copies'
  Run-Installer install -Target $T
  Check 'exit 0' ($rc -eq 0)
  Check 'no nesting' (-not (Test-Path (Join-Path (Skill 'designer') 'designer')))

  Write-Host '== foreign real dir (default: skip)'
  Remove-Item (Skill 'prompt-engineering') -Recurse -Force
  New-Item -ItemType Directory -Path (Skill 'prompt-engineering') | Out-Null
  Set-Content -Path (Join-Path (Skill 'prompt-engineering') 'SKILL.md') -Value 'MY OWN'
  Run-Installer install -Target $T
  Check 'exit 1' ($rc -eq 1)
  Check 'foreign content intact' ((Get-Content (Join-Path (Skill 'prompt-engineering') 'SKILL.md')) -eq 'MY OWN')
  Check 'summary names it' ($out -match 'NOT installed.*prompt-engineering')
  Check 'others installed' ($out -match 'Done\. 4 skill\(s\) installed')

  Write-Host '== foreign + -Yes (must still skip)'
  Run-Installer install -Target $T -Yes
  Check 'exit 1' ($rc -eq 1)

  Write-Host '== foreign + -Force (backup, then replace)'
  Run-Installer install -Target $T -Force
  $bk = Get-ChildItem (Join-Path $FakeProfile '.ahf-backups') -Directory -ErrorAction SilentlyContinue |
        ForEach-Object { Join-Path $_.FullName 'prompt-engineering' } | Select-Object -First 1
  Check 'exit 0' ($rc -eq 0)
  Check 'backup has original' ($bk -and ((Get-Content (Join-Path $bk 'SKILL.md')) -eq 'MY OWN'))
  Check 'ours installed' (Test-Path (Join-Path (Skill 'prompt-engineering') '.ahf-installed'))

  Write-Host '== copy -> link -> copy (repo must survive)'
  Run-Installer install -Target $T -Link
  Check 'link exit 0' ($rc -eq 0)
  Check 'is symlink' ((Get-Item (Skill 'designer') -Force).LinkType -eq 'SymbolicLink')
  Run-Installer install -Target $T
  Check 'copy exit 0' ($rc -eq 0)
  Check 'link replaced by dir' (-not (Get-Item (Skill 'designer') -Force).LinkType)
  Check 'repo skill intact' (Test-Path (Join-Path $Repo 'skills\designer\references'))

  Write-Host '== uninstall of a link deletes only the link'
  Run-Installer install -Target $T -Link -Skills designer
  Run-Installer uninstall -Target $T -Skills designer -Yes
  Check 'link gone' (-not (Test-Path (Skill 'designer')))
  Check 'repo skill intact' (Test-Path (Join-Path $Repo 'skills\designer\SKILL.md'))

  Write-Host '== retired skill-creator: our old copy is removed, a foreign one is kept'
  $sc = Skill 'skill-creator'
  New-Item -ItemType Directory -Path $sc -Force | Out-Null
  Set-Content -Path (Join-Path $sc 'SKILL.md') -Value 'old'
  New-Item -Path (Join-Path $sc '.ahf-installed') -ItemType File -Force | Out-Null
  Run-Installer install -Target $T -Skills designer
  Check 'managed copy removed' (-not (Test-Path $sc))
  Check 'says retired' ($out -match 'removed retired skill-creator')
  New-Item -ItemType Directory -Path $sc -Force | Out-Null
  Set-Content -Path (Join-Path $sc 'SKILL.md') -Value 'MINE'
  Run-Installer install -Target $T -Skills designer
  Check 'foreign skill-creator kept' ((Get-Content (Join-Path $sc 'SKILL.md')) -eq 'MINE')
  Check 'no optional hint when present' (-not ($out -match 'Optional: Anthropic'))
  Remove-Item $sc -Recurse -Force
  Run-Installer install -Target $T -Skills designer
  Check 'optional hint when absent' ($out -match 'Optional: Anthropic')

  Write-Host '== plugin also installed: warn about double loading + report in status (claude target only)'
  $pluginSkill = Join-Path $FakeProfile '.claude\plugins\cache\agent-harness-framework\harness-framework\0.1.0\skills\designer'
  New-Item -ItemType Directory -Path $pluginSkill -Force | Out-Null
  Run-Installer install -Target claude -Skills designer
  Check 'warns about the plugin' ($out -match "plugin 'harness-framework' is also installed")
  $claudeTrailing = (Join-Path $FakeProfile '.claude\skills') + '\'
  Run-Installer install -Target $claudeTrailing -Skills designer
  Check 'warns with trailing slash' ($out -match "plugin 'harness-framework' is also installed")
  Run-Installer status -Target claude
  Check 'status reports plugin' ($out -match "plugin 'harness-framework' is installed")
  Run-Installer install -Target $T -Skills designer
  Check 'no warning for other targets' (-not ($out -match 'also installed'))
  Run-Installer status -Target $T
  Check 'status quiet for other targets' (-not ($out -match "plugin 'harness-framework' is installed"))
  $regFile = Join-Path $FakeProfile '.claude\plugins\installed_plugins.json'
  Set-Content -Path $regFile -Value '{"version":2,"plugins":{}}'
  Run-Installer install -Target claude -Skills designer
  Check 'no false positive on stale cache' (-not ($out -match 'also installed'))
  Run-Installer status -Target claude
  Check 'status ignores stale cache' (-not ($out -match "plugin 'harness-framework' is installed"))
  Set-Content -Path $regFile -Value '{"version":2,"plugins":{"harness-framework@agent-harness-framework":[]}}'
  Run-Installer install -Target claude -Skills designer
  Check 'warns when registered in installed_plugins.json' ($out -match "plugin 'harness-framework' is also installed")
  Remove-Item (Join-Path $FakeProfile '.claude') -Recurse -Force

  Write-Host '== uninstall leaves foreign alone'
  Run-Installer install -Target $T
  Remove-Item (Skill 'enhancer') -Recurse -Force
  New-Item -ItemType Directory -Path (Skill 'enhancer') | Out-Null
  Set-Content -Path (Join-Path (Skill 'enhancer') 'SKILL.md') -Value 'MINE'
  Run-Installer uninstall -Target $T -Yes
  Check 'foreign enhancer kept' ((Get-Content (Join-Path (Skill 'enhancer') 'SKILL.md')) -eq 'MINE')
  Check 'ours removed' (-not (Test-Path (Skill 'designer')))

  Write-Host '== status'
  Run-Installer status -Target $T
  Check 'status exit 0' ($rc -eq 0)
  Check 'foreign flagged' ($out -match 'enhancer\s+present but not managed')

  Write-Host '== foreign symlink to dir with sentinel stays foreign'
  $extSentinel = Join-Path $W 'ext-sentinel'
  New-Item -ItemType Directory -Path $extSentinel | Out-Null
  Set-Content -Path (Join-Path $extSentinel 'SKILL.md') -Value 'EXTERNAL'
  New-Item -ItemType File -Path (Join-Path $extSentinel '.ahf-installed') | Out-Null
  $valPath = Skill 'validator'
  if (Test-Path -LiteralPath $valPath) { Remove-Item -LiteralPath $valPath -Recurse -Force }
  try {
    New-Item -ItemType SymbolicLink -Path $valPath -Target $extSentinel | Out-Null
    Run-Installer install -Target $T -Skills validator
    Check 'sentinel symlink skip exit 1' ($rc -eq 1)
    Check 'sentinel symlink untouched' ((Get-Item -LiteralPath $valPath -Force).LinkType -eq 'SymbolicLink')
    Check 'external sentinel dir intact' ((Get-Content (Join-Path $extSentinel 'SKILL.md')) -eq 'EXTERNAL')
  }
  catch {
    Write-Host "  SKIP  symlinks unavailable ($($_.Exception.Message))"
  }
}
finally {
  $env:USERPROFILE = $RealProfile
  Remove-Item $W -Recurse -Force -ErrorAction SilentlyContinue
}

Write-Host ''
Write-Host "RESULT: $script:pass passed, $script:fail failed"
# Always exit explicitly: GitHub Actions ends a PowerShell step with `exit $LASTEXITCODE`, and the
# last installer run may have exited 1 on purpose (a skipped foreign skill), failing a green run.
if ($script:fail -ne 0) { exit 1 }
exit 0
