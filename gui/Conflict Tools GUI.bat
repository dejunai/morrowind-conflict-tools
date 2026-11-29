@echo off
rem Conflict Tools GUI.bat - a window of checkboxes for mwdialog_check, vortex_tidy and mwdialog_luafix
rem   (see conflict_tools_gui.py). "Run in a console" opens each run in its own console window.
setlocal
set "PY="
where pyw >nul 2>nul && set "PY=pyw -3"
if not defined PY where pythonw >nul 2>nul && set "PY=pythonw"
if not defined PY (
    echo Python 3 was not found. Install it from https://www.python.org/downloads/
    echo and tick "Add python.exe to PATH" during setup.
    pause
    exit /b 9009
)
start "" %PY% "%~dp0conflict_tools_gui.py"
