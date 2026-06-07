@echo off
cd /d "%~dp0python_agent"
set PYTHONIOENCODING=utf-8
set PYTHONPATH=%~dp0python_agent
python agent_main.py
echo.
echo Python exited with code %ERRORLEVEL%
pause >nul
