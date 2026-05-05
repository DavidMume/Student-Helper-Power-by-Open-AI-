@echo off
setlocal enabledelayedexpansion
title StudentHelper Client Build

echo.
echo ================================================
echo   StudentHelper  ^|  Building Client .exe
echo ================================================
echo.

if not exist "desktop_client.py" (
    echo ERROR: Run build_client.bat from the StudentHelper project root folder.
    pause & exit /b 1
)

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found.
    pause & exit /b 1
)

echo [1/3] Installing / updating dependencies...
pip install pywebview python-dotenv pyinstaller --quiet
if errorlevel 1 ( echo ERROR: pip install failed. & pause & exit /b 1 )
echo       Done.
echo.

echo [2/3] Running PyInstaller (client only)...
pyinstaller StudentHelper_client.spec --noconfirm
if errorlevel 1 (
    echo ERROR: PyInstaller failed.
    pause & exit /b 1
)
echo.

echo [3/3] Copying client .env to dist\StudentHelper_client\...
if exist ".env" (
    copy /Y ".env" "dist\StudentHelper_client\.env" >nul
    echo       Copied .env
) else (
    echo       WARNING: No .env found.
    echo       Create dist\StudentHelper_client\.env with: SERVER_URL=http://YOUR-SERVER-HOSTNAME:8000
)

if exist "install_client.ps1" (
    copy /Y "install_client.ps1" "dist\StudentHelper_client\install_client.ps1" >nul
    echo       Copied install_client.ps1
)
echo.

if not exist "dist\StudentHelper_client\StudentHelper_client.exe" (
    echo ERROR: StudentHelper_client.exe not found — build may have failed.
    pause & exit /b 1
)

echo ================================================
echo   BUILD SUCCESSFUL
echo.
echo   Output:   dist\StudentHelper_client\
echo   Exe:      dist\StudentHelper_client\StudentHelper_client.exe
echo.
echo   Before deploying to student PCs:
echo   1. Edit dist\StudentHelper_client\.env
echo      Set SERVER_URL=http://YOUR-SERVER-HOSTNAME:8000
echo   2. Deploy dist\StudentHelper_client\ folder to student PCs
echo ================================================
echo.
pause
