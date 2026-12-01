
from database import get_connection


print("\n===== TEST 8: DATABASE PERSISTENCE =====")


# Connect to the existing database
connection = get_connection()
cursor = connection.cursor()


# TEST 1: Check database integrity
cursor.execute("PRAGMA integrity_check")

integrity_result = cursor.fetchone()[0]

print("\nDatabase integrity:", integrity_result)


# TEST 2: Count registered companies
cursor.execute("""
    SELECT COUNT(*)
    FROM companies
""")

company_count = cursor.fetchone()[0]


# TEST 3: Count student applications
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
""")

application_count = cursor.fetchone()[0]


# TEST 4: Display saved companies
cursor.execute("""
    SELECT company_id, name, role, openings
    FROM companies
    ORDER BY company_id
""")

companies = cursor.fetchall()


# TEST 5: Display saved applications
cursor.execute("""
    SELECT
        a.app_id,
        a.student_name,
        a.roll_no,
        c.name,
        a.status

    FROM applications AS a

    JOIN companies AS c
    ON a.company_id = c.company_id

    ORDER BY a.app_id
""")

applications = cursor.fetchall()


connection.close()


# DISPLAY THE RESULTS

print("\n===== SAVED COMPANIES =====")

for company in companies:

    print(
        f"ID: {company[0]} | "
        f"Company: {company[1]} | "
        f"Role: {company[2]} | "
        f"Openings: {company[3]}"
    )


print("\n===== SAVED APPLICATIONS =====")

for application in applications:

    print(
        f"Application No: {application[0]} | "
        f"Student: {application[1]} | "
        f"Roll No: {application[2]} | "
        f"Company: {application[3]} | "
        f"Status: {application[4]}"
    )


print("\n===== FINAL COUNTS =====")

print("Total companies:", company_count)

print("Total applications:", application_count)


# CHECK THE RESULT

if (
    integrity_result == "ok"
    and company_count == 4
    and application_count == 3
):

    print("\nTEST 8 PASSED!")

    print("Database records are preserved.")

else:

    print("\nTEST 8 NEEDS ATTENTION.")

    print("Please check the database records.")

print("\n===== TESTING COMPLETED =====")
