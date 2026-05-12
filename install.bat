@echo off
cd /d "%~dp0"
echo ========================================
echo Golden Spatula Assistant - Installer
echo ========================================
echo.

:: Check Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found!
    echo Please install Python 3.8+ from https://python.org
    pause
    exit /b 1
)

:: Create logs directory
if not exist "logs" mkdir logs

:: Upgrade pip
echo [1/3] Upgrading pip...
python -m pip install --upgrade pip --quiet

:: Install dependencies
echo [2/3] Installing dependencies...
python -m pip install -r requirements.txt --quiet

:: Download Tesseract OCR
echo [3/3] Checking Tesseract OCR...
where tesseract >nul 2>&1
if errorlevel 1 (
    echo [WARNING] Tesseract OCR not found in PATH.
    echo Please download from: https://github.com/UB-Mannheim/tesseract/wiki
    echo After installation, add it to system PATH.
    echo.
)

echo ========================================
echo Installation Complete!
echo ========================================
echo.
echo Next steps:
echo 1. Install Tesseract OCR if not found
echo 2. Run start.bat to launch the assistant
echo.
pause
