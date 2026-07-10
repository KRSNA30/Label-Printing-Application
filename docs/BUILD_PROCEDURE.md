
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
cd "D:\\FOLDER 1\\Label_application"
```
## 3. Run clean build
```cmd
.\\build.bat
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
