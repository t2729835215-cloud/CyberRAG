@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -B preflight.py --batch
if not "%errorlevel%"=="0" goto failed
choice /c YN
if not "%errorlevel%"=="1" exit /b 0
rem Re-check after the user prompt before handing off to start.bat.
"%PY%" -B preflight.py
if not "%errorlevel%"=="0" goto failed
call start.bat
exit /b %errorlevel%
:failed
echo Check Python 3.10+ and required files. Demo not started.
pause
exit /b 1
