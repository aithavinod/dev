@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"%ProgramFiles%\Freefall\brain\python\python.exe" -I -B "%~dp0start.py" voice
if errorlevel 1 pause
