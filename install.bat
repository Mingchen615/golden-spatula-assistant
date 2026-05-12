@echo off
cd /d "%~dp0"

echo ======================================
echo   Golden Spatula Assistant Installer
echo ======================================
echo.

echo Installing Python dependencies...
pip install -r requirements.txt

echo.
echo ======================================
echo   Installation Complete!
echo ======================================
echo.
echo Run start.bat to start the program.
pause
