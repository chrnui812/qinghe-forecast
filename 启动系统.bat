@echo off
chcp 65001 >nul
cd /d "%~dp0"

set "PY=C:\Users\lenovo\AppData\Local\Programs\Python\Python312\python.exe"

echo ============================================
echo   Qinghe Flood Forecast System
echo ============================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [First run] Creating virtual environment and installing dependencies...
    echo This may take a few minutes.
    if exist "%PY%" (
        "%PY%" -m venv .venv
    ) else (
        py -3 -m venv .venv 2>nul || python -m venv .venv
    )
    ".venv\Scripts\python.exe" -m pip install -e ".[dev]" -i https://pypi.tuna.tsinghua.edu.cn/simple
    echo.
)

echo Starting server at http://localhost:8000 ...
echo Press Ctrl+C or close this window to stop.
echo.

start "" cmd /c "timeout /t 3 /nobreak >nul & start http://localhost:8000"

".venv\Scripts\python.exe" -m uvicorn qinghe.api.main:app --host 127.0.0.1 --port 8000

pause
