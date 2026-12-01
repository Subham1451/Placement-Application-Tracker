
from app import app
from database import get_connection


# Count applications before and after testing
def count_applications():

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM applications
    """)

    total = cursor.fetchone()[0]

    connection.close()

    return total


# Check whether the expected error appears
def check_test(test_name, response, expected_message):

    page = response.get_data(as_text=True)

    if (
        response.status_code == 200
        and expected_message in page
    ):

        print(f"PASSED: {test_name}")

    else:

        print(f"FAILED: {test_name}")
        print("Expected:", expected_message)
        print("HTTP Status:", response.status_code)


# Record the initial application count
initial_count = count_applications()

print("\n===== INVALID INPUT TESTING =====\n")


with app.test_client() as client:

    # TEST 1: Empty company form

    response = client.post(
        "/manager",
        data={
            "name": "",
            "role": "",
            "openings": ""
        },
        follow_redirects=True
    )

    check_test(
        "Empty company form",
        response,
        "Please fill in all the fields."
    )


    # TEST 2: Missing company name

    response = client.post(
        "/manager",
        data={
            "name": "",
            "role": "Data Analyst",
            "openings": "5"
        },
        follow_redirects=True
    )

    check_test(
        "Missing company name",
        response,
        "Please fill in all the fields."
    )


    # TEST 3: Negative openings

    response = client.post(
        "/manager",
        data={
            "name": "Test Company",
            "role": "Data Analyst",
            "openings": "-5"
        },
        follow_redirects=True
    )

    check_test(
        "Negative openings",
        response,
        "Openings cannot be negative."
    )


    # TEST 4: Non-numeric openings

    response = client.post(
        "/manager",
        data={
            "name": "Test Company",
            "role": "Data Analyst",
            "openings": "abc"
        },
        follow_redirects=True
    )

    check_test(
        "Non-numeric openings",
        response,
        "Please enter a valid number of openings."
    )


    # TEST 5: Missing student information

    response = client.post(
        "/student/apply",
        data={
            "student_name": "",
            "roll_no": "DS999",
            "company_id": "1"
        },
        follow_redirects=True
    )

    check_test(
        "Missing student name",
        response,
        "Please enter your name and roll number."
    )


    # TEST 6: Invalid company ID

    response = client.post(
        "/student/apply",
        data={
            "student_name": "Test Student",
            "roll_no": "DS999",
            "company_id": "abc"
        },
        follow_redirects=True
    )

    check_test(
        "Invalid company ID",
        response,
        "Please select a valid company."
    )


    # TEST 7: Non-existent company ID

    response = client.post(
        "/student/apply",
        data={
            "student_name": "Test Student",
            "roll_no": "DS999",
            "company_id": "999999"
        },
        follow_redirects=True
    )

    check_test(
        "Non-existent company",
        response,
        "The selected company does not exist."
    )


# Check application records after testing
final_count = count_applications()

print("\n===== DATABASE CHECK =====")

if initial_count == final_count:

    print("PASSED: No unwanted applications were added.")

else:

    print("FAILED: Application count changed.")

print("\n===== TESTING COMPLETED =====")
