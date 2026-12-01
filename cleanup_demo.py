
import sqlite3

# Connect to the project database
connection = sqlite3.connect("placement_tracker.db")

# Enable foreign key checking
connection.execute("PRAGMA foreign_keys = ON")

cursor = connection.cursor()

# IDs of the duplicate demonstration companies
duplicate_ids = (5, 6)

try:

    # Start a transaction
    connection.execute("BEGIN IMMEDIATE")

    for company_id in duplicate_ids:

        # Check company details
        cursor.execute("""
            SELECT name, role
            FROM companies
            WHERE company_id = ?
        """, (company_id,))

        company = cursor.fetchone()

        if company is None:
            print(f"Company ID {company_id} not found.")
            continue

        # Verify the company is the intended duplicate
        if (
            company[0].strip().casefold() != "google"
            or company[1].strip().casefold() != "data analyst"
        ):
            print(f"Company ID {company_id} was not deleted.")
            continue

        # Check whether applications are linked
        cursor.execute("""
            SELECT COUNT(*)
            FROM applications
            WHERE company_id = ?
        """, (company_id,))

        application_count = cursor.fetchone()[0]

        if application_count > 0:

            print(
                f"Company ID {company_id} was not deleted "
                "because applications are linked to it."
            )

        else:

            cursor.execute("""
                DELETE FROM companies
                WHERE company_id = ?
            """, (company_id,))

            print(f"Duplicate company ID {company_id} deleted.")

    connection.commit()

    print("\nDatabase cleanup completed successfully!")

except sqlite3.Error as error:

    connection.rollback()

    print("Database cleanup failed:", error)

finally:

    connection.close()
