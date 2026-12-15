@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" python -m venv .venv || goto fail
.venv\Scripts\python -c "import fastapi,uvicorn,sqlalchemy,passlib,httpx,dotenv" 2>nul || .venv\Scripts\python -m pip install -r BOBA\requirements.txt || goto fail
.venv\Scripts\python -c "import webview,clr" 2>nul || .venv\Scripts\python -m pip install pywebview==6.2.1 || goto fail
if not exist "frontend\dist\index.html" (
 call npm --prefix frontend ci || goto fail
 call npm --prefix frontend run build || goto fail
)
start "" ".venv\Scripts\pythonw.exe" "BOBA\desktop.py"
exit /b
:fail
echo BOBA Desktop setup failed.
pause
exit /b 1
