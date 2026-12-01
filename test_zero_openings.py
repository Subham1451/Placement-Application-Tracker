
from app import app
from database import get_connection

# Find the Infosys company
connection = get_connection()
cursor = connection.cursor()

cursor.execute("""
    SELECT company_id, openings
    FROM companies
    WHERE name = 'Infosys'
    AND role = 'Data Analyst'
    ORDER BY company_id
    LIMIT 1
""")

company = cursor.fetchone()

if company is None:
    print("TEST FAILED: Infosys was not found.")

else:

    company_id = company[0]
    openings = company[1]

    if openings != 0:

        print("TEST FAILED: Infosys openings are not zero.")

    else:

        # Count applications before the test
        cursor.execute("""
            SELECT COUNT(*)
            FROM applications
            WHERE company_id = ?
        """, (company_id,))

        before_count = cursor.fetchone()[0]

        connection.close()

        # Submit an application directly to Flask
        with app.test_client() as client:

            response = client.post(
                "/student/apply",
                data={
                    "student_name": "Rahul Sharma",
                    "roll_no": "DS101",
                    "company_id": str(company_id)
                },
                follow_redirects=True
            )

            page = response.get_data(as_text=True)

        # Check the database after the test
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT COUNT(*)
            FROM applications
            WHERE company_id = ?
        """, (company_id,))

        after_count = cursor.fetchone()[0]

        connection.close()

        # Verify the result
        if (
            "This company currently has no openings." in page
            and before_count == after_count
        ):

            print("TEST 3 PASSED!")
            print("Application was correctly refused.")
            print("No new application was added.")

        else:

            print("TEST 3 FAILED!")
            print("Please check the application and database.")
