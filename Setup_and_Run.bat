@echo off
setlocal
title My Face Sorter - Setup

echo.
echo  ============================================================
echo   My Face Sorter - Setup
echo  ============================================================
echo.
echo  Looking for Python on your computer ...
echo.

:: ---------------------------------------------------------------
::  Method 1: "py" launcher  (Python Launcher for Windows)
::  This is a small tool installed alongside Python that can be
::  called with  py -3  to run the latest Python 3.x available.
:: ---------------------------------------------------------------
py -3 -c "" >nul 2>nul
if not errorlevel 1 (
    echo [OK] Found Python via py launcher.
    py -3 "%~dp0setup_bootstrap.py"
    if errorlevel 1 pause
    exit /b
)

:: ---------------------------------------------------------------
::  Method 2: "python" command on PATH
:: ---------------------------------------------------------------
python -c "" >nul 2>nul
if not errorlevel 1 (
    echo [OK] Found Python on PATH.
    python "%~dp0setup_bootstrap.py"
    if errorlevel 1 pause
    exit /b
)

:: ---------------------------------------------------------------
::  Method 3: check all standard per-user install locations
::  (no admin rights needed to install Python here)
:: ---------------------------------------------------------------
for %%V in (314 313 312 311 310 39 38) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        echo [OK] Found Python %%V at local AppData.
        "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" "%~dp0setup_bootstrap.py"
        if errorlevel 1 pause
        exit /b
    )
)

:: ---------------------------------------------------------------
::  Method 4: check system-wide install locations
:: ---------------------------------------------------------------
for %%V in (314 313 312 311 310 39 38) do (
    if exist "%ProgramFiles%\Python%%V\python.exe" (
        echo [OK] Found Python %%V in Program Files.
        "%ProgramFiles%\Python%%V\python.exe" "%~dp0setup_bootstrap.py"
        if errorlevel 1 pause
        exit /b
    )
)

:: ---------------------------------------------------------------
::  Method 5: our own private copy from a previous setup run
:: ---------------------------------------------------------------
if exist "C:\FaceSorterPy\python.exe" (
    echo [OK] Found private Python at C:\FaceSorterPy.
    "C:\FaceSorterPy\python.exe" "%~dp0setup_bootstrap.py"
    if errorlevel 1 pause
    exit /b
)

:: ---------------------------------------------------------------
::  Nothing found - tell the user how to fix it
:: ---------------------------------------------------------------
echo.
echo [ERROR] Python was not found on this computer.
echo.
echo  Please install Python manually:
echo    1. Go to: https://www.python.org/downloads/
echo    2. Click "Download Python 3.x.x" (the big yellow button)
echo    3. Run the installer
echo    4. IMPORTANT: check "Add Python to PATH" at the bottom
echo       of the first installer screen before clicking Install
echo    5. After installation, run this file again
echo.
pause
exit /b 1
