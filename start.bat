@echo off
rem Sets up on the first run, then starts the demo and opens both pages.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
    python -m venv .venv || goto :failed
    .venv\Scripts\python -m pip install -r requirements.txt || goto :failed
)
findstr /r /c:"^OWNER_PASSWORD=." .env >nul 2>&1 || echo The owner page is closed: set OWNER_PASSWORD in the .env file to open it.
curl -s -o nul http://127.0.0.1:11434/api/version || echo Ollama is not running. Open the Ollama app, or the chat can't answer.
start "" /min cmd /c "timeout /t 6 /nobreak >nul & start http://127.0.0.1:8000/ & start http://127.0.0.1:8000/owner"
.venv\Scripts\python -m uvicorn app.main:app --port 8000
goto :eof
:failed
echo Setup failed. Python 3.13 is needed.
pause
