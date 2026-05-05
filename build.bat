@echo off
setlocal enabledelayedexpansion
title StudentHelper Build

echo.
echo ================================================
echo   StudentHelper  ^|  Building Windows .exe
echo ================================================
echo.

REM Verify we're in the right folder
if not exist "desktop.py" (
    echo ERROR: Run build.bat from the StudentHelper project root folder.
    pause & exit /b 1
)

REM Check Python is available
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Make sure Python 3.11+ is installed and on PATH.
    pause & exit /b 1
)

echo [1/4] Installing / updating dependencies...
pip install -r requirements.txt --quiet
if errorlevel 1 ( echo ERROR: pip install failed. & pause & exit /b 1 )
echo       Done.
echo.

echo [2/4] Cleaning previous build output...
if exist "dist"  rmdir /s /q dist
if exist "build" rmdir /s /q build
echo       Done.
echo.

echo [3/4] Running PyInstaller...
pyinstaller StudentHelper.spec --noconfirm
if errorlevel 1 (
    echo.
    echo ERROR: PyInstaller failed. Check the output above for details.
    echo TIP:   Set console=True in StudentHelper.spec temporarily to see startup errors.
    pause & exit /b 1
)
echo.

echo [4/4] Copying config and deployment files to dist\StudentHelper\...
if exist ".env" (
    copy /Y ".env" "dist\StudentHelper\.env" >nul
    echo       Copied .env
) else if exist ".env.example" (
    copy /Y ".env.example" "dist\StudentHelper\.env.example" >nul
    echo       WARNING: No .env found. Copied .env.example instead.
    echo       IMPORTANT: Rename it to .env and fill in your credentials before deploying!
)

if exist "install.ps1" (
    copy /Y "install.ps1" "dist\StudentHelper\install.ps1" >nul
    echo       Copied install.ps1
)
echo.

REM Verify the exe was produced
if not exist "dist\StudentHelper\StudentHelper.exe" (
    echo ERROR: StudentHelper.exe not found in dist\StudentHelper\ — build may have failed.
    pause & exit /b 1
)

echo ================================================
echo   BUILD SUCCESSFUL
echo.
echo   Output:   dist\StudentHelper\
echo   Exe:      dist\StudentHelper\StudentHelper.exe
echo.
echo   Next steps:
echo   1. Edit dist\StudentHelper\.env with your credentials
echo   2. Test: double-click dist\StudentHelper\StudentHelper.exe
echo   3. Deploy: package dist\StudentHelper\ with install.ps1 via Intune
echo ================================================
echo.
pause
