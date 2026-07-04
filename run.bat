@echo off
echo Compiling Final Fantasy VII Steam Edition Mod Tool...
python -m PyInstaller --noconfirm --onefile --windowed --name "FFVIISE_Mod_Tool" gui.py
if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] Compilation failed!
    pause
    exit /b %ERRORLEVEL%
)
echo.
echo [SUCCESS] Compilation successful!
echo The executable is located in: %~dp0dist\FFVIISE_Mod_Tool.exe
pause
