
from app import app
from database import get_connection


# Find one application of a particular status
def find_application(status):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT app_id, status
        FROM applications
        WHERE status = ?
        ORDER BY app_id ASC
        LIMIT 1
    """, (status,))

    application = cursor.fetchone()

    connection.close()

    return application


# Check the current status of an application
def get_current_status(app_id):

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT status
        FROM applications
        WHERE app_id = ?
    """, (app_id,))

    result = cursor.fetchone()

    connection.close()

    return result[0] if result else None


print("\n===== TEST 5: FORWARD-ONLY STATUS MOVEMENT =====\n")

# Find existing Offered and Rejected applications
offered_application = find_application("Offered")
rejected_application = find_application("Rejected")

test_cases = []

if offered_application:

    test_cases.append((
        "Offered cannot move backwards",
        offered_application,
        "Shortlisted"
    ))

else:

    print("SKIPPED: No Offered application found.")


if rejected_application:

    test_cases.append((
        "Rejected cannot move backwards",
        rejected_application,
        "Shortlisted"
    ))

else:

    print("SKIPPED: No Rejected application found.")


if not test_cases:

    print("TEST 5 COULD NOT RUN: No suitable applications found.")

else:

    passed = 0
    failed = 0

    # Test the actual Flask backend
    with app.test_client() as client:

        for test_name, application, new_status in test_cases:

            app_id = application[0]
            old_status = application[1]

            # Attempt an invalid status movement
            response = client.post(
                f"/manager/update-status/{app_id}",
                data={
                    "new_status": new_status
                },
                follow_redirects=True
            )

            page = response.get_data(as_text=True)

            # Verify the database remains unchanged
            actual_status = get_current_status(app_id)

            if (
                response.status_code == 200
                and "Invalid status movement:" in page
                and actual_status == old_status
            ):

                print(f"PASSED: {test_name}")
                print(f"Current status remains: {actual_status}\n")

                passed += 1

            else:

                print(f"FAILED: {test_name}")
                print(f"Expected status: {old_status}")
                print(f"Actual status: {actual_status}\n")

                failed += 1

    print("===== TEST 5 RESULTS =====")

    print(f"Passed: {passed}")
    print(f"Failed: {failed}")

    if failed == 0 and passed == len(test_cases):

        print("\nTEST 5 PASSED!")

        print("Backward status movements are prevented.")

    else:

        print("\nTEST 5 FAILED!")

        print("Please investigate the failed test.")
