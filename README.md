# Label Print Application

A modernized, high-performance desktop application for Label Printing, built with PyQt6 and a direct Service-Layer architecture.

## Key Features
- **Pure Desktop Architecture**: No FastAPI, no localhost servers, no port dependencies.
- **SQLite Persistence**: Reliable local storage with WAL mode.
- **Secure Authentication**: Multi-level RBAC (Bootstrap, Admin, Standard User).
- **Role-Aware Password Management**:
  - Bootstrap/Admin password actions remain in **User Management** via the gear (settings) menu.
  - Standard User **Change My Password** is available from the ribbon gear immediately after **About**.
  - **Change My Password** — available to Bootstrap, Admin, and Standard users.
  - **Reset User Password** — Bootstrap can reset Admin and Standard users; Admin can reset Standard users only.
  - Bootstrap/Admin account administration (create, enable/disable, delete) remains in **User Management**.
- **Direct Printing**: Integrated with `win32print` for reliable label output.
- **Audit Logging**: Comprehensive activity tracking with live search and filtering.
- **Excel/CSV Support**: Validated data ingestion from spreadsheets.

## Getting Started
To run the application in development mode:
```cmd
python run.py
```

## Documentation
For more detailed information, please refer to the `docs` directory:
some are listed below:
- [Architecture](docs/ARCHITECTURE.md)
- [Folder Structure](docs/FOLDER_STRUCTURE.md)
- [Build Procedure](docs/BUILD_PROCEDURE.md)
- [Deployment Guide](docs/DEPLOYMENT_GUIDE.md)

## Building the Executable
To generate a production-ready `.exe`:
1. Run the automated build script: `.\build.bat`
2. The script removes old `dist/`, `build/`, old `.exe` files, `__pycache__/`, runtime DB/log artifacts, and local PyInstaller cache.
3. The script then builds and validates output at `dist/LabelPrintApplication.exe`.
