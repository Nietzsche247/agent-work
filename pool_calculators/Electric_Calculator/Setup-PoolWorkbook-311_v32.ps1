
# Setup-PoolWorkbook-311_v32.ps1
# Creates a Python 3.11 venv, installs deps (including pdfium), and runs v3_2 with optional --pages.

$ErrorActionPreference = "Stop"

$root  = "C:\North_Star_Projects\repos\agent-work\pool_calculators\Electric_Calculator"
$pySrc = Join-Path $root "build_pool_workbook_v3_2.py"
$pdf   = Join-Path $root "Pentair 2024-2025 Complete Workbook.pdf"
$xlsx  = Join-Path $root "Omni_Pentair_AZ_Shotcrete_Master.xlsx"
$venv  = Join-Path $root ".venv311"
$pybin = Join-Path $venv "Scripts\python.exe"

Write-Host "Creating folder: $root"
New-Item -ItemType Directory -Force -Path $root | Out-Null

# Ensure Python 3.11 (via winget if needed)
$py311 = $null
try { $py311 = (& py -3.11 -c "import sys;print(sys.version)") } catch {}
if (-not $py311) {
  Write-Host "Installing Python 3.11 via winget..."
  winget install -e --id Python.Python.3.11 -s winget -h
}

# Create venv
Write-Host "Creating venv: $venv"
& py -3.11 -m venv "$venv"

# Deps
& $pybin -m pip install --upgrade pip
& $pybin -m pip install "pandas==2.2.2" "numpy==1.26.4" "XlsxWriter==3.2.0" "pdfplumber==0.11.4" "pypdfium2==4.30.0"

# Optional: Tabula (needs Java). Install only if desired.
# & $pybin -m pip install "tabula-py==2.9.0"
# winget install --id EclipseAdoptium.Temurin.17.JRE -e   # if you want Java later

if (-not (Test-Path $pdf)) {
  Write-Warning "Pentair PDF not found at: $pdf"
  Write-Warning "Copy the file and rerun."
  exit 1
}

# Run (all pages). To target, append: --pages "210-236"
& $pybin "$pySrc" --pdf_path "$pdf" --out_xlsx "$xlsx" --pages all

if (Test-Path $xlsx) {
  Write-Host "Opening $xlsx"
  Start-Process $xlsx
} else {
  Write-Warning "Workbook not created. See any errors above."
}
