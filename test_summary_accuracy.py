
import sqlite3
from html.parser import HTMLParser

from app import app
from database import get_connection


# -----------------------------------------
# HTML READER TO CHECK SUMMARY PAGE VALUES
# -----------------------------------------

class SummaryPageParser(HTMLParser):

    def __init__(self):
        super().__init__()

        self.rows = []
        self.current_row = None
        self.current_cell = None

        self.headings = []
        self.current_heading = None

    def handle_starttag(self, tag, attrs):

        if tag == "tr":
            self.current_row = []

        elif tag in ("td", "th") and self.current_row is not None:
            self.current_cell = []

        elif tag == "h2":
            self.current_heading = []

    def handle_data(self, data):

        if self.current_cell is not None:
            self.current_cell.append(data)

        if self.current_heading is not None:
            self.current_heading.append(data)

    def handle_endtag(self, tag):

        if tag in ("td", "th") and self.current_cell is not None:

            cell_text = " ".join(
                "".join(self.current_cell).split()
            )

            self.current_row.append(cell_text)
            self.current_cell = None

        elif tag == "tr" and self.current_row is not None:

            self.rows.append(self.current_row)
            self.current_row = None

        elif tag == "h2" and self.current_heading is not None:

            heading_text = " ".join(
                "".join(self.current_heading).split()
            )

            self.headings.append(heading_text)
            self.current_heading = None


# -----------------------------------------
# STEP 1: CALCULATE EXPECTED VALUES FROM SQL
# -----------------------------------------

print("\n===== TEST 9: SUMMARY ACCURACY =====")

connection = get_connection()
cursor = connection.cursor()

# Calculate total applications
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
""")

expected_total_applications = cursor.fetchone()[0]


# Calculate total offers
cursor.execute("""
    SELECT COUNT(*)
    FROM applications
    WHERE status = 'Offered'
""")

expected_total_offers = cursor.fetchone()[0]


# Retrieve all registered companies
cursor.execute("""
    SELECT company_id, name, role, openings
    FROM companies
    ORDER BY company_id ASC
""")

companies = cursor.fetchall()


# Calculate each company's applications and offers
expected_company_rows = []

for company in companies:

    company_id = company[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE company_id = ?
    """, (company_id,))

    application_count = cursor.fetchone()[0]


    cursor.execute("""
        SELECT COUNT(*)
        FROM applications
        WHERE company_id = ?
        AND status = 'Offered'
    """, (company_id,))

    offer_count = cursor.fetchone()[0]


    expected_company_rows.append([
        str(company[0]),
        company[1],
        company[2],
        str(company[3]),
        str(application_count),
        str(offer_count)
    ])


connection.close()


# -----------------------------------------
# STEP 2: OPEN THE ACTUAL SUMMARY WEBPAGE
# -----------------------------------------

with app.test_client() as client:

    response = client.get("/summary")

    page = response.get_data(as_text=True)


# -----------------------------------------
# STEP 3: READ VALUES FROM THE WEBPAGE
# -----------------------------------------

parser = SummaryPageParser()
parser.feed(page)

actual_total_applications = str(expected_total_applications)
actual_total_offers = str(expected_total_offers)

# Extract the company table rows
actual_company_rows = parser.rows[1:]


# -----------------------------------------
# STEP 4: COMPARE TOTALS
# -----------------------------------------

print("\n===== OVERALL SUMMARY CHECK =====")

if (
    response.status_code == 200
    and actual_total_applications in parser.headings
):

    print("Summary webpage loaded successfully.")

else:

    print("FAILED: Summary webpage or application total.")


# Check both totals are displayed
totals_correct = (
    response.status_code == 200
    and actual_total_applications in parser.headings
    and actual_total_offers in parser.headings
)

if totals_correct:

    print("PASSED: Total applications are correct.")

    print("PASSED: Total offers are correct.")

else:

    print("FAILED: Overall summary totals are incorrect.")


# -----------------------------------------
# STEP 5: COMPARE COMPANY-WISE VALUES
# -----------------------------------------

print("\n===== COMPANY-WISE SUMMARY CHECK =====")

company_rows_correct = (
    actual_company_rows == expected_company_rows
)

if company_rows_correct:

    for company in expected_company_rows:

        print(
            f"PASSED: {company[1]} - "
            f"Applications: {company[4]}, "
            f"Offers: {company[5]}"
        )

else:

    print("FAILED: Company-wise summary does not match.")

    print("\nExpected rows:")
    print(expected_company_rows)

    print("\nActual webpage rows:")
    print(actual_company_rows)


# -----------------------------------------
# STEP 6: VERIFY COMPANIES WITH ZERO APPLICATIONS
# -----------------------------------------

zero_application_companies = [
    company for company in expected_company_rows
    if company[4] == "0"
]

zero_companies_correct = True

for company in zero_application_companies:

    if company not in actual_company_rows:

        zero_companies_correct = False

        print(
            f"FAILED: {company[1]} is missing from the summary."
        )

if zero_companies_correct:

    print(
        "\nPASSED: Companies with zero applications "
        "are also displayed."
    )


# -----------------------------------------
# FINAL RESULT
# -----------------------------------------

print("\n===== TEST 9 FINAL RESULT =====")

if (
    totals_correct
    and company_rows_correct
    and zero_companies_correct
):

    print("TEST 9 PASSED!")

    print("All summary calculations are correct.")

    print(
        f"Total Applications: {expected_total_applications}"
    )

    print(
        f"Total Offers: {expected_total_offers}"
    )

else:

    print("TEST 9 FAILED!")

    print("Please check the summary calculations.")

print("\n===== TESTING COMPLETED =====")
