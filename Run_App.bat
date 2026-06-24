@echo off
setlocal
title My Face Sorter

:: ---------------------------------------------------------------
::  Try the saved Python path from the last successful setup run
:: ---------------------------------------------------------------
set "PYEXE="
if exist "%~dp0python_path.txt" (
    set /p PYEXE=<"%~dp0python_path.txt"
)
if defined PYEXE (
    if exist "%PYEXE%" goto :run
)

:: ---------------------------------------------------------------
::  Fallback: search the same way Setup_and_Run.bat does
:: ---------------------------------------------------------------
py -3 -c "" >nul 2>nul
if not errorlevel 1 ( set "PYEXE=py" & goto :run_py_launcher )

python -c "" >nul 2>nul
if not errorlevel 1 ( set "PYEXE=python" & goto :run )

for %%V in (314 313 312 311 310 39 38) do (
    if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" (
        set "PYEXE=%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
        goto :run
    )
)
for %%V in (314 313 312 311 310 39 38) do (
    if exist "%ProgramFiles%\Python%%V\python.exe" (
        set "PYEXE=%ProgramFiles%\Python%%V\python.exe"
        goto :run
    )
)
if exist "C:\FaceSorterPy\python.exe" ( set "PYEXE=C:\FaceSorterPy\python.exe" & goto :run )

echo.
echo [ERROR] Python not found. Please run Setup_and_Run.bat first.
echo.
pause
exit /b 1

:: ---------------------------------------------------------------
::  Launch using py launcher (use pythonw to suppress console)
:: ---------------------------------------------------------------
:run_py_launcher
py -3 "%~dp0main.py"
exit /b

:: ---------------------------------------------------------------
::  Launch using full python.exe path (use pythonw if available)
:: ---------------------------------------------------------------
:run
set "PYWEXE=%PYEXE%"
if exist "%~dp0python_runtime\pythonw.exe" set "PYWEXE=%~dp0python_runtime\pythonw.exe"

:: Try pythonw.exe sibling (suppresses the black console window)
for %%D in ("%PYEXE%") do (
    if exist "%%~dpDpythonw.exe" (
        set "PYWEXE=%%~dpDpythonw.exe"
    )
)

start "" "%PYWEXE%" "%~dp0main.py"
