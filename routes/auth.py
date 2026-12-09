from flask import (
    Blueprint,
    flash,
    redirect,
    render_template,
    request,
    url_for
)
from flask_login import (
    login_user,
    logout_user,
    login_required
)
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)

from database import get_db
from models.user import User


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()

        if not email or not password:
            flash("Email and password are required.", "danger")
            return render_template("login.html")

        db = get_db()

        user_row = db.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if not user_row or not check_password_hash(
            user_row["password_hash"],
            password
        ):
            flash("Invalid email or password.", "danger")
            return render_template("login.html")

        user = User(user_row)

        if not user.is_active:
            flash("Your account has been disabled.", "danger")
            return render_template("login.html")

        if user.is_examiner() and user.status == "pending":
            flash("Your examiner account is awaiting approval.", "warning")
            return render_template("login.html")

        login_user(user)

        if user.is_admin():
            return redirect(url_for("admin.dashboard"))

        if user.is_examiner():
            return redirect(url_for("examiner.dashboard"))

        return redirect(url_for("student.dashboard"))

    return render_template("login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "").strip()
        department = request.form.get("department", "").strip()
        contact_number = request.form.get("contact_number", "").strip()
        role = request.form.get("role", "")

        if role not in ("student", "examiner"):
            flash("Please select a valid role.", "danger")
            return render_template("register.html")

        if not name or not email or not password:
            flash("Name, email, and password are required.", "danger")
            return render_template("register.html")

        db = get_db()

        existing_user = db.execute(
            "SELECT id FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        if existing_user:
            flash("An account with this email already exists.", "danger")
            return render_template("register.html")

        status = "pending" if role == "examiner" else "active"

        db.execute(
            """
            INSERT INTO users (
                name, email, password_hash, role, status,
                department, contact_number
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                email,
                generate_password_hash(password),
                role,
                status,
                department,
                contact_number
            )
        )

        db.commit()

        flash("Registration successful. Please log in.", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@auth_bp.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "info")
    return redirect(url_for("auth.login"))