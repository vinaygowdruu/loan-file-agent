@echo off
setlocal
cd /d "%~dp0"
set PYTHONUTF8=1
if not exist logs mkdir logs
if exist .venv\Scripts\python.exe goto install
echo Looking for Python 3.12 or 3.13...
for %%V in (3.12 3.13) do (
  if not exist .venv\Scripts\python.exe py -%%V -m venv .venv >nul 2>&1
)
if exist .venv\Scripts\python.exe goto install
echo.
echo Python 3.12 or 3.13 was not found.
echo Install it with:   winget install Python.Python.3.12
echo Then run this file again.
pause
exit /b 1
:install
echo Installing. The first time takes a few minutes...
rem The OCR package says it does not support Python 3.13, but it was tested there and gives the same results.
.venv\Scripts\python -m pip install --ignore-requires-python rapidocr-onnxruntime==1.4.4 > logs\setup-ocr.txt 2>&1
.venv\Scripts\python -m pip install -e ".[dev]" > logs\setup.txt 2>&1
if errorlevel 1 (
  echo Install failed. See logs\setup.txt
  pause
  exit /b 1
)
echo Running tests...
.venv\Scripts\python -m pytest > logs\tests.txt 2>&1
type logs\tests.txt
echo done > logs\setup-done.txt
pause
