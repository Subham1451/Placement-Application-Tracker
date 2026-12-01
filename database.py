
import sqlite3
from pathlib import Path


# ==========================================
# 1. DATABASE CONFIGURATION
# ==========================================

BASE_DIR = Path(__file__).resolve().parent

# Always use the database located beside this file.
DB_NAME = str(BASE_DIR / "placement_tracker.db")


# ==========================================
# 2. DATABASE CONNECTION
# ==========================================

def get_connection():

    connection = None

    try:

        connection = sqlite3.connect(
            DB_NAME,
            timeout=15
        )

        # Enable foreign key checking.
        connection.execute("PRAGMA foreign_keys = ON")

        return connection

    except sqlite3.Error:

        # Close a partially created connection if setup fails.
        if connection is not None:
            connection.close()

        raise


# ==========================================
# 3. CREATE AND UPDATE DATABASE TABLES
# ==========================================

def create_tables():

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        # ----------------------------------
        # COMPANIES TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS companies (

                company_id INTEGER PRIMARY KEY AUTOINCREMENT,

                name TEXT NOT NULL,

                role TEXT NOT NULL,

                openings INTEGER NOT NULL
                    CHECK (openings >= 0)
            )
        """)

        # ----------------------------------
        # USERS TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (

                user_id INTEGER PRIMARY KEY AUTOINCREMENT,

                full_name TEXT NOT NULL,

                roll_no TEXT COLLATE NOCASE,

                email TEXT NOT NULL COLLATE NOCASE UNIQUE,

                password_hash TEXT NOT NULL,

                role TEXT NOT NULL
                    CHECK (role IN ('student', 'manager')),

                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1)),

                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                CHECK (
                    (
                        role = 'student'
                        AND roll_no IS NOT NULL
                        AND TRIM(roll_no) <> ''
                    )
                    OR
                    (
                        role = 'manager'
                        AND roll_no IS NULL
                    )
                )
            )
        """)

        # ----------------------------------
        # UNIQUE STUDENT ROLL NUMBER
        # ----------------------------------

        cursor.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_users_student_roll_no

            ON users(roll_no COLLATE NOCASE)

            WHERE role = 'student'
        """)

        # ----------------------------------
        # APPLICATIONS TABLE
        # ----------------------------------

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS applications (

                app_id INTEGER PRIMARY KEY AUTOINCREMENT,

                company_id INTEGER NOT NULL,

                student_name TEXT NOT NULL,

                roll_no TEXT NOT NULL,

                status TEXT NOT NULL DEFAULT 'Applied'
                    CHECK (status IN (
                        'Applied',
                        'Shortlisted',
                        'Offered',
                        'Rejected'
                    )),

                applied_on TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,

                user_id INTEGER,

                UNIQUE (company_id, roll_no),

                FOREIGN KEY (company_id)
                    REFERENCES companies(company_id),

                FOREIGN KEY (user_id)
                    REFERENCES users(user_id)
                    ON DELETE SET NULL
            )
        """)

        # ----------------------------------
        # MIGRATE EXISTING APPLICATIONS
        # ----------------------------------

        cursor.execute("PRAGMA table_info(applications)")

        existing_columns = {
            column[1] for column in cursor.fetchall()
        }

        # Add user_id without deleting old application records.

        if "user_id" not in existing_columns:

            cursor.execute("""
                ALTER TABLE applications

                ADD COLUMN user_id INTEGER
                REFERENCES users(user_id)
                ON DELETE SET NULL
            """)

        # ----------------------------------
        # APPLICATION INDEXES
        # ----------------------------------

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_applications_user_id

            ON applications(user_id)
        """)

        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            idx_applications_roll_no

            ON applications(roll_no)
        """)

        # ----------------------------------
        # DATABASE-LEVEL MANAGER LIMIT
        # ----------------------------------

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS
            enforce_max_two_managers_insert

            BEFORE INSERT ON users

            WHEN NEW.role = 'manager'

            BEGIN

                SELECT RAISE(
                    ABORT,
                    'Maximum of two Manager accounts allowed.'
                )

                WHERE (
                    SELECT COUNT(*)
                    FROM users
                    WHERE role = 'manager'
                ) >= 2;

            END;
        """)

        cursor.execute("""
            CREATE TRIGGER IF NOT EXISTS
            enforce_max_two_managers_update

            BEFORE UPDATE OF role ON users

            WHEN NEW.role = 'manager'
                 AND OLD.role <> 'manager'

            BEGIN

                SELECT RAISE(
                    ABORT,
                    'Maximum of two Manager accounts allowed.'
                )

                WHERE (
                    SELECT COUNT(*)
                    FROM users
                    WHERE role = 'manager'
                ) >= 2;

            END;
        """)

        # Save all database changes.

        connection.commit()

        print("Database and tables created/updated successfully!")

    except sqlite3.Error:

        # Cancel any incomplete changes.

        if connection is not None:
            connection.rollback()

        raise

    finally:

        # Always close the connection.

        if connection is not None:
            connection.close()


# ==========================================
# 4. RUN DATABASE SETUP DIRECTLY
# ==========================================

if __name__ == "__main__":

    create_tables()
