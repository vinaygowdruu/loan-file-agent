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
echo This compares three models on 140 documents. It uses your graphics card for about 20 minutes.
echo Models that are missing are downloaded first: qwen3:1.7b 1.4 GB, granite4:micro 2.1 GB, qwen3:14b 9.3 GB.
echo.
ollama show qwen3:1.7b >nul 2>&1
if errorlevel 1 ollama pull qwen3:1.7b
ollama show granite4:micro >nul 2>&1
if errorlevel 1 ollama pull granite4:micro
ollama show qwen3:14b >nul 2>&1
if errorlevel 1 ollama pull qwen3:14b
for %%m in (qwen3:1.7b granite4:micro qwen3:14b) do (
  ollama show %%m >nul 2>&1
  if errorlevel 1 (
    echo The model %%m is missing. Check the internet connection and run this file again.
    pause
    exit /b 1
  )
)
if exist logs\compare-done.txt del logs\compare-done.txt
set PAGES=
if exist "..\loan-file-agent-real-pages" set PAGES=--pages "..\loan-file-agent-real-pages"
echo Reading. You can use the PC, but not for games. If you stop it, the next run goes on from there.
.venv\Scripts\python -m evals.compare --record %PAGES% --machine "RTX 4070 Ti Super, 16 GB" > logs\compare.txt 2>&1
if errorlevel 1 (
  echo Something went wrong. The details are in logs\compare.txt
  pause
  exit /b 1
)
type evals\reports\compare.md
echo done > logs\compare-done.txt
echo.
echo Saved in evals\reports\compare.md
pause
