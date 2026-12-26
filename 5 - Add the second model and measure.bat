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
curl -s -f http://127.0.0.1:11434/api/tags >nul
if errorlevel 1 (
  echo Ollama is not running. Start it, then run this file again.
  pause
  exit /b 1
)
ollama show granite4:micro >nul 2>&1
if errorlevel 1 (
  echo Downloading the second model, Granite 4 Micro, about 2.1 GB...
  ollama pull granite4:micro
)
ollama show granite4:micro >nul 2>&1
if errorlevel 1 (
  echo The download failed. Check the internet connection and run this file again.
  pause
  exit /b 1
)
echo Reading new layouts with Granite. Saved answers are reused, so the second time is quick.
.venv\Scripts\python -m evals.run --record-second --gate > logs\evals-v2.txt 2>&1
type logs\evals-v2.txt
.venv\Scripts\python -m evals.invoices --gate > logs\invoices.txt 2>&1
type logs\invoices.txt
.venv\Scripts\python -m evals.report --machine "2-core CPU, saved answers" > logs\report.txt 2>&1
.venv\Scripts\python -m evals.attacks --record-second > logs\attacks-v2.txt 2>&1
type logs\attacks-v2.txt
.venv\Scripts\python -m loan_file_agent.demo --record-second > logs\demo-v2.txt 2>&1
type logs\demo-v2.txt
echo done > logs\v2-done.txt
echo.
echo Saved in evals\reports
pause
