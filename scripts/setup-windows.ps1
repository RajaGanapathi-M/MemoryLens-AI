$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)
Copy-Item -Force .env.example .env
python -m venv .venv
& .\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r backend\requirements.txt
Set-Location frontend
npm install
Set-Location ..
Write-Host "MemoryLens setup complete. Copy API credentials into .env."
