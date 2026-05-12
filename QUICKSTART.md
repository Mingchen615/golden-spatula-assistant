# Quick Start Guide

## Installation Steps

### 1. Install Python (if not installed)
- Download Python 3.8+ from https://python.org
- During installation, check "Add Python to PATH"

### 2. Install Tesseract OCR
1. Download from: https://github.com/UB-Mannheim/tesseract/wiki
2. Install with default options
3. Add to system PATH (usually automatic)
4. Verify: Open CMD, type `tesseract --version`

### 3. Install Dependencies
Double-click `install.bat` or run:
```bash
pip install -r requirements.txt
```

### 4. Run the Application
Double-click `start.bat`

### 5. First-Time Setup
1. Open TFT game in Tencent Helper
2. Start a match
3. The app will auto-detect the game window
4. Click "Start" button or press F9

## Features

### Main Functions
- **Auto Window Detection**: Detects Tencent Helper and common emulators
- **Screen Capture**: Captures game window periodically
- **Gold/Level Recognition**: OCR-based detection
- **Team Recommendations**: AI-powered comp suggestions
- **Floating Window**: Semi-transparent overlay

### Hotkeys
| Key | Function |
|-----|----------|
| F9 | Start/Stop monitoring |
| F10 | Refresh recommendations |
| F11 | Show/Hide window |

## Troubleshooting

### "Window not found"
- Make sure game is running
- Click "Detect" button to manually search
- Try different emulator option in Settings

### "OCR not working"
- Verify Tesseract is installed
- Run as administrator
- Check game window is not minimized

### "App crashes on start"
- Run as administrator
- Update graphics drivers
- Check Python version (need 3.8+)

## File Structure

```
GoldenSpatulaAssistant/
├── golden_spatula_assistant.py   # Main program
├── requirements.txt              # Dependencies
├── install.bat                    # Installer
├── start.bat                      # Launcher
├── README.md                      # Documentation
├── QUICKSTART.md                  # This file
├── config/
│   └── settings.json              # Configuration
├── data/
│   ├── compositions.json           # Comp data
│   └── heroes.json                # Hero data
└── logs/
    └── app.log                    # Logs
```

## Update Compositions

Edit `data/compositions.json`:
```json
{
    "name": "Your Comp Name",
    "level": 8,
    "min_level": 6,
    "core_units": ["Unit1", "Unit2"],
    "traits": {"Trait1": 4, "Trait2": 2},
    "items": ["Item1", "Item2"],
    "carry": "MainC",
    "tank": "Tank",
    "rating": 8,
    "difficulty": "medium"
}
```

## System Tray

When minimized, the app runs in system tray:
- Right-click tray icon for menu
- Left-click to show window
