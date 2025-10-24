#requires -Version 7.0
<#
  Robust pre-commit:
    - Secret pattern guard on staged files (.ps1, .psm1, .psd1, .env, .json, .yml)
    - PSScriptAnalyzer on staged PowerShell files (Error severity blocks commit)
    - Pester v5 in CI mode ONLY if tests exist
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

function StagedFiles {
  (git diff --cached --name-only --diff-filter=ACMRT) -split "`n" |
    Where-Object { $_ -and (Test-Path -LiteralPath $_) } |
    ForEach-Object { [string]$_ }
}

$files = @(StagedFiles)
if (-not $files -or $files.Count -eq 0) { exit 0 }

$psFiles   = @($files | Where-Object { $_ -match '\.ps(m|d)?1$' } | ForEach-Object { [string]$_ })
$scanFiles = @($files | Where-Object { $_ -match '\.(ps1|psm1|psd1|env|ya?ml|json)$' } | ForEach-Object { [string]$_ })

Write-Host "[pre-commit] scanning $($scanFiles.Count) files"

# 1) Secret guard (best-effort)
$secretPattern = '(?i)(api[_-]?key|secret|token|password|pwd|connection[_-]?string|private[_-]?key)\s*[:=]\s*["''][A-Za-z0-9/\+=._-]{12,}["'']|(?i)(api[_-]?key|secret|token|password|pwd|connection[_-]?string|private[_-]?key)\s*[:=]\s*[A-Za-z0-9/\+=._-]{12,}'
$hits = New-Object System.Collections.Generic.List[object]
foreach ($f in $scanFiles) {
  try {
    $text = Get-Content -LiteralPath $f -Raw -ErrorAction Stop
  } catch {
    continue
  }
  $lineNum = 0
  foreach ($line in ($text -split "`r?`n")) {
    $lineNum++
    if ($line -match $secretPattern) {
      $hits.Add([pscustomobject]@{ File=$f; Line=$lineNum; Preview=$line.Trim() })
    }
  }
}
if ($hits.Count -gt 0) {
  $table = $hits | Format-Table -AutoSize | Out-String
  Write-Error "Potential secret(s) detected in staged content:`n$table"
  Write-Host "Refusing to commit. Scrub or move to SecretManagement vault."
  exit 1
}

# 2) PSScriptAnalyzer on staged PS files (file-by-file to avoid Path binding issues)
if ($psFiles -and $psFiles.Count -gt 0) {
  if (-not (Get-Module -ListAvailable -Name PSScriptAnalyzer)) {
    Write-Error "PSScriptAnalyzer not installed. Install-Module PSScriptAnalyzer -Scope CurrentUser"
    exit 1
  }
  $issues = @()
  foreach ($pf in $psFiles) {
    $issues += Invoke-ScriptAnalyzer -Path ([string]$pf) -Severity Error,Warning -ErrorAction Continue
  }
  $errors = $issues | Where-Object { $_.Severity -eq 'Error' }
  if ($errors) {
    $out = ($issues | Sort-Object Severity, RuleName | Format-Table RuleName, Severity, ScriptName, Line, Message -AutoSize | Out-String)
    Write-Error "PSScriptAnalyzer found issues:`n$out"
    exit 1
  }
  Write-Host "[pre-commit] PSScriptAnalyzer: clean"
}

# 3) Pester (only if tests exist)
$testFiles = Get-ChildItem -Path . -Recurse -Filter *.Tests.ps1 -File -ErrorAction SilentlyContinue
if ($testFiles) {
  try { Import-Module Pester -MinimumVersion 5.0 -ErrorAction Stop | Out-Null } catch {}
  if (Get-Module -ListAvailable -Name Pester) {
    try {
      Invoke-Pester -CI | Out-Null
      Write-Host "[pre-commit] Pester: green"
    } catch {
      Write-Error "Pester tests failed."
      exit 1
    }
  } else {
    Write-Host "[pre-commit] Pester not installed — skipping tests"
  }
} else {
  Write-Host "[pre-commit] No *.Tests.ps1 files found — skipping Pester"
}

exit 0
