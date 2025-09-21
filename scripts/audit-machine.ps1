[CmdletBinding()]
param(
  [string]$RepoRoot = $null,
  [string]$N8nPath  = "C:\srv\projects\n8n",
  [int]$MaxMapLines = 800
)

try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch {}

function Safe-Run { param([scriptblock]$Block) try { & $Block 2>&1 | Out-String } catch { $_ | Out-String } }
function Bytes-ToGiB { param([nullable[long]]$Bytes) if ($null -eq $Bytes) { return $null } [Math]::Round(($Bytes/1GB), 2) }
function Head { param([string]$Text, [int]$Lines = 80)
  if ([string]::IsNullOrEmpty($Text)) { return '' }
  $arr = $Text -split "`r?`n"
  if ($arr.Count -le $Lines) { return ($arr -join "`r`n") }
  ($arr[0..($Lines-1)] -join "`r`n") + "`r`n... (truncated $($arr.Count - $Lines) more lines)"
}
function Find-GitRoot { param([string]$StartDir)
  try {
    $dir = Get-Item -LiteralPath $StartDir -EA Stop
    while ($dir -and -not (Test-Path (Join-Path $dir.FullName '.git'))) { $dir = $dir.Parent }
    return $dir?.FullName
  } catch { return $null }
}
function Get-AsciiTree { param([string]$Path, [int]$MaxLines = 800)
  if (-not (Test-Path -LiteralPath $Path)) { return "Path not found: $Path" }
  $raw = Safe-Run { cmd.exe /c ('tree /F /A "{0}"' -f $Path) }
  $lines = $raw -split "`r?`n"
  if ($lines.Count -gt $MaxLines) {
    $head = $lines[0..($MaxLines-1)] -join "`r`n"
    $rest = $lines.Count - $MaxLines
    return ($head + "`r`n... (truncated $rest more lines)")
  }
  return $raw
}

$here = $PSCommandPath; if (-not $here) { $here = $MyInvocation.MyCommand.Path }
$startDir = if ($here) { Split-Path -Parent $here } else { (Get-Location).Path }
if (-not $RepoRoot) { $RepoRoot = Find-GitRoot $startDir }
if (-not $RepoRoot) {
  $cand = Join-Path $env:USERPROFILE 'North_Star_Projects\agent-work'
  if (Test-Path (Join-Path $cand '.git')) { $RepoRoot = $cand }
}

$MachineName = $env:COMPUTERNAME
$IsoStamp    = Get-Date -Format 'yyyy-MM-dd_HHmmss'
$NowStamp    = Get-Date -Format 'yyyy-MM-dd HH:mm:ss zzz'

$OutRoot = if ($RepoRoot) { Join-Path $RepoRoot 'docs\_machine_docs' } else { Join-Path $env:USERPROFILE 'Documents\_machine_docs' }
$OutDir  = Join-Path $OutRoot $MachineName
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

# Facts
$os   = Get-CimInstance Win32_OperatingSystem  -EA SilentlyContinue
$cs   = Get-CimInstance Win32_ComputerSystem   -EA SilentlyContinue
$cpu  = (Get-CimInstance Win32_Processor -EA SilentlyContinue | Select-Object -First 1)
$mem  = Get-CimInstance Win32_PhysicalMemory   -EA SilentlyContinue
$gpu  = Get-CimInstance Win32_VideoController  -EA SilentlyContinue
$disk = Get-CimInstance Win32_LogicalDisk -Filter "DriveType=3" -EA SilentlyContinue

$ramTotalGiB = Bytes-ToGiB ( ($mem | Measure-Object -Property Capacity -Sum).Sum )
$ramSpeed    = (($mem | Select-Object -ExpandProperty Speed -EA SilentlyContinue | Select-Object -First 3) -join ', ')

# WSL
$wslStatus  = Safe-Run { wsl.exe --status }
$wslVersion = Safe-Run { wsl.exe --version }
$wslList    = Safe-Run { wsl.exe -l -v }

# Docker
$dockerFound = [bool](Get-Command docker -EA SilentlyContinue)
$dockerDir   = Join-Path $OutDir 'docker'
New-Item -ItemType Directory -Force -Path $dockerDir | Out-Null
if ($dockerFound) {
  $dockerVer   = Safe-Run { docker version }
  $dockerInfo  = Safe-Run { docker info }
  $dockerComp  = Safe-Run { docker compose version }
  $dockerPs    = Safe-Run { docker ps -a --no-trunc }
  $dockerImgs  = Safe-Run { docker images --digests }
  $dockerVols  = Safe-Run { docker volume ls }
  $dockerNets  = Safe-Run { docker network ls }
  $dockerCtx   = Safe-Run { docker context ls }
  $dockerBldx  = Safe-Run { docker buildx ls }

  $dockerVer  | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-version.txt')
  $dockerInfo | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-info.txt')
  $dockerComp | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-compose-version.txt')
  $dockerPs   | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-ps-a.txt')
  $dockerImgs | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-images.txt')
  $dockerVols | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-volumes.txt')
  $dockerNets | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-networks.txt')
  $dockerCtx  | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-contexts.txt')
  $dockerBldx | Out-File -Encoding utf8 (Join-Path $dockerDir 'docker-buildx.txt')

  $settingsJsonPath = Join-Path $env:APPDATA 'Docker\settings.json'
  if (Test-Path $settingsJsonPath) {
    Get-Content -Raw $settingsJsonPath | Out-File -Encoding utf8 (Join-Path $dockerDir 'settings.json')
  }
} else {
  $dockerVer = $dockerInfo = $dockerComp = $dockerPs = $dockerImgs = $dockerVols = $dockerNets = $dockerCtx = $dockerBldx = "docker CLI not found"
}

# Optional tools
$tailscale = if (Get-Command tailscale -EA SilentlyContinue) { Safe-Run { tailscale status } } else { "tailscale not found" }

# xAI reachability
$token = if ($env:XAI_API_KEY) { $env:XAI_API_KEY } elseif ($env:OPENAI_API_KEY) { $env:OPENAI_API_KEY } else { $null }
if ($token) {
  $fmt = "%{http_code}`n"
  $http = Safe-Run { & curl.exe -s -o NUL -w $fmt -H ("Authorization: Bearer " + $using:token) 'https://api.x.ai/v1/models' }
  $xaiReach = "xAI /models HTTP status: " + ($http.Trim())
} else { $xaiReach = "No XAI/OPENAI API key detected in env." }

# Aider in WSL
$aiderInfo = Safe-Run { & wsl.exe bash -lc 'test -x ~/aider-venv/bin/aider && ~/aider-venv/bin/aider --version 2>&1 || echo aider-not-found' }

# Maps
$mapsDir = Join-Path $OutDir 'maps'
New-Item -ItemType Directory -Force -Path $mapsDir | Out-Null
if (-not $RepoRoot) { $RepoRoot = Find-GitRoot ((Get-Location).Path) }

$repoTree = if ($RepoRoot) { Get-AsciiTree -Path $RepoRoot -MaxLines $MaxMapLines } else { "Repo root not found." }
$repoTree | Out-File -Encoding utf8 (Join-Path $mapsDir 'repo-tree.txt')

if ([string]::IsNullOrWhiteSpace($N8nPath)) { $n8nTree = "N8nPath not set." }
elseif (-not (Test-Path -LiteralPath $N8nPath)) { $n8nTree = "Path not found: $N8nPath" }
else { $n8nTree = Get-AsciiTree -Path $N8nPath -MaxLines $MaxMapLines }
$n8nTree | Out-File -Encoding utf8 (Join-Path $mapsDir 'n8n-tree.txt')

# Markdown
$gpuLines = @(); foreach ($g in $gpu) { $gpuLines += ("- {0}  {1} GB VRAM" -f $g.Name, (Bytes-ToGiB $g.AdapterRAM)) }
$gpuBlock = if ($gpuLines) { $gpuLines -join "`r`n" } else { "No GPUs reported" }
$diskLines = @(); foreach ($d in $disk) { $diskLines += ("- {0}  Total: {1} GB | Free: {2} GB" -f $d.DeviceID, (Bytes-ToGiB $d.Size), (Bytes-ToGiB $d.FreeSpace)) }
$diskBlock = if ($diskLines) { $diskLines -join "`r`n" } else { "No fixed disks found" }

$mdPath = Join-Path $OutDir 'Audit_Report.md'
$md = @"
# Audit Report — $MachineName
_Last updated: $NowStamp_

**Output folder:** `$OutDir`
**Repo root:** `$($RepoRoot ?? 'not detected')`
**Docker present:** **$dockerFound**
**WSL present:** **$([bool]$wslList)**
**xAI reachability:** $xaiReach

## 1) System & Hardware
- **OS:** $($os.Caption) (version $($os.Version), build $($os.BuildNumber))
- **CPU:** $($cpu.Name) — logical: $($cs.NumberOfLogicalProcessors)
- **Installed RAM:** $ramTotalGiB GB (module speed sample: $ramSpeed MT/s)
- **GPUs:**
$gpuBlock

### Storage (fixed disks)
$diskBlock

### Time zone
- $((Get-TimeZone).Id)

## 2) WSL
### \`wsl --status\`
$wslStatus

### \`wsl --version\`
$wslVersion

### \`wsl -l -v\`
$wslList

## 3) Docker
### \`docker version\`
$dockerVer

### \`docker info\`
$(Head $dockerInfo 80)

> Full raw snapshots saved under: \`docs/_machine_docs/$MachineName/docker/\`  
> (\`docker-ps-a.txt\`, \`docker-images.txt\`, \`docker-volumes.txt\`, \`docker-networks.txt\`, \`docker-contexts.txt\`, \`docker-buildx.txt\`, \`docker-version.txt\`, \`docker-info.txt\`, \`docker-compose-version.txt\`, and \`settings.json\` if present)

## 4) Optional tools
- **tailscale status:**  
$tailscale
- **Aider in WSL:**  
$aiderInfo

## 5) Maps (current layout)
- **Repo tree:**  \`docs/_machine_docs/$MachineName/maps/repo-tree.txt\`
- **n8n tree:**   \`docs/_machine_docs/$MachineName/maps/n8n-tree.txt\`

> Both are ASCII trees truncated to $MaxMapLines lines for readability.

---

*Generated by* \`scripts/audit-machine.ps1\` *on* $NowStamp.
"@
$md | Out-File -Encoding utf8 -LiteralPath $mdPath

# facts.json
$facts = [ordered]@{
  machine   = $MachineName
  timestamp = $IsoStamp
  repoRoot  = $RepoRoot
  outDir    = $OutDir
  os        = @{ caption = $os.Caption; version = $os.Version; build = $os.BuildNumber; timezone = (Get-TimeZone).Id }
  cpu       = @{ name = $cpu.Name; logical = $cs.NumberOfLogicalProcessors }
  ram       = @{ ramGiB = $ramTotalGiB; speedMTs = $ramSpeed }
  gpus      = @($gpu | ForEach-Object { @{ name = $_.Name; vramGiB = (Bytes-ToGiB $_.AdapterRAM) } })
  disks     = @($disk | ForEach-Object { @{ id = $_.DeviceID; totalGiB = (Bytes-ToGiB $_.Size); freeGiB = (Bytes-ToGiB $_.FreeSpace) } })
  wsl       = @{ status = $wslStatus; version = $wslVersion; list = $wslList }
  docker    = @{ present = $dockerFound; version = $dockerVer; compose = $dockerComp; info = $dockerInfo }
  tailscale = $tailscale
  xaiReach  = $xaiReach
  aiderWSL  = $aiderInfo
}
($facts | ConvertTo-Json -Depth 6) | Out-File -Encoding utf8 (Join-Path $OutDir 'facts.json')

Write-Host ""
Write-Host "Audit complete."
Write-Host "  Report : $mdPath"
Write-Host "  Facts  : $(Join-Path $OutDir 'facts.json')"
Write-Host "  Docker : $dockerDir"
Write-Host "  Maps   : $mapsDir"
