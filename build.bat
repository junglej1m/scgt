@echo off
echo ============================================================
echo  Sports Car GT -- Build Script
echo ============================================================

where python >nul 2>&1
if %errorlevel% neq 0 (
    echo ERROR: Python not found. Install Python 3.9+ and try again.
    pause
    exit /b 1
)

where pyinstaller >nul 2>&1
if %errorlevel% neq 0 (
    echo Installing PyInstaller...
    pip install pyinstaller
)

echo.
echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Preparing assets (fonts, placeholder sounds)...
python tools\fetch_assets.py
python tools\generate_sounds.py

echo.
echo Building SCGT.exe...
pyinstaller SCGT.spec --clean --noconfirm

if exist dist\SCGT.exe (
    echo.
    echo ============================================================
    echo  Build successful: dist\SCGT.exe
    echo ============================================================
) else (
    echo.
    echo BUILD FAILED. Check the output above for errors.
)

pause
