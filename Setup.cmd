@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" py -3.14 -m venv .venv
if errorlevel 1 goto fail
set "PY=.venv\Scripts\python.exe"
"%PY%" -m pip install --only-binary=:all: -r requirements.txt -c requirements-lock.txt || goto fail
set HF_HUB_DISABLE_XET=1
"%PY%" smart_voice_prompter.py --download || goto fail
set "OLLAMA=ollama.exe"
if exist "%LOCALAPPDATA%\Programs\Ollama\ollama.exe" set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
"%OLLAMA%" pull qwen3.5:0.8b || goto fail
"%PY%" smart_voice_prompter.py --check || goto fail
echo Ready. Open TalkBot.cmd to start.
pause
exit /b 0
:fail
echo Setup incomplete. Check the messages above and README.md.
pause
exit /b 1
