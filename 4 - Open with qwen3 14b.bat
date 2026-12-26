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
set LLM_MODE=live
set LLM_MODEL=qwen3:14b
ollama show qwen3:14b >nul 2>&1
if errorlevel 1 ollama pull qwen3:14b
ollama show granite4:micro >nul 2>&1
if errorlevel 1 ollama pull granite4:micro
echo New uploads will now be read by qwen3:14b on this PC.
call "2 - Open the demo.bat"
