@echo off
rem Starts Synthesis Search and opens it in your browser. Needs Python (python.org); nothing else.
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python start.py
) else (
  where py >nul 2>nul
  if %errorlevel%==0 (
    py start.py
  ) else (
    echo Python was not found. Install it from https://www.python.org/downloads/ and tick "Add Python to PATH", then double-click this file again.
  )
)
pause
