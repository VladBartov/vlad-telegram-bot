@echo off
setlocal
chcp 65001 >nul
title VLAD CONTROL - BUILD

echo ========================================
echo Building VLAD CONTROL
echo ========================================
echo.

set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
    py -3 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=py -3"
)
if not defined PYTHON_CMD (
    where python >nul 2>nul
    if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
    echo ERROR: Python 3 was not found. Install Python and enable PATH.
    pause
    exit /b 1
)

set "BOT_SOURCE="
if exist "main_reworked 4.3.py" set "BOT_SOURCE=main_reworked 4.3.py"
if not defined BOT_SOURCE if exist "main.py" set "BOT_SOURCE=main.py"
if not defined BOT_SOURCE (
    echo ERROR: Cannot find "main_reworked 4.3.py" or "main.py".
    echo Keep this BAT file in the project root beside the bot source.
    pause
    exit /b 1
)

echo Python:
%PYTHON_CMD% --version
if errorlevel 1 goto :fail

echo.
echo Installing build dependencies...
%PYTHON_CMD% -m pip install --upgrade pip
if errorlevel 1 goto :fail
%PYTHON_CMD% -m pip install pyinstaller telethon "httpx[socks]" python-dotenv PySocks
if errorlevel 1 goto :fail

echo.
echo Building VladBot.exe from "%BOT_SOURCE%"...
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --onefile --console --name VladBot --distpath dist --workpath build\bot --specpath build "%BOT_SOURCE%"
if errorlevel 1 goto :fail

echo.
echo Building VladControl.exe...
%PYTHON_CMD% -m PyInstaller --noconfirm --clean --onefile --windowed --name VladControl --distpath dist --workpath build\control --specpath build manager.py
if errorlevel 1 goto :fail

if exist "photos" (
    if exist "dist\photos" rmdir /s /q "dist\photos"
    xcopy "photos" "dist\photos" /E /I /Y >nul
)
if exist ".env.example" copy /Y ".env.example" "dist\.env.example" >nul

echo.
echo ========================================
echo BUILD COMPLETED
echo Output: dist\
echo Run dist\VladControl.exe
echo ========================================
pause
exit /b 0

:fail
echo.
echo BUILD FAILED. Review the error messages above.
pause
exit /b 1
