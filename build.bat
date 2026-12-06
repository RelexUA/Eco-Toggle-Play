@echo off
setlocal
cd /d "%~dp0"

rem ===== name of the program (must match AppExe in installer.iss) =====
set APP=EcoToggle
rem =====================================================================

echo [1/2] Installing build dependencies...
python -m pip install -r requirements.txt pyinstaller || goto :fail

echo [2/2] Building %APP%.exe (folder mode)...
python -m PyInstaller --noconfirm --clean --onedir --noconsole --name "%APP%" --icon assets\app.ico --hidden-import pystray._win32 --collect-all pywinauto --collect-all comtypes eco_toggle.py || goto :fail

echo.
echo Done: dist\%APP%\%APP%.exe
pause
exit /b 0

:fail
echo.
echo BUILD FAILED
pause
exit /b 1
