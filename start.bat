@echo off
cd /d "%~dp0"

echo Starting Golden Spatula Assistant...
echo.

python golden_spatula_assistant.py

if errorlevel 1 (
    echo.
    echo Error occurred! Press any key to exit...
    pause >nul
)
