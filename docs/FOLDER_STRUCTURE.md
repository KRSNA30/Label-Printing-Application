# Folder Structure

```
Label-Printing-Application/
├── app/                        # Application source code
│   ├── auth/                   # Authentication & Session logic
│   ├── database/               # Database models, engine & seeding
│   ├── schemas/                # Pydantic models for data validation
│   ├── services/               # Business logic services
│   ├── ui/                     # PyQt6 GUI components
│   │   ├── dialogs/            # Modal windows (Login, Users, Logs)
│   │   ├── widgets/            # Custom reusable widgets
│   │   ├── workers/            # QThread workers for background tasks
│   │   ├── direct_service.py   # Direct interface between UI and Services
│   │   └── main_window.py      # Primary application window
│   ├── utils/                  # Utility functions (logging, paths)
│   └── main.py                 # Application startup logic
├── assets/                     # Packaged image assets
├── config/                     # Configuration settings
├── docs/                       # Technical documentation
├── logs/                       # Application runtime logs
├── tests/                      # Unit and integration tests
├── uploads/                    # Temporary storage for uploaded files
├── run.py                      # Launcher script
├── requirements.txt            # Python dependencies
└── LabelPrintApplication.spec  # PyInstaller build specification
```

## Description of Key Directories

- **app/services/**: The core of the application where all printing, validation, and user management logic resides.
- **app/ui/direct_service.py**: Replaces the previous API-based communication with direct function calls to the service layer.
- **assets/**: Contains logo files bundled into the executable.
- **application.db**: Local SQLite database (created on first run).
