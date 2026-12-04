
import os
import re
import secrets
import sqlite3
import logging

from pathlib import Path
from functools import wraps
from logging.handlers import RotatingFileHandler

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    g,
    abort
)

from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from flask_wtf.csrf import CSRFProtect, CSRFError

from database import get_connection, create_tables


# ==================================================
# 1. APPLICATION CONFIGURATION
# ==================================================

BASE_DIR = Path(__file__).resolve().parent

INSTANCE_DIR = BASE_DIR / "instance"
INSTANCE_DIR.mkdir(exist_ok=True)

SECRET_KEY_FILE = INSTANCE_DIR / "flask_secret_key.txt"


def get_secret_key():

    try:

        environment_key = os.environ.get("FLASK_SECRET_KEY")

        if environment_key:
            return environment_key

        if SECRET_KEY_FILE.exists():

            existing_key = SECRET_KEY_FILE.read_text(
                encoding="utf-8"
            ).strip()

            if len(existing_key) >= 32:
                return existing_key

        new_key = secrets.token_hex(32)

        SECRET_KEY_FILE.write_text(
            new_key,
            encoding="utf-8"
        )

        return new_key

    except OSError:

        raise RuntimeError(
            "Could not read or create the Flask secret key file."
        )


app = Flask(__name__)

app.config.update(

    SECRET_KEY=get_secret_key(),

    SESSION_COOKIE_HTTPONLY=True,

    SESSION_COOKIE_SAMESITE="Lax",

    SESSION_COOKIE_SECURE=(
        os.environ.get("FLASK_HTTPS_ONLY", "0") == "1"
    ),

    SESSION_PERMANENT=False,

    WTF_CSRF_TIME_LIMIT=3600
)


# ==================================================
# 2. CENTRAL ERROR LOGGING
# ==================================================

LOG_FILE = INSTANCE_DIR / "placement_tracker.log"

file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=1_000_000,
    backupCount=3,
    encoding="utf-8"
)

file_handler.setLevel(logging.ERROR)

file_handler.setFormatter(
    logging.Formatter(
        "%(asctime)s | %(levelname)s | %(message)s"
    )
)

app.logger.addHandler(file_handler)
app.logger.setLevel(logging.INFO)


# ==================================================
# 3. CSRF PROTECTION
# ==================================================

csrf = CSRFProtect(app)


# ==================================================
# 4. INITIALISE DATABASE
# ==================================================

try:

    create_tables()

except sqlite3.Error:

    app.logger.exception(
        "Database initialisation failed."
    )

    raise


# ==================================================
# 5. COMMON ERROR RESPONSE
# ==================================================

def database_error_response(context, error):

    app.logger.error(
        context,
        exc_info=(
            type(error),
            error,
            error.__traceback__
        )
    )

    return render_template(
        "error.html",
        error_code=500,
        error_title="Database Error",
        error_message=(
            "We could not complete your request because "
            "of a database problem. Please try again later."
        )
    ), 500


# ==================================================
# 6. PREVENT CACHING OF PRIVATE PAGES
# ==================================================

@app.after_request
def prevent_sensitive_page_caching(response):

    if request.endpoint != "static":

        response.headers["Cache-Control"] = "no-store"

    return response


# ==================================================
# 7. AUTHENTICATION AND ROLE PROTECTION
# ==================================================

def get_current_user():

    user_id = session.get("user_id")

    if not user_id:
        return None

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                user_id,
                full_name,
                roll_no,
                email,
                role,
                is_active

            FROM users

            WHERE user_id = ?
        """, (user_id,))

        row = cursor.fetchone()

        if row is None or row[5] != 1:

            session.clear()

            return None

        return {

            "user_id": row[0],
            "full_name": row[1],
            "roll_no": row[2],
            "email": row[3],
            "role": row[4],
            "is_active": row[5]

        }

    finally:

        if connection is not None:
            connection.close()


def role_required(required_role):

    def decorator(view_function):

        @wraps(view_function)
        def wrapped_view(*args, **kwargs):

            user = get_current_user()

            if user is None:

                session.clear()

                if required_role == "student":

                    return redirect(
                        url_for("student_login")
                    )

                return redirect(
                    url_for("manager_login")
                )

            if user["role"] != required_role:

                abort(403)

            g.current_user = user

            return view_function(*args, **kwargs)

        return wrapped_view

    return decorator


def redirect_logged_in_user():

    user = get_current_user()

    if user is None:
        return None

    if user["role"] == "student":

        return redirect(
            url_for("student")
        )

    if user["role"] == "manager":

        return redirect(
            url_for("manager")
        )

    session.clear()

    return None


# ==================================================
# 8. PUBLIC HOMEPAGE
# ==================================================

@app.route("/")
def home():

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                c.company_id,
                c.name,
                c.role,
                c.openings,

                COUNT(a.app_id) AS total_applications,

                COALESCE(
                    SUM(
                        CASE
                            WHEN a.status = 'Offered' THEN 1
                            ELSE 0
                        END
                    ),
                    0
                ) AS total_offers

            FROM companies AS c

            LEFT JOIN applications AS a
                ON c.company_id = a.company_id

            GROUP BY
                c.company_id,
                c.name,
                c.role,
                c.openings

            ORDER BY c.company_id ASC
        """)

        company_summary = cursor.fetchall()

        cursor.execute("""
            SELECT
                COUNT(*),
                COALESCE(SUM(openings), 0)

            FROM companies
        """)

        company_totals = cursor.fetchone()

        total_companies = company_totals[0]
        total_openings = company_totals[1]

        cursor.execute("""
            SELECT
                COUNT(*),

                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'Offered' THEN 1
                            ELSE 0
                        END
                    ),
                    0
                )

            FROM applications
        """)

        application_totals = cursor.fetchone()

        total_applications = application_totals[0]
        total_offers = application_totals[1]

        companies = [
            (
                row[0],
                row[1],
                row[2],
                row[3]
            )
            for row in company_summary
        ]

        return render_template(
            "index.html",
            companies=companies,
            company_summary=company_summary,
            total_companies=total_companies,
            total_openings=total_openings,
            total_applications=total_applications,
            total_offers=total_offers
        )

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to load the public homepage.",
            error
        )

    finally:

        if connection is not None:
            connection.close()


# ==================================================
# 9. LOGIN SELECTION PAGE
# ==================================================

@app.route("/login")
def login():

    try:

        existing_login = redirect_logged_in_user()

        if existing_login:
            return existing_login

        return render_template("login.html")

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to load login selection page.",
            error
        )


# ==================================================
# 10. STUDENT REGISTRATION
# ==================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    try:

        existing_login = redirect_logged_in_user()

        if existing_login:
            return existing_login

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to check registration session.",
            error
        )

    error = None

    full_name = ""
    roll_no = ""
    email = ""

    if request.method == "POST":

        full_name = request.form.get(
            "full_name", ""
        ).strip()

        roll_no = request.form.get(
            "roll_no", ""
        ).strip().upper()

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        confirm_password = request.form.get(
            "confirm_password", ""
        )

        if not full_name or not roll_no or not email:

            error = "Please fill in all required fields."

        elif len(full_name) > 100:

            error = "Name cannot exceed 100 characters."

        elif len(roll_no) > 50:

            error = "Roll number cannot exceed 50 characters."

        elif len(email) > 254:

            error = "Email address is too long."

        elif not re.fullmatch(
            r"[^@\s]+@[^@\s]+\.[^@\s]+",
            email
        ):

            error = "Please enter a valid email address."

        elif len(password) < 12:

            error = "Password must contain at least 12 characters."

        elif len(password) > 128:

            error = "Password cannot exceed 128 characters."

        elif password != confirm_password:

            error = "Passwords do not match."

        if error is None:

            connection = None

            try:

                connection = get_connection()

                cursor = connection.cursor()

                cursor.execute("""
                    SELECT user_id

                    FROM users

                    WHERE email = ? COLLATE NOCASE
                """, (email,))

                if cursor.fetchone() is not None:

                    error = "This email is already registered."

                else:

                    cursor.execute("""
                        SELECT user_id

                        FROM users

                        WHERE role = 'student'

                        AND roll_no = ? COLLATE NOCASE
                    """, (roll_no,))

                    if cursor.fetchone() is not None:

                        error = (
                            "An account already exists "
                            "with this roll number."
                        )

                if error is None:

                    password_hash = generate_password_hash(
                        password
                    )

                    cursor.execute("""
                        INSERT INTO users (
                            full_name,
                            roll_no,
                            email,
                            password_hash,
                            role
                        )

                        VALUES (?, ?, ?, ?, 'student')
                    """, (
                        full_name,
                        roll_no,
                        email,
                        password_hash
                    ))

                    connection.commit()

                    return redirect(
                        url_for(
                            "student_login",
                            registered="1"
                        )
                    )

            except sqlite3.IntegrityError:

                if connection is not None:
                    connection.rollback()

                error = (
                    "This email or roll number "
                    "is already registered."
                )

            except sqlite3.Error as db_error:

                if connection is not None:
                    connection.rollback()

                return database_error_response(
                    "Student registration failed.",
                    db_error
                )

            finally:

                if connection is not None:
                    connection.close()

    return render_template(
        "register.html",
        error=error,
        full_name=full_name,
        roll_no=roll_no,
        email=email
    )


# ==================================================
# 11. STUDENT LOGIN
# ==================================================

@app.route("/student-login", methods=["GET", "POST"])
def student_login():

    try:

        existing_login = redirect_logged_in_user()

        if existing_login:
            return existing_login

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to check Student login session.",
            error
        )

    error = None

    if request.method == "POST":

        login_id = request.form.get(
            "login_id", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        if not login_id or not password:

            error = "Please enter your login details."

        else:

            connection = None

            try:

                connection = get_connection()

                cursor = connection.cursor()

                cursor.execute("""
                    SELECT
                        user_id,
                        password_hash

                    FROM users

                    WHERE role = 'student'

                    AND is_active = 1

                    AND (
                        email = ? COLLATE NOCASE
                        OR roll_no = ? COLLATE NOCASE
                    )
                """, (
                    login_id.lower(),
                    login_id.upper()
                ))

                user = cursor.fetchone()

                if (
                    user is not None

                    and check_password_hash(
                        user[1],
                        password
                    )
                ):

                    session.clear()

                    session["user_id"] = user[0]

                    return redirect(
                        url_for("student")
                    )

                error = (
                    "Invalid login details. "
                    "Please check your email/roll number and password."
                )

            except sqlite3.Error as db_error:

                return database_error_response(
                    "Student login database operation failed.",
                    db_error
                )

            finally:

                if connection is not None:
                    connection.close()

    registered = request.args.get("registered") == "1"

    return render_template(
        "student_login.html",
        error=error,
        registered=registered
    )


# ==================================================
# 12. MANAGER LOGIN
# ==================================================

@app.route("/manager-login", methods=["GET", "POST"])
def manager_login():

    try:

        existing_login = redirect_logged_in_user()

        if existing_login:
            return existing_login

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to check Manager login session.",
            error
        )

    error = None

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        if not email or not password:

            error = "Please enter your login details."

        else:

            connection = None

            try:

                connection = get_connection()

                cursor = connection.cursor()

                cursor.execute("""
                    SELECT
                        user_id,
                        password_hash

                    FROM users

                    WHERE email = ? COLLATE NOCASE

                    AND role = 'manager'

                    AND is_active = 1
                """, (email,))

                user = cursor.fetchone()

                if (
                    user is not None

                    and check_password_hash(
                        user[1],
                        password
                    )
                ):

                    session.clear()

                    session["user_id"] = user[0]

                    return redirect(
                        url_for("manager")
                    )

                error = (
                    "Invalid Manager login details. "
                    "Only authorised Managers can sign in."
                )

            except sqlite3.Error as db_error:

                return database_error_response(
                    "Manager login database operation failed.",
                    db_error
                )

            finally:

                if connection is not None:
                    connection.close()

    return render_template(
        "manager_login.html",
        error=error
    )


# ==================================================
# 13. LOGOUT
# ==================================================

@app.route("/logout", methods=["POST"])
def logout():

    try:

        session.clear()

        return redirect(
            url_for("home")
        )

    except Exception:

        app.logger.exception(
            "An unexpected error occurred during logout."
        )

        return render_template(
            "error.html",
            error_code=500,
            error_title="Logout Error",
            error_message=(
                "We could not complete logout. "
                "Please close your browser and try again."
            )
        ), 500


# ==================================================
# 14. MANAGER DASHBOARD
# ==================================================

@app.route("/manager", methods=["GET", "POST"])
@role_required("manager")
def manager():

    error = None
    connection = None

    if request.method == "POST":

        name = request.form.get(
            "name", ""
        ).strip()

        role = request.form.get(
            "role", ""
        ).strip()

        openings_text = request.form.get(
            "openings", ""
        ).strip()

        if not name or not role or not openings_text:

            error = "Please fill in all the fields."

        elif len(name) > 100 or len(role) > 100:

            error = (
                "Company name and job role "
                "must not exceed 100 characters."
            )

        # Prevent numbers in job roles.

        elif any(character.isnumeric() for character in role):

            error = (
                "Job role cannot contain numbers. "
                "Please enter a job title without numbers."
            )

        # Require at least one letter.

        elif not any(character.isalpha() for character in role):

            error = "Job role must contain at least one letter."

        # Allow normal job-title symbols.

        elif not all(
            character.isalpha()
            or character.isspace()
            or character in "&/()+.-',#"
            for character in role
        ):

            error = (
                "Job role contains unsupported characters. "
                "Use letters, spaces and common job-title symbols only."
            )

        else:

            try:

                openings = int(openings_text)

                if openings < 0:

                    error = "Openings cannot be negative."

            except ValueError:

                error = "Please enter a valid number of openings."

    try:

        connection = get_connection()

        cursor = connection.cursor()

        # Add company only after validation succeeds.

        if request.method == "POST" and error is None:

            cursor.execute("""
                INSERT INTO companies (
                    name,
                    role,
                    openings
                )

                VALUES (?, ?, ?)
            """, (
                name,
                role,
                openings
            ))

            connection.commit()

            return redirect(
                url_for(
                    "manager",
                    added="1"
                )
            )

        # Retrieve all companies and their application counts.

        cursor.execute("""
            SELECT
                c.company_id,
                c.name,
                c.role,
                c.openings,

                (
                    SELECT COUNT(*)
                    FROM applications AS a
                    WHERE a.company_id = c.company_id
                ) AS application_count

            FROM companies AS c

            ORDER BY c.company_id ASC
        """)

        companies = cursor.fetchall()

        # Retrieve all student applications.

        cursor.execute("""
            SELECT
                a.app_id,
                a.student_name,
                a.roll_no,
                c.name,
                c.role,
                a.status,
                a.applied_on

            FROM applications AS a

            JOIN companies AS c
                ON a.company_id = c.company_id

            ORDER BY a.app_id ASC
        """)

        applications = cursor.fetchall()

    except sqlite3.Error as db_error:

        if connection is not None:
            connection.rollback()

        return database_error_response(
            "Failed to load or update Manager dashboard.",
            db_error
        )

    finally:

        if connection is not None:
            connection.close()

    success = request.args.get("added") == "1"

    deleted = request.args.get("deleted") == "1"
    delete_error = request.args.get("delete_error")

    opening_updated = (
        request.args.get("opening_updated") == "1"
    )

    opening_error = request.args.get("opening_error")

    status_updated = (
        request.args.get("status_updated") == "1"
    )

    status_error = request.args.get("status_error")

    return render_template(
        "manager.html",
        companies=companies,
        applications=applications,
        error=error,
        success=success,
        deleted=deleted,
        delete_error=delete_error,
        opening_updated=opening_updated,
        opening_error=opening_error,
        status_updated=status_updated,
        status_error=status_error,
        manager_name=g.current_user["full_name"]
    )


# ==================================================
# 15. DELETE COMPANY
# ==================================================

@app.route(
    "/manager/delete-company/<int:company_id>",
    methods=["POST"]
)
@role_required("manager")
def delete_company(company_id):

    connection = None

    try:

        connection = get_connection()

        # Keep the check and delete operation together.
        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

        # Check whether the company exists.

        cursor.execute("""
            SELECT name

            FROM companies

            WHERE company_id = ?
        """, (company_id,))

        company = cursor.fetchone()

        if company is None:

            connection.rollback()

            return redirect(
                url_for(
                    "manager",
                    delete_error="The company could not be found."
                )
            )

        company_name = company[0]

        # Count linked student applications.

        cursor.execute("""
            SELECT COUNT(*)

            FROM applications

            WHERE company_id = ?
        """, (company_id,))

        application_count = cursor.fetchone()[0]

        # Do not delete companies with applications.

        if application_count > 0:

            connection.rollback()

            return redirect(
                url_for(
                    "manager",
                    delete_error=(
                        f'Cannot delete "{company_name}" because '
                        f'{application_count} student application(s) '
                        f'are linked to it. Application history has been preserved.'
                    )
                )
            )

        # Delete the company only if it has zero applications.

        cursor.execute("""
            DELETE FROM companies

            WHERE company_id = ?
        """, (company_id,))

        if cursor.rowcount != 1:

            connection.rollback()

            return redirect(
                url_for(
                    "manager",
                    delete_error="The company could not be deleted."
                )
            )

        connection.commit()

    except sqlite3.IntegrityError as error:

        if connection is not None:
            connection.rollback()

        app.logger.warning(
            "Company deletion blocked by database constraint: %s",
            error
        )

        return redirect(
            url_for(
                "manager",
                delete_error=(
                    "This company cannot be deleted because related records exist."
                )
            )
        )

    except sqlite3.Error as error:

        if connection is not None:
            connection.rollback()

        return database_error_response(
            "Failed to delete company.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    return redirect(
        url_for(
            "manager",
            deleted="1"
        )
    )


# ==================================================
# 16. UPDATE COMPANY OPENINGS
# ==================================================

@app.route(
    "/manager/update-openings/<int:company_id>",
    methods=["POST"]
)
@role_required("manager")
def update_openings(company_id):

    openings_text = request.form.get(
        "openings", ""
    ).strip()

    try:

        openings = int(openings_text)

    except ValueError:

        return redirect(
            url_for(
                "manager",
                opening_error="Please enter a valid number."
            )
        )

    if openings < 0:

        return redirect(
            url_for(
                "manager",
                opening_error="Openings cannot be negative."
            )
        )

    connection = None

    try:

        connection = get_connection()

        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

        cursor.execute("""
            SELECT company_id

            FROM companies

            WHERE company_id = ?
        """, (company_id,))

        company = cursor.fetchone()

        if company is None:

            connection.rollback()

            return redirect(
                url_for(
                    "manager",
                    opening_error="Company not found."
                )
            )

        # Count current offers.

        cursor.execute("""
            SELECT COUNT(*)

            FROM applications

            WHERE company_id = ?

            AND status = 'Offered'
        """, (company_id,))

        offered_count = cursor.fetchone()[0]

        # Protect existing offers.

        if openings < offered_count:

            connection.rollback()

            return redirect(
                url_for(
                    "manager",
                    opening_error=(
                        f"Openings cannot be less than "
                        f"the {offered_count} offers already made."
                    )
                )
            )

        cursor.execute("""
            UPDATE companies

            SET openings = ?

            WHERE company_id = ?
        """, (
            openings,
            company_id
        ))

        connection.commit()

    except sqlite3.Error as error:

        if connection is not None:
            connection.rollback()

        return database_error_response(
            "Failed to update company openings.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    return redirect(
        url_for(
            "manager",
            opening_updated="1"
        )
    )


# ==================================================
# 17. UPDATE APPLICATION STATUS
# ==================================================

@app.route(
    "/manager/update-status/<int:app_id>",
    methods=["POST"]
)
@role_required("manager")
def update_application_status(app_id):

    new_status = request.form.get(
        "new_status", ""
    ).strip()

    allowed_transitions = {

        "Applied": {"Shortlisted"},

        "Shortlisted": {"Offered", "Rejected"},

        "Offered": set(),

        "Rejected": set()

    }

    connection = None

    status_error = None

    try:

        connection = get_connection()

        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                a.company_id,
                a.status,
                c.openings

            FROM applications AS a

            JOIN companies AS c
                ON a.company_id = c.company_id

            WHERE a.app_id = ?
        """, (app_id,))

        application = cursor.fetchone()

        if application is None:

            status_error = "Application not found."

        else:

            company_id = application[0]
            current_status = application[1]
            openings = application[2]

            # Validate status progression.

            if new_status not in allowed_transitions.get(
                current_status, set()
            ):

                status_error = (
                    f"Invalid status movement: "
                    f"{current_status} cannot move to {new_status}."
                )

            # Validate offer capacity.

            elif new_status == "Offered":

                cursor.execute("""
                    SELECT COUNT(*)

                    FROM applications

                    WHERE company_id = ?

                    AND status = 'Offered'
                """, (company_id,))

                offered_count = cursor.fetchone()[0]

                if offered_count >= openings:

                    status_error = (
                        f"Cannot issue another offer. "
                        f"The company has only {openings} openings "
                        f"and all are already filled."
                    )

            # Save the status only if all checks pass.

            if status_error is None:

                cursor.execute("""
                    UPDATE applications

                    SET status = ?

                    WHERE app_id = ?

                    AND status = ?
                """, (
                    new_status,
                    app_id,
                    current_status
                ))

                if cursor.rowcount == 1:

                    connection.commit()

                else:

                    connection.rollback()

                    status_error = (
                        "Application status could not be updated."
                    )

            else:

                connection.rollback()

    except sqlite3.Error as error:

        if connection is not None:
            connection.rollback()

        return database_error_response(
            "Failed to update application status.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    if status_error:

        return redirect(
            url_for(
                "manager",
                status_error=status_error
            )
        )

    return redirect(
        url_for(
            "manager",
            status_updated="1"
        )
    )


# ==================================================
# 18. STUDENT DASHBOARD
# ==================================================

@app.route("/student", methods=["GET"])
@role_required("student")
def student():

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        # Retrieve available companies.

        cursor.execute("""
            SELECT
                company_id,
                name,
                role,
                openings

            FROM companies

            ORDER BY company_id ASC
        """)

        companies = cursor.fetchall()

        # Retrieve only the logged-in student's applications.

        cursor.execute("""
            SELECT
                a.app_id,
                c.name,
                c.role,
                a.status,
                a.applied_on

            FROM applications AS a

            JOIN companies AS c
                ON a.company_id = c.company_id

            WHERE a.user_id = ?

            ORDER BY a.app_id ASC
        """, (
            g.current_user["user_id"],
        ))

        applications = cursor.fetchall()

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to load Student dashboard.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    application_number = request.args.get(
        "application_number"
    )

    error = request.args.get("error")

    return render_template(
        "student.html",
        companies=companies,
        applications=applications,
        student=g.current_user,
        application_number=application_number,
        error=error
    )


# ==================================================
# 19. APPLY TO A COMPANY
# ==================================================

@app.route("/student/apply", methods=["POST"])
@role_required("student")
def apply_to_company():

    student_name = g.current_user["full_name"]

    roll_no = g.current_user["roll_no"]

    user_id = g.current_user["user_id"]

    company_id_text = request.form.get(
        "company_id", ""
    ).strip()

    try:

        company_id = int(company_id_text)

    except ValueError:

        return redirect(
            url_for(
                "student",
                error="Please select a valid company."
            )
        )

    connection = None

    try:

        connection = get_connection()

        # Prevent concurrent duplicate submissions.

        connection.execute("BEGIN IMMEDIATE")

        cursor = connection.cursor()

        cursor.execute("""
            SELECT
                name,
                role,
                openings

            FROM companies

            WHERE company_id = ?
        """, (company_id,))

        company = cursor.fetchone()

        if company is None:

            connection.rollback()

            return redirect(
                url_for(
                    "student",
                    error="The selected company does not exist."
                )
            )

        if company[2] <= 0:

            connection.rollback()

            return redirect(
                url_for(
                    "student",
                    error="This company currently has no openings."
                )
            )

        # Check for duplicate application.

        cursor.execute("""
            SELECT app_id

            FROM applications

            WHERE company_id = ?

            AND roll_no = ?
        """, (
            company_id,
            roll_no
        ))

        if cursor.fetchone() is not None:

            connection.rollback()

            return redirect(
                url_for(
                    "student",
                    error=(
                        "You have already applied to this company. "
                        "Duplicate applications are not allowed."
                    )
                )
            )

        # Insert application linked to the authenticated student.

        cursor.execute("""
            INSERT INTO applications (
                company_id,
                student_name,
                roll_no,
                status,
                user_id
            )

            VALUES (?, ?, ?, 'Applied', ?)
        """, (
            company_id,
            student_name,
            roll_no,
            user_id
        ))

        application_id = cursor.lastrowid

        connection.commit()

    except sqlite3.IntegrityError:

        if connection is not None:
            connection.rollback()

        return redirect(
            url_for(
                "student",
                error=(
                    "You have already applied to this company."
                )
            )
        )

    except sqlite3.Error as error:

        if connection is not None:
            connection.rollback()

        return database_error_response(
            "Failed to submit student application.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    return redirect(
        url_for(
            "student",
            application_number=str(application_id)
        )
    )


# ==================================================
# 20. MANAGER-ONLY PLACEMENT SUMMARY
# ==================================================

@app.route("/summary")
@role_required("manager")
def summary():

    connection = None

    try:

        connection = get_connection()

        cursor = connection.cursor()

        # Company-wise application and offer totals.

        cursor.execute("""
            SELECT
                c.company_id,
                c.name,
                c.role,
                c.openings,

                COUNT(a.app_id) AS total_applications,

                COALESCE(
                    SUM(
                        CASE
                            WHEN a.status = 'Offered' THEN 1
                            ELSE 0
                        END
                    ),
                    0
                ) AS total_offers

            FROM companies AS c

            LEFT JOIN applications AS a
                ON c.company_id = a.company_id

            GROUP BY
                c.company_id,
                c.name,
                c.role,
                c.openings

            ORDER BY c.company_id ASC
        """)

        company_summary = cursor.fetchall()

        # Overall totals.

        cursor.execute("""
            SELECT
                COUNT(*),

                COALESCE(
                    SUM(
                        CASE
                            WHEN status = 'Offered' THEN 1
                            ELSE 0
                        END
                    ),
                    0
                )

            FROM applications
        """)

        totals = cursor.fetchone()

        total_applications = totals[0]
        total_offers = totals[1]

    except sqlite3.Error as error:

        return database_error_response(
            "Failed to generate placement summary.",
            error
        )

    finally:

        if connection is not None:
            connection.close()

    return render_template(
        "summary.html",
        company_summary=company_summary,
        total_applications=total_applications,
        total_offers=total_offers,
        manager_name=g.current_user["full_name"]
    )


# ==================================================
# 21. CENTRAL EXCEPTION HANDLERS
# ==================================================

@app.errorhandler(sqlite3.Error)
def handle_database_error(error):

    return database_error_response(
        "An unhandled database error occurred.",
        error
    )


@app.errorhandler(CSRFError)
def handle_csrf_error(error):

    app.logger.warning(
        "CSRF validation failed: %s",
        error.description
    )

    return render_template(
        "error.html",
        error_code=400,
        error_title="Form Expired or Invalid",
        error_message=(
            "Your form could not be verified. "
            "Please return to the page, refresh it "
            "and submit the form again."
        )
    ), 400


@app.errorhandler(403)
def handle_forbidden(error):

    return render_template(
        "error.html",
        error_code=403,
        error_title="Access Denied",
        error_message=(
            "You do not have permission to access this page. "
            "Please log in using the correct account."
        )
    ), 403


@app.errorhandler(404)
def handle_not_found(error):

    return render_template(
        "error.html",
        error_code=404,
        error_title="Page Not Found",
        error_message=(
            "The page you are trying to access "
            "does not exist."
        )
    ), 404


@app.errorhandler(400)
def handle_bad_request(error):

    return render_template(
        "error.html",
        error_code=400,
        error_title="Invalid Request",
        error_message=(
            "The request could not be understood. "
            "Please refresh the page and try again."
        )
    ), 400


@app.errorhandler(500)
def handle_internal_error(error):

    original_error = getattr(
        error,
        "original_exception",
        None
    )

    if original_error is not None:

        app.logger.error(
            "Unexpected application error.",
            exc_info=(
                type(original_error),
                original_error,
                original_error.__traceback__
            )
        )

    else:

        app.logger.error(
            "Internal server error: %s",
            error
        )

    return render_template(
        "error.html",
        error_code=500,
        error_title="Something Went Wrong",
        error_message=(
            "An unexpected error occurred. "
            "Your request could not be completed. "
            "Please try again later."
        )
    ), 500


# ==================================================
# 22. RUN THE APPLICATION
# ==================================================

if __name__ == "__main__":

    debug_mode = (
        os.environ.get("FLASK_DEBUG", "0") == "1"
    )

    app.run(
        debug=debug_mode,
        host="127.0.0.1",
        port=5000
    )
