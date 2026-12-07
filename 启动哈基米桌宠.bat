@echo off
rem gemini-pet 2.0.0 portable launcher
chcp 65001 >nul
cd /d "%~dp0"
if exist "%LOCALAPPDATA%\Programs\Python\Python38\pythonw.exe" (
    start "" "%LOCALAPPDATA%\Programs\Python\Python38\pythonw.exe" "%~dp0main.py"
) else (
    start "" pythonw "%~dp0main.py"
)
exit
