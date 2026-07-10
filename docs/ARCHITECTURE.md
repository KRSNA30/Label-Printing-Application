# Application Architecture

The Label Print Application is a standalone Windows desktop application built with a native PyQt6 GUI and a direct Service Layer architecture.

## High-Level Diagram

```mermaid
graph TD
    subgraph "Main Process (PyQt6)"
        UI[User Interface]
        LS[LocalService Bridge]
        WK[Print Workers]
    end

    subgraph "Service Layer"
        SVC[Business Services]
        DB[(SQLite DB)]
        W32[win32print]
    end

    UI --> LS
    LS --> SVC
    SVC --> DB
    SVC --> W32
    WK --> SVC
```

## Component Descriptions

### 1. Main Process (GUI Layer)
- **PyQt6**: Handles the windowing, event loop, and user interaction.
- **Splash Screen**: Displayed during startup while the application and database initialize.
- **LocalService**: A bridge class that provides direct access to services from the GUI without any network communication (No FastAPI, No REST).
- **Workers**: QThreads used for long-running operations. The **PrintWorker** utilizes an optimized "Single-Spooler-Job" strategy, opening a persistent handle to the Windows Spooler and streaming all labels in a single RAW document to prevent job dropping and minimize overhead.

### 2. Service Layer
- **Services**: Contain the core business logic (Excel parsing, PRN generation, win32print orchestration). These are called directly by the UI layer.
- **Service Layer Access**: Services are instantiated with a database session and execute business logic synchronously or via background workers.

### 3. Data Layer
- **SQLAlchemy**: ORM for database abstraction.
- **SQLite**: Local file-based database for persistence. Configured with **WAL (Write-Ahead Logging)** mode for reliability.

## Communication Pattern
- The GUI communicates with the business logic via the `LocalService` bridge.
- No internal web servers, localhost ports, or HTTP calls are used.
- All database operations are handled within direct service calls.

## Startup Flow
1. **Entry Point** (`run.py` -> `app.main.main`)
2. **Setup Logging**
3. **Database Initialization** (Migrations & Bootstrap seeding)
4. **Initialize QApplication**
5. **Show Splash Screen** (Company branding)
6. **Apply Theme and UI Configuration**
7. **Instantiate MainWindow**
8. **Show MainWindow**: Splash screen closes.
9. **Login Flow**: Application blocks access until a valid login is performed (Bootstrap, Admin, or User).
