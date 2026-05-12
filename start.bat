@echo off
cd /d "%~dp0"
echo Starting Golden Spatula Assistant...
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please run install.bat first!
    pause
    exit /b 1
)

:: Check dependencies
python -c "import PyQt5" >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Dependencies may not be installed.
    echo Please run install.bat to install required packages.
    echo.
)

:: Launch application
echo [INFO] Launching Golden Spatula Assistant...
echo [INFO] Press F11 to show/hide window
echo [INFO] Press F9 to start/stop monitoring
echo.

:: Run as administrator check
net session >nul 2>&1
if errorlevel 1 (
    echo [NOTE] Run as administrator recommended for full functionality.
    echo.
)

python golden_spatula_assistant.py

if errorlevel 1 (
    echo.
    echo [ERROR] Application exited with errors.
    pause
)
