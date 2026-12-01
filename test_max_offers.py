
from app import app
from database import get_connection


# Company selected for testing
COMPANY_ID = 1

# Temporary student details
TEST_STUDENT_NAME = "Maximum Offer Test"
TEST_ROLL_NO = "TESTMAX001"

original_openings = None
initial_offers = None


# -------------------------------------
# CHECK COMPANY AND EXISTING OFFERS
# -------------------------------------

connection = get_connection()
cursor = connection.cursor()

cursor.execute("""
    SELECT name, role, openings
    FROM companies
    WHERE company_id = ?
""", (COMPANY_ID,))

company = cursor.fetchone()

if company is None:

    connection.close()
    raise SystemExit("TEST FAILED: Company not found.")


company_name = company[0]
original_openings = company[2]

# Count offers already issued
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
    WHERE company_id = ?
    AND status = 'Offered'
""", (COMPANY_ID,))

initial_offers = cursor.fetchone()[0]

# Check whether the temporary roll number already exists
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
    WHERE roll_no = ?
""", (TEST_ROLL_NO,))

test_roll_exists = cursor.fetchone()[0]

connection.close()


# -------------------------------------
# VALIDATE TEST CONDITIONS
# -------------------------------------

if test_roll_exists > 0:

    raise SystemExit(
        "TEST STOPPED: TESTMAX001 already exists. "
        "Please investigate before running again."
    )


if initial_offers <= 0:

    raise SystemExit(
        "TEST STOPPED: Google needs at least one existing offer."
    )


if original_openings < initial_offers:

    raise SystemExit(
        "TEST STOPPED: Existing offers already exceed openings."
    )


print("\n===== TEST 6: MAXIMUM OFFER RESTRICTION =====")

print(f"Company: {company_name}")
print(f"Original openings: {original_openings}")
print(f"Existing offers: {initial_offers}")


# -------------------------------------
# TEMPORARILY FILL ALL OPENINGS
# -------------------------------------

connection = get_connection()
cursor = connection.cursor()

cursor.execute("""
    UPDATE companies
    SET openings = ?
    WHERE company_id = ?
""", (initial_offers, COMPANY_ID))

connection.commit()
connection.close()

print("\nTemporary openings set equal to existing offers.")


try:

    # ---------------------------------
    # CREATE A TEMPORARY APPLICATION
    # ---------------------------------

    with app.test_client() as client:

        response = client.post(
            "/student/apply",
            data={
                "student_name": TEST_STUDENT_NAME,
                "roll_no": TEST_ROLL_NO,
                "company_id": str(COMPANY_ID)
            },
            follow_redirects=True
        )

        # Retrieve the temporary application
        connection = get_connection()
        cursor = connection.cursor()

        cursor.execute("""
            SELECT app_id, status
            FROM applications
            WHERE company_id = ?
            AND roll_no = ?
        """, (COMPANY_ID, TEST_ROLL_NO))

        test_application = cursor.fetchone()

        connection.close()

        if test_application is None:

            print("\nTEST FAILED: Temporary application was not created.")

        else:

            app_id = test_application[0]

            print("Temporary application created.")


            # -----------------------------
            # SHORTLIST THE TEST STUDENT
            # -----------------------------

            client.post(
                f"/manager/update-status/{app_id}",
                data={
                    "new_status": "Shortlisted"
                },
                follow_redirects=True
            )

            # Check current status
            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute("""
                SELECT status
                FROM applications
                WHERE app_id = ?
            """, (app_id,))

            current_status = cursor.fetchone()

            connection.close()


            if current_status is None or current_status[0] != "Shortlisted":

                print("TEST FAILED: Could not shortlist test application.")

            else:

                print("Temporary application shortlisted.")


                # -----------------------------
                # ATTEMPT AN ADDITIONAL OFFER
                # -----------------------------

                response = client.post(
                    f"/manager/update-status/{app_id}",
                    data={
                        "new_status": "Offered"
                    },
                    follow_redirects=True
                )

                page = response.get_data(as_text=True)

                # Check whether the status remained unchanged
                connection = get_connection()
                cursor = connection.cursor()

                cursor.execute("""
                    SELECT status
                    FROM applications
                    WHERE app_id = ?
                """, (app_id,))

                final_status = cursor.fetchone()

                connection.close()


                if (
                    "Cannot issue another offer." in page
                    and final_status is not None
                    and final_status[0] == "Shortlisted"
                ):

                    print("\nTEST 6 PASSED!")

                    print(
                        "The additional offer was correctly refused."
                    )

                    print(
                        "The application remained Shortlisted."
                    )

                else:

                    print("\nTEST 6 FAILED!")

                    print("The offer restriction did not work correctly.")


finally:

    # ---------------------------------
    # RESTORE ORIGINAL DATABASE VALUES
    # ---------------------------------

    connection = get_connection()
    cursor = connection.cursor()

    # Remove only our temporary test application
    cursor.execute("""
        DELETE FROM applications
        WHERE company_id = ?
        AND roll_no = ?
    """, (COMPANY_ID, TEST_ROLL_NO))

    # Restore original company openings
    cursor.execute("""
        UPDATE companies
        SET openings = ?
        WHERE company_id = ?
    """, (original_openings, COMPANY_ID))

    # Reset the application sequence to the highest
    # remaining application ID, avoiding a test-number gap
    cursor.execute("""
        UPDATE sqlite_sequence
        SET seq = (
            SELECT COALESCE(MAX(app_id), 0)
            FROM applications
        )
        WHERE name = 'applications'
    """)

    connection.commit()

    # Verify restored openings
    cursor.execute("""
        SELECT openings
        FROM companies
        WHERE company_id = ?
    """, (COMPANY_ID,))

    restored_openings = cursor.fetchone()[0]

    # Verify the original offers remain unchanged
    cursor.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE company_id = ?
        AND status = 'Offered'
    """, (COMPANY_ID,))

    restored_offers = cursor.fetchone()[0]

    # Verify temporary record is removed
    cursor.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE company_id = ?
        AND roll_no = ?
    """, (COMPANY_ID, TEST_ROLL_NO))

    remaining_test_records = cursor.fetchone()[0]

    connection.close()


    print("\n===== CLEANUP RESULTS =====")

    print(f"Original openings restored: {restored_openings}")

    print(f"Original offers retained: {restored_offers}")

    if (
        restored_openings == original_openings
        and restored_offers == initial_offers
        and remaining_test_records == 0
    ):

        print("Cleanup successful!")

        print("All original application records are preserved.")

    else:

        print("WARNING: Please verify the database restoration.")
