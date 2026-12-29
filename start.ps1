$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (!(Test-Path ".env")) { Copy-Item ".env.example" ".env" }
if (!(Test-Path ".venv\Scripts\python.exe")) { py -3.12 -m venv .venv }
& ".\.venv\Scripts\python.exe" -m pip install -r backend/requirements.txt
if ($LASTEXITCODE -ne 0) { throw "Python package installation failed." }
if (!(Test-Path "frontend\dist\index.html")) {
    Push-Location frontend
    try {
        npm ci
        if ($LASTEXITCODE -ne 0) { throw "npm ci failed." }
        npm run build
        if ($LASTEXITCODE -ne 0) { throw "Frontend build failed." }
    } finally { Pop-Location }
}
Write-Host "Open http://127.0.0.1:8000. Use synthetic documents only."
& ".\.venv\Scripts\python.exe" -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
