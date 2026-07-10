# Rebuild Procedure

Follow these steps if you have made changes to the source code and need to generate a new baseline executable.

## 1. Mandatory Project Reset
It is critical to remove all previous build artifacts and runtime data before rebuilding to ensure a clean baseline release.

The `build.bat` script automates this. If running manually in PowerShell:
```powershell
# Remove old artifacts
Remove-Item -Path "dist", "build", "LabelPrintApplication.exe" -Recurse -Force -ErrorAction SilentlyContinue

# Clear runtime data (Mandatory for baseline reset)
Remove-Item -Path "*.db", "*.db-wal", "*.db-shm", "logs/*" -Force -ErrorAction SilentlyContinue

# Clear Python caches
Get-ChildItem -Path "." -Filter "__pycache__" -Recurse | Remove-Item -Force -Recurse
```

## 2. Verify Packaging Specification
Ensure `LabelPrintApplication.spec` is updated if any new assets or sub-packages have been added. Assets MUST be listed in the `datas` list.

## 3. Generate Build
Run the automated build script:
```cmd
.\build.bat
```
Alternatively, run PyInstaller directly:
```cmd
pyinstaller LabelPrintApplication.spec --clean
```

## 4. Verification Checklist
Do NOT use `python run.py` for final verification. Launch the generated EXE from `dist/LabelPrintApplication.exe` and verify:

- [ ] **Startup**: Splash screen appears with company branding.
- [ ] **First-Run**: `application.db` and `logs/` folder are created automatically.
- [ ] **Authentication**: Login works with Bootstrap account (`Devil`).
- [ ] **Logos**: Header and About dialog logos load correctly (bundled assets).
- [ ] **RBAC (Bootstrap)**: Can create Admin/Standard users, enable/disable, delete, and reset passwords for non-bootstrap accounts.
- [ ] **RBAC (Admin)**: Can manage users according to assigned permissions.
- [ ] **Password Management**:
  - Gear menu in User Management: **Change My Password** (Bootstrap/Admin) and **Reset User Password** (Bootstrap: Admin + Standard; Admin: Standard only).
  - Standard User ribbon shows the **Change My Password** gear immediately after `About`.
- [ ] **User Management Table**: Read-only, full-row selection, row trash delete icon (red hover), enable/disable footer actions; no **Delete Selected** footer button.
- [ ] **Functionality**: File upload, validation, and print preview/job creation work as expected.
