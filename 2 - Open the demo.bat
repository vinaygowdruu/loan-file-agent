@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist logs mkdir logs
if not exist .venv\Scripts\python.exe (
  echo Run "1 - Setup and test.bat" first.
  pause
  exit /b 1
)
rem Demo key for this PC only. The app listens on 127.0.0.1, so nobody else can reach it.
set "OFFICER_KEYS={"demo-key":"vinay"}"
if "%LLM_MODE%"=="" set LLM_MODE=recorded
echo Preparing the demo files...
.venv\Scripts\python -m loan_file_agent.demo
echo.
echo Officer key:  demo-key
echo Close this window to stop the app.
start "" cmd /c "timeout /t 5 >nul & start http://127.0.0.1:8020/#demo-key"
.venv\Scripts\python -m uvicorn --factory loan_file_agent.api:production_app --port 8020
pause
