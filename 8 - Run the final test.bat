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
if not exist "..\loan-file-agent-real-pages" (
  echo The folder loan-file-agent-real-pages is missing.
  pause
  exit /b 1
)
for %%m in (qwen3:14b granite4:micro) do (
  ollama show %%m >nul 2>&1
  if errorlevel 1 (
    echo The model %%m is missing. Run "6 - Compare the models.bat" first.
    pause
    exit /b 1
  )
)
echo This is the last test, on 70 new documents. It takes about 5 minutes.
if exist logs\final4-done.txt del logs\final4-done.txt
.venv\Scripts\python -m evals.locked4.run --record --pages "..\loan-file-agent-real-pages" --machine "RTX 4070 Ti Super, 16 GB" > logs\final4.txt 2>&1
if errorlevel 1 (
  echo Something went wrong. The details are in logs\final4.txt
  pause
  exit /b 1
)
type logs\final4.txt
echo done > logs\final4-done.txt
echo.
echo Finished. Go back to the chat and type: done
pause
