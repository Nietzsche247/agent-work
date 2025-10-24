#requires -Version 7.0
<#
  Updates the <!-- BEGIN:SNAPSHOTS --> ... <!-- END:SNAPSHOTS --> block in .ops_context.md
  Collects: PSVersionTable, Modules, ExecutionPolicy, IPv4 addrs, DNS sanity, WinRM config, Proxy, SSH/Git quickfacts
  Redacts obvious secrets by pattern. Writes UTF-8 (no BOM). Idempotent.
#>
[CmdletBinding()]
param(
  [Parameter(Position=0)]
  [string]$Path = ".\.ops_context.md"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

function Get-Text {
  param([scriptblock]$Block)
  try { & $Block | Out-String } catch { $_.Exception.Message }
}

function Cmd {
  param([string]$Command)
  try { (& cmd.exe /c $Command 2>&1) -join [Environment]::NewLine } catch { $_.Exception.Message }
}

function Redact {
  param([string]$s)
  if (-not $s) { return $s }
  $patterns = @(
    '(?i)(api[_-]?key|secret|token|password|pwd|connection[_-]?string|private[_-]?key)[=:]\s*([^\s"''\\]{6,})',
    '(?i)\b[A-Za-z0-9]{24,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{15,}' # JWT-ish
  )
  foreach ($p in $patterns) {
    $s = [regex]::Replace($s, $p, { param($m) "$($m.Groups[1].Value)=***" })
  }
  return $s
}

# Collect
$psv      = Get-Text { $PSVersionTable | Format-List * }
$modules  = Get-Text { Get-Module -ListAvailable | Sort-Object Name | Select-Object Name,Version | Format-Table -AutoSize }
$execPol  = Get-Text { Get-ExecutionPolicy -List | Format-Table Scope,ExecutionPolicy }
$net4     = Get-Text { Get-NetIPAddress | Where-Object AddressFamily -eq IPv4 | Select-Object InterfaceAlias,IPAddress | Format-Table -AutoSize }
$dnsSan   = Get-Text { Resolve-DnsName machine.tail2ccb03.ts.net -ErrorAction Stop | Format-Table -AutoSize }
$winrm1   = Cmd 'winrm enumerate winrm/config/listener'
$winrm2   = Cmd 'winrm get winrm/config'
$proxy    = Cmd 'netsh winhttp show proxy'
$sshV     = (Cmd 'ssh -V')
$gitRem   = (Cmd 'git config --get remote.origin.url')
$gitBr    = (Cmd 'git rev-parse --abbrev-ref HEAD')
$gitStat  = (Cmd 'git status --porcelain=v1')

# Build snapshot block
$now = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
$sb  = New-Object System.Text.StringBuilder

$null = $sb.AppendLine('<!-- BEGIN:SNAPSHOTS -->')
$null = $sb.AppendLine("Last-Updated (UTC): $now")
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### PSVersionTable')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($psv.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### Modules')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($modules.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### ExecutionPolicy')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($execPol.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### Network (IPv4)')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($net4.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### DNS resolution sanity')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($dnsSan.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### WinRM (listeners & config)')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($winrm1.TrimEnd()))
$null = $sb.AppendLine()
$null = $sb.AppendLine(($winrm2.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### Proxy (WinHTTP)')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(($proxy.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine()

$null = $sb.AppendLine('#### SSH / Git quickfacts')
$null = $sb.AppendLine('```')
$null = $sb.AppendLine(("ssh: " + $sshV).TrimEnd())
$null = $sb.AppendLine(("git remote: " + $gitRem).TrimEnd())
$null = $sb.AppendLine(("git branch: " + $gitBr).TrimEnd())
$null = $sb.AppendLine('git status:')
$null = $sb.AppendLine(($gitStat.TrimEnd()))
$null = $sb.AppendLine('```')
$null = $sb.AppendLine('<!-- END:SNAPSHOTS -->')

# Read, replace, write
if (-not (Test-Path -LiteralPath $Path)) { throw "File not found: $Path" }
$md = Get-Content -LiteralPath $Path -Raw -Encoding UTF8
$block = Redact ($sb.ToString())
$begin = '<!-- BEGIN:SNAPSHOTS -->'
$end   = '<!-- END:SNAPSHOTS -->'

if ($md -match [regex]::Escape($begin) -and $md -match [regex]::Escape($end)) {
  $md = [regex]::Replace($md, '(?s)<!-- BEGIN:SNAPSHOTS -->.*?<!-- END:SNAPSHOTS -->', [System.Text.RegularExpressions.MatchEvaluator]{ param($m) $block })
} else {
  # Append block right after "### Snapshots (auto-generated)" if present, else at end
  $snapHdr = '### Snapshots (auto-generated)'
  if ($md -match [regex]::Escape($snapHdr)) {
    $md = $md -replace [regex]::Escape($snapHdr), ($snapHdr + [Environment]::NewLine + [Environment]::NewLine + $block)
  } else {
    $md = $md + [Environment]::NewLine + [Environment]::NewLine + $block
  }
}
Set-Content -LiteralPath $Path -Value $md -Encoding UTF8
Write-Host "Updated snapshots in $Path at $now"
