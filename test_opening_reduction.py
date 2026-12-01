
from app import app
from database import get_connection


# Google company ID
COMPANY_ID = 1

print("\n===== TEST 7: OPENING REDUCTION RESTRICTION =====")

# Connect to the database
connection = get_connection()
cursor = connection.cursor()

# Retrieve current company openings
cursor.execute("""
    SELECT name, openings
    FROM companies
    WHERE company_id = ?
""", (COMPANY_ID,))

company = cursor.fetchone()

if company is None:

    connection.close()
    raise SystemExit("TEST STOPPED: Google company not found.")

company_name = company[0]
original_openings = company[1]

# Count existing offers
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
    WHERE company_id = ?
    AND status = 'Offered'
""", (COMPANY_ID,))

offered_count = cursor.fetchone()[0]

connection.close()


# Verify the test conditions
if offered_count <= 0:

    raise SystemExit(
        "TEST STOPPED: Google must have at least one existing offer."
    )

if original_openings < offered_count:

    raise SystemExit(
        "TEST STOPPED: Existing offers already exceed openings."
    )


# Attempt to reduce openings below existing offers
attempted_openings = offered_count - 1

print(f"Company: {company_name}")
print(f"Original openings: {original_openings}")
print(f"Existing offers: {offered_count}")
print(f"Attempted new openings: {attempted_openings}")


# Submit the update request directly to Flask
with app.test_client() as client:

    response = client.post(
        f"/manager/update-openings/{COMPANY_ID}",
        data={
            "openings": str(attempted_openings)
        },
        follow_redirects=True
    )

    page = response.get_data(as_text=True)


# Check the database after the attempted update
connection = get_connection()
cursor = connection.cursor()

cursor.execute("""
    SELECT openings
    FROM companies
    WHERE company_id = ?
""", (COMPANY_ID,))

updated_company = cursor.fetchone()

# Check that the offers were not changed
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
    WHERE company_id = ?
    AND status = 'Offered'
""", (COMPANY_ID,))

updated_offers = cursor.fetchone()[0]

connection.close()


# Verify the result
if (
    response.status_code == 200
    and "Openings cannot be less than" in page
    and updated_company is not None
    and updated_company[0] == original_openings
    and updated_offers == offered_count
):

    print("\nPASSED: Opening reduction was refused.")

    print("PASSED: Original openings remained unchanged.")

    print("PASSED: Existing offers remained unchanged.")

    print("\nTEST 7 PASSED!")

else:

    print("\nTEST 7 FAILED!")

    print("Please check the update-openings functionality.")


print("\n===== TESTING COMPLETED =====")
