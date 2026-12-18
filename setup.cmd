@echo off
setlocal
cd /d "%~dp0"
if not exist "tmp" mkdir "tmp"
set "TEMP=%~dp0tmp"
set "TMP=%TEMP%"
set "PYTHONUTF8=1"
set "PYTHONDONTWRITEBYTECODE=1"
set "PIP_CACHE_DIR=%TEMP%\pip"
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
)
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install -r requirements.txt || goto failed
rem Only the ONNX file is used. No PyTorch runtime needed.
"%PY%" -m pip install --no-deps silero-vad==6.3 || goto failed
"%PY%" voice\download.py || goto failed
echo Setup complete. Run .venv\Scripts\python.exe device.py to bind your P4.
exit /b 0
:failed
echo Setup failed. Check Python and your network, then run setup.cmd again.
pause
exit /b 1
