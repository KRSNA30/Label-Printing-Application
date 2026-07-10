# Database Schema

The application uses SQLite as its primary data store. The schema is managed via SQLAlchemy ORM models.

## Tables

### 1. `roles`
Stores user roles (e.g., admin, standard, bootstrap).
- `id`: Primary Key (Integer)
- `name`: Unique role name (String 50)
- `description`: Optional description

### 2. `permissions`
Global list of system permissions.
- `id`: Primary Key (Integer)
- `code`: Unique permission code (String 100)
- `description`: Optional description

### 3. `role_permissions`
Many-to-Many mapping between roles and permissions.
- `id`: Primary Key (Integer)
- `role_id`: FK to `roles`
- `permission_id`: FK to `permissions`

### 4. `users`
System user accounts.
- `id`: Primary Key (Integer)
- `username`: Unique username (String 100)
- `password_hash`: Argon2 hashed password
- `password_salt`: Password salt
- `hash_algorithm`: Default is "argon2"
- `role_id`: FK to `roles`
- `is_active`: Boolean
- `is_locked`: Boolean (Account lockout status)
- `is_bootstrap`: Boolean (Flag for the initial setup account)
- `is_obsolete`: Boolean (Flag for deprecated/hidden users)
- `failed_login_count`: Integer
- `locked_until`: DateTime

### 5. `uploads`
Tracks Excel/CSV file ingestions.
- `id`: Primary Key (Integer)
- `user_id`: FK to `users`
- `filename`: Original filename
- `file_path`: Local path to the archived file
- `file_type`: xlsx, xls, or csv
- `total_rows`: Total records found
- `passed_rows`: Valid records
- `failed_rows`: Invalid records
- `validation_status`: pending, passed, failed

### 6. `validation_results`
Detailed errors for each failed row in an upload.
- `id`: Primary Key (Integer)
- `upload_id`: FK to `uploads`
- `row_number`: CSV/Excel row index
- `column_name`: Name of the failing column
- `error_description`: Detailed validation error message

### 7. `print_jobs`
Metadata for label printing operations.
- `id`: Primary Key (Integer)
- `user_id`: FK to `users`
- `upload_id`: FK to `uploads`
- `status`: pending, printing, success, failed, cancelled
- `total_records`: Number of labels to print
- `printed_count`: Number of successfully sent labels
- `printer_name`: Destination Windows printer

### 8. `print_history`
Granular record of every label sent to the spooler.
- `id`: Primary Key (Integer)
- `print_job_id`: FK to `print_jobs`
- `record_number`: Index within the job
- `prn_payload`: The RAW PRN command sent
- `status`: success, failed

### 9. `system_settings`
Persistent key-value pairs for application state.
- `key`: Unique setting key
- `value`: Text value
- `description`: Optional description
