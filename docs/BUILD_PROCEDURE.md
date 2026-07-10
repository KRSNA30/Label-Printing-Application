
## Build Overview
- **Python Version**: 3.14.5
- **PyInstaller Version**: 6.20.0
- **Build Command used**: `.\build.bat`
- **Spec File used**: `LabelPrintApplication.spec`


## Final Output
- **EXE Location**: `dist\LabelPrintApplication.exe`
- **EXE Size**: 78.9 MB
- **Status**: Production Ready (Baseline Release)

# Build Procedure
Follow these steps to create a standalone Windows application (`.exe`).
## 1. Open terminal
Open `cmd` or PowerShell.
## 2. Go to project folder
```cmd
cd ~Path~
```
## 3. Run clean build
```cmd
.\\build.bat
```
``` Carete Build.bat in project root 
@echo off
REM ============================================================
REM  Label Print Application - Clean Production Build
REM  Architecture: PyQt6 -> Service Layer -> SQLite -> win32print
REM  No FastAPI, No uvicorn, No localhost
REM ============================================================
echo.
echo [BUILD] Label Print Application - Production Build
echo [BUILD] Architecture: Pure PyQt6 Desktop
echo.

cd /d "%~dp0"

REM Step 1: Clean previous artifacts
echo [CLEAN] Removing old build artifacts...
if exist dist\  rmdir /s /q dist
if exist build\ rmdir /s /q build
if exist LabelPrintApplication.exe del /f LabelPrintApplication.exe
for %%F in (*.exe) do del /f "%%F"

REM Step 2: Clean runtime data
echo [CLEAN] Removing runtime data...
if exist *.db del /f /q *.db
if exist *.db-wal del /f /q *.db-wal
if exist *.db-shm del /f /q *.db-shm
echo [CLEAN] Database files removed.

REM Step 3: Clean logs
echo [CLEAN] Removing logs...
if exist logs\ (
    del /q logs\*
    echo [CLEAN] Logs cleared.
)

REM Step 4: Clean Python caches
echo [CLEAN] Removing __pycache__ directories...
for /d /r . %%d in (__pycache__) do (
    if exist "%%d" rmdir /s /q "%%d"
)
echo [CLEAN] Python caches cleared.

REM Step 5: Clean PyInstaller cache
echo [CLEAN] Removing PyInstaller cache...
if defined LOCALAPPDATA (
    if exist "%LOCALAPPDATA%\pyinstaller" rmdir /s /q "%LOCALAPPDATA%\pyinstaller"
)
echo [CLEAN] PyInstaller cache cleared.

REM Step 6: Verify assets exist
echo [CHECK] Verifying assets...
if not exist "assets\About_Logo.jpg" (
    echo [ERROR] Missing: assets\About_Logo.jpg
    exit /b 1
)
if not exist "assets\company_logo.jpg" (
    echo [ERROR] Missing: assets\company_logo.jpg
    exit /b 1
)
echo [CHECK] Assets verified.

REM Step 7: Verify spec file
if not exist "LabelPrintApplication.spec" (
    echo [ERROR] LabelPrintApplication.spec not found!
    exit /b 1
)
echo [CHECK] Spec file found.

REM Step 8: Build EXE
echo.
echo [BUILD] Running PyInstaller...
python -m PyInstaller --clean LabelPrintApplication.spec

if errorlevel 1 (
    echo.
    echo [ERROR] PyInstaller build FAILED!
    exit /b 1
)

REM Step 9: Verify output
if not exist "dist\LabelPrintApplication.exe" (
    echo [ERROR] EXE not found at dist\LabelPrintApplication.exe
    exit /b 1
)

echo.
echo ============================================================
echo [SUCCESS] Build complete!
echo [OUTPUT]  dist\LabelPrintApplication.exe
for %%F in ("dist\LabelPrintApplication.exe") do echo [SIZE]    %%~zF bytes
echo ============================================================
echo.

```
## 4. What `build.bat` does
- Removes old `dist/`, `build/`, and old `.exe` files.
- Removes runtime artifacts (`*.db`, `*.db-wal`, `*.db-shm`, `logs/*`).
- Removes `__pycache__/` folders and local PyInstaller cache.
- Builds with `python -m PyInstaller --clean LabelPrintApplication.spec`.
- Verifies required assets and output at `dist\\LabelPrintApplication.exe`.
## 5. Post-build verification
1. Launch `dist\\LabelPrintApplication.exe`.
2. Confirm splash screen and login window appear.
3. Validate role behavior:
   - Bootstrap/Admin: User Management for account actions (create, enable/disable, delete) and gear-menu password actions.
   - Standard User: ribbon includes `Validate` and a **Change My Password** gear immediately after `About`.
4. Confirm application workflow still works (upload, validate, print).
