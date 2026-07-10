# Deployment Guide

This guide describes how to deploy the Label Print Application to a user's workstation.

## Package Components
The following are required for a successful deployment:
1. `LabelPrintApplication.exe`: The standalone executable.
2. **Assets**: All required logos and images are bundled *inside* the EXE. No manual copying of the `assets/` folder is required for standard deployment.

## Installation Steps
1. Copy `LabelPrintApplication.exe` to a dedicated folder on the user's workstation.
2. Create a desktop shortcut.

## First Run
1. Launch the application.
2. The application will automatically create the SQLite database (`application.db`) and a `logs/` directory.
3. Login using the **Bootstrap Credentials**.
4. Use the Bootstrap account to create the first **Administrator**.
5. Password management behavior:
   - Open **User Management** and use the gear menu for password actions.
   - **Change My Password** — Bootstrap, Admin, and Standard users.
   - **Reset User Password** — Bootstrap (Admin + Standard users); Admin (Standard users only).
   - Bootstrap can enable/disable Administrators and Standard Users; Bootstrap cannot be removed.

## Requirements
- Windows 10/11
- Standard Label Printer (Zebra, SATO, Toshiba etc.) with drivers installed. The application sends **RAW (Direct-Protocol)** commands; ensure the printer driver is capable of passing RAW data through to the hardware.
- No Python installation is required on the user machine.
- No internet access required (Pure Offline Operation).

## Troubleshooting
- **No Printer Found**: Ensure the printer is turned on and visible in Windows "Printers & Scanners".
- **Database Error**: Ensure the user has write permissions to the folder where the EXE is located.
