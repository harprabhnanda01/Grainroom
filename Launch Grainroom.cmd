@echo off
cd /d "%~dp0"
set "ENV_DIR=%LOCALAPPDATA%\Grainroom\venv"
if not exist "%ENV_DIR%\Scripts\python.exe" (
    python -m venv "%ENV_DIR%" || goto failed
)
"%ENV_DIR%\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
"%ENV_DIR%\Scripts\python.exe" -m streamlit run app.py --server.address localhost --browser.gatherUsageStats false
if errorlevel 1 goto failed
exit /b 0
:failed
echo Grainroom could not start. Check the error above and your Python installation.
pause
exit /b 1
