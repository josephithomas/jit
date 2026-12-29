@echo off
cd /d "%~dp0"
cargo build --release
if errorlevel 1 exit /b 1
echo Built: %cd%\target\release\titus-reclaim-engine.exe
