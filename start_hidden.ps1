# Starts the backend (port 8000) and the chat page (port 8501) with no visible windows.
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
$env:PYTHONUTF8 = "1"
$py = Join-Path $root ".venv\Scripts\python.exe"
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force -Path $logs | Out-Null

function Test-Port([int]$port) {
    try { $c = New-Object Net.Sockets.TcpClient; $c.Connect("127.0.0.1", $port); $c.Close(); return $true } catch { return $false }
}
function Start-Hidden([string[]]$arguments, [string]$name) {
    Start-Process -FilePath $py -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logs "$name.log") -RedirectStandardError (Join-Path $logs "$name.err.log")
}

if (-not (Test-Port 8000)) {
    Start-Hidden @("-m", "uvicorn", "backend.main:app", "--host", "127.0.0.1", "--port", "8000") "backend"
}
if (-not (Test-Port 8501)) {
    Start-Hidden @("-m", "streamlit", "run", "ui\app.py", "--server.address", "127.0.0.1", "--server.headless", "true", "--browser.gatherUsageStats", "false") "chat"
}
foreach ($port in 8000, 8501) {
    for ($i = 0; $i -lt 90; $i++) { if (Test-Port $port) { break }; Start-Sleep -Seconds 1 }
}
Start-Process "http://localhost:8501"
