
import sqlite3

# Connect to our existing database
connection = sqlite3.connect("placement_tracker.db")

# Create a cursor to execute SQL commands
cursor = connection.cursor()

# Check how many companies already exist
cursor.execute("SELECT COUNT(*) FROM companies")
total_companies = cursor.fetchone()[0]

# Add sample companies only if the table is empty
if total_companies == 0:

    sample_companies = [
        ("Google", "Data Analyst", 5),
        ("TCS", "Python Developer", 10),
        ("Deloitte", "Business Analyst", 3)
    ]

    cursor.executemany("""
        INSERT INTO companies (name, role, openings)
        VALUES (?, ?, ?)
    """, sample_companies)

    connection.commit()

    print("Sample companies added successfully!")

else:
    print("Companies already exist. No duplicates added.")

# Retrieve all companies
cursor.execute("""
    SELECT company_id, name, role, openings
    FROM companies
""")

companies = cursor.fetchall()

print("\n===== COMPANY DETAILS =====")

for company in companies:
    print(f"ID: {company[0]}")
    print(f"Name: {company[1]}")
    print(f"Role: {company[2]}")
    print(f"Openings: {company[3]}")
    print("---------------------------")

# Close the connection
connection.close()
