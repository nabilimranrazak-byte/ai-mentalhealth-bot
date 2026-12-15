@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
.venv\Scripts\python.exe -m pip install -r BOBA\requirements.txt -r BOBA\requirements-voice.txt || goto fail
.venv\Scripts\python.exe BOBA\setup_voice.py || goto fail
echo Voice is ready. Restart BOBA.
:fail
pause
