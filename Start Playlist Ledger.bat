@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Project dependencies are not installed yet. Follow README.md first.
  pause
  exit /b 1
)
start "Playlist Ledger server (close this window to stop)" /min cmd /k ""%CD%\.venv\Scripts\python.exe" "%CD%\app.py""
timeout /t 2 /nobreak >nul
start "" "http://127.0.0.1:5050/"
