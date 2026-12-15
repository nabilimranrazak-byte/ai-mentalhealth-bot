@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 python -m venv .venv || goto fail
 .venv\Scripts\python.exe -m pip install -r BOBA\requirements.txt || goto fail
)
if not exist "frontend\dist\index.html" (
 pushd frontend
 call npm ci || goto fail
 call npm run build || goto fail
 popd
)
cd BOBA
..\.venv\Scripts\python.exe run.py --open
:fail
pause
