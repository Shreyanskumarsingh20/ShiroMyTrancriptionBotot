@echo off
cd /d "%~dp0"
if not "%~1"=="" goto console
if not exist ".venv\Scripts\pythonw.exe" goto missing
start "" ".venv\Scripts\pythonw.exe" "%~dp0companion.py"
exit /b
:console
".venv\Scripts\python.exe" smart_voice_prompter.py %*
if errorlevel 1 pause
exit /b
:missing
echo Please run Setup.cmd first.
pause
