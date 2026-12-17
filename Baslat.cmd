@echo off
setlocal
cd /d "%~dp0"
py -3 -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    py -3 yedek_kiyasla.py
    if errorlevel 1 pause
    exit /b
)
python -c "import sys; sys.exit(sys.version_info < (3,10))" >nul 2>&1
if not errorlevel 1 (
    python yedek_kiyasla.py
    if errorlevel 1 pause
    exit /b
)
echo Python 3.10 veya daha yeni bir surum gerekli: https://www.python.org/downloads/windows/
pause
exit /b 1
