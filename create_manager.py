
import re
import sqlite3
from getpass import getpass

from database import create_tables, get_connection
from werkzeug.security import generate_password_hash


# Maximum number of Manager accounts
MAX_MANAGERS = 2


def create_manager():

    print("\n======================================")
    print("     AUTHORISED MANAGER ACCOUNT SETUP")
    print("======================================\n")

    # Make sure the database and users table exist.
    create_tables()

    # Collect Manager information.
    full_name = input("Enter Manager's full name: ").strip()

    email = input("Enter Manager's email: ").strip().lower()

    if not full_name:
        print("\nError: Name cannot be empty.")
        return

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        print("\nError: Please enter a valid email address.")
        return

    # Password is hidden while typing.
    password = getpass("Create Manager password: ")

    confirm_password = getpass("Confirm Manager password: ")

    if len(password) < 12:
        print("\nError: Password must contain at least 12 characters.")
        return

    if password != confirm_password:
        print("\nError: Passwords do not match.")
        return

    # Generate a secure password hash.
    password_hash = generate_password_hash(password)

    connection = get_connection()

    try:

        # Lock the database while checking the Manager limit.
        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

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

        # Check existing Manager accounts.
        cursor.execute("""
            SELECT COUNT(*)
            FROM users
            WHERE role = 'manager'
        """)

        manager_count = cursor.fetchone()[0]

        if manager_count >= MAX_MANAGERS:

            connection.rollback()

            print("\nAccess denied: Two Manager accounts already exist.")

            return

        # Create Manager account.
        cursor.execute("""
            INSERT INTO users (
                full_name,
                roll_no,
                email,
                password_hash,
                role
            )

            VALUES (?, NULL, ?, ?, 'manager')

        """, (
            full_name,
            email,
            password_hash
        ))

        connection.commit()

        print("\n======================================")
        print("    MANAGER ACCOUNT CREATED!")
        print("======================================")
        print(f"Name: {full_name}")
        print(f"Email: {email}")
        print(f"Manager accounts created: {manager_count + 1}/2")
        print("Password stored securely as a hash.")
        print("======================================\n")

    except sqlite3.IntegrityError as error:

        connection.rollback()

        print("\nAccount creation failed.")
        print("Reason:", error)

    except sqlite3.Error as error:

        connection.rollback()

        print("\nDatabase error:", error)

    finally:

        connection.close()


if __name__ == "__main__":

    create_manager()
