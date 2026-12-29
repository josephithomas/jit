@echo off
title Titus Recovery Software - Build Release (Executable + Installer)
color 0B
echo.
echo ====================================================================
echo   TITUS RECOVERY SOFTWARE - RELEASE COMPILER
echo   Building Reclaim Rust Engine, Portable .EXE, and Setup Installer
echo ====================================================================
echo.

cd /d "%~dp0"

echo [1/4] Building Rust reclaim engine (if cargo is installed)...
where cargo >nul 2>&1
if %errorlevel%==0 (
    pushd engine
    cargo build --release
    if errorlevel 1 (
        echo [WARNING] Rust engine build failed; continuing with Python carver fallback.
    ) else (
        echo       Built engine\target\release\titus-reclaim-engine.exe
    )
    popd
) else (
    echo [INFO] Cargo not found; bundling Python carver fallback.
)

echo.
echo [2/4] Installing PyInstaller build dependencies if needed...
python -m pip install -r requirements.txt pyinstaller

echo.
echo [3/4] Compiling Standalone Portable Executable with PyInstaller...
python -m PyInstaller --noconfirm --clean "Titus_Recovery_Software.spec"

if not exist "dist\Titus_Recovery_Software.exe" (
    echo.
    echo [ERROR] PyInstaller failed to produce dist\Titus_Recovery_Software.exe
    pause
    exit /b 1
)

echo.
echo       Standalone Executable built successfully:
echo       %~dp0dist\Titus_Recovery_Software.exe
echo.

echo [4/4] Compiling Windows Setup Installer with Inno Setup Compiler...
set "ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=C:\Program Files\Inno Setup 6\ISCC.exe"

if exist "%ISCC%" (
    "%ISCC%" "Titus_Recovery_Software.iss"
    if errorlevel 1 (
        echo [ERROR] Inno Setup compilation failed.
        pause
        exit /b 1
    )
    echo.
    echo [SUCCESS] Windows Setup Installer created:
    echo           %~dp0Output\Titus_Recovery_Software_Setup.exe
) else (
    echo [WARNING] Inno Setup compiler ISCC.exe not found.
    echo           Install Inno Setup 6 and run: ISCC.exe Titus_Recovery_Software.iss
)

echo.
echo ====================================================================
echo   BUILD COMPLETED!
echo   1. Portable Executable: %~dp0dist\Titus_Recovery_Software.exe
echo   2. Setup Installer:     %~dp0Output\Titus_Recovery_Software_Setup.exe
echo ====================================================================
echo.
