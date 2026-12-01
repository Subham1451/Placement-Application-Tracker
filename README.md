

# Placement Application Tracker

A web-based Placement Application Tracking System developed using Python, Flask, SQLite, HTML and CSS.

The system provides separate portals for students and placement managers to manage placement applications, monitor application progress and generate placement summary reports.

## Features

### Student Portal
- Student registration and login.
- Secure password hashing.
- View available companies and job openings.
- Apply for placement opportunities.
- View personal application records and status.

### Manager Portal
- Restricted manager login.
- Add companies and manage job openings.
- Update application statuses.
- Monitor student applications.
- Access placement summary reports.

### Application Management
- Prevents duplicate applications by the same student to the same company.
- Supports status progression: Applied, Shortlisted, Offered and Rejected.
- Prevents offers from exceeding available openings.
- Prevents reducing openings below existing offers.

### Security and Exception Handling
- Role-based access control.
- Password hashing.
- CSRF protection using Flask-WTF.
- Session-based authentication.
- Database exception handling and application error logging.

## Technology Stack
- Python
- Flask
- SQLite
- HTML
- CSS
- Flask-WTF

## Installation and Setup

1. Clone this repository:

   ```bash
   git clone https://github.com/Subham1451/Placement-Application-Tracker.git
   ```

2. Open the project folder:

   ```bash
   cd Placement-Application-Tracker
   ```

3. Create a virtual environment:

   ```bash
   python -m venv .venv
   ```

4. Activate it on Windows:

   ```bash
   .venv\Scripts\activate
   ```

5. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

6. Initialize the database:

   ```bash
   python database.py
   ```

7. Start the application:

   ```bash
   python app.py
   ```

8. Open your browser:

   http://127.0.0.1:5000

## Manager Account Setup

Manager accounts are created through the restricted manager account creation script:

```bash
python create_manager.py
```

Public manager registration is not available.

## Testing

The project includes separate test scripts for database functionality, input validation, status progression, offer limits, opening restrictions, database persistence and summary accuracy.

Run individual test scripts using Python.

## Security Note

The local SQLite database, Flask secret key, logs, backups and environment-specific files are excluded from the public repository.

## Author

Subham Narayan Pattnayak

# Placement-Application-Tracker
A Flask-based Placement Application Tracking System with student and manager portals, SQLite database, authentication and placement reports.

