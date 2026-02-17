@echo off
REM Sample Sheet Generator Launcher
REM Double-click this file to start the application

title Sample Sheet Generator

REM Try to run with Python
python "%~dp0..\run.py"

REM If that fails, try python3
if errorlevel 1 (
    python3 "%~dp0..\run.py"
)

REM If both fail, show error
if errorlevel 1 (
    echo.
    echo ERROR: Python is not installed or not in PATH
    echo.
    echo Please install Python 3.6 or higher from python.org
    echo.
    pause
)
