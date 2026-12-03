from datetime import date, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps
import re
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from mysql.connector import IntegrityError
from werkzeug.security import generate_password_hash, check_password_hash
from config import Config
from database import get_db_connection, init_db

app = Flask(__name__)
app.config.from_object(Config)

CATEGORIES = [
    "Food",
    "Travel",
    "Shopping",
    "Education",
    "Medical",
    "Entertainment",
    "Bills",
    "Other",
]

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
MAX_AMOUNT = Decimal("99999999.99")


def parse_amount(raw_value: str):
    """Validate and round a positive monetary amount for DECIMAL(10, 2)."""
    try:
        amount = Decimal(raw_value.strip())
    except (InvalidOperation, AttributeError):
        return None
    if not amount.is_finite() or amount <= 0 or amount > MAX_AMOUNT:
        return None
    return amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def parse_iso_date(raw_date: str):
    """Validate a YYYY-MM-DD date string."""
    try:
        return date.fromisoformat(raw_date.strip()).isoformat()
    except (ValueError, AttributeError):
        return None


def login_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please sign in to access your expense tracker.", "error")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    return wrapped


@app.route("/register", methods=["GET", "POST"])
def register():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not full_name or not email or not password:
            flash("All fields are required.", "error")
            return render_template("register.html")

        if len(full_name) > 100 or len(email) > 150 or not EMAIL_REGEX.match(email):
            flash("Please provide a valid name and email address.", "error")
            return render_template("register.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "error")
            return render_template("register.html")

        password_hash = generate_password_hash(password)

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("An account with this email already exists.", "error")
                return render_template("register.html")

            cursor.execute(
                "INSERT INTO users (full_name, email, password_hash) VALUES (%s, %s, %s)",
                (full_name, email, password_hash),
            )
            conn.commit()
            flash("Registration successful! Please log in.", "success")
            return redirect(url_for("login"))
        except IntegrityError:
            conn.rollback()
            flash("An account with this email already exists.", "error")
            return render_template("register.html")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if "user_id" in session:
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute(
                "SELECT id, full_name, email, password_hash FROM users WHERE email = %s",
                (email,),
            )
            user = cursor.fetchone()
        finally:
            cursor.close()
            conn.close()

        if not user or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "error")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user["id"]
        session["user_name"] = user["full_name"]
        session["user_email"] = user["email"]
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    user_id = session["user_id"]
    today_str = date.today().isoformat()
    month_start_str = date.today().replace(day=1).isoformat()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = %s",
            (user_id,),
        )
        total_expenses = float(cursor.fetchone()["total"])

        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = %s AND expense_date = %s",
            (user_id, today_str),
        )
        today_expenses = float(cursor.fetchone()["total"])

        cursor.execute(
            "SELECT COALESCE(SUM(amount), 0) AS total FROM expenses WHERE user_id = %s AND expense_date >= %s",
            (user_id, month_start_str),
        )
        monthly_expenses = float(cursor.fetchone()["total"])

        cursor.execute(
            """
            SELECT category, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count
            FROM expenses
            WHERE user_id = %s
            GROUP BY category
            ORDER BY total DESC
            """,
            (user_id,),
        )
        category_stats = cursor.fetchall()

        cursor.execute(
            """
            SELECT id, title, amount, category, expense_date, description
            FROM expenses
            WHERE user_id = %s
            ORDER BY expense_date DESC, id DESC
            LIMIT 8
            """,
            (user_id,),
        )
        recent_transactions = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return render_template(
        "index.html",
        total_expenses=total_expenses,
        today_expenses=today_expenses,
        monthly_expenses=monthly_expenses,
        category_stats=category_stats,
        recent_transactions=recent_transactions,
    )


@app.route("/add-expense", methods=["GET", "POST"])
@login_required
def add_expense():
    today_str = date.today().isoformat()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        amount = parse_amount(request.form.get("amount", ""))
        category = request.form.get("category", "").strip()
        expense_date = parse_iso_date(request.form.get("expense_date", ""))
        description = request.form.get("description", "").strip()

        if not title or len(title) > 120 or amount is None or category not in CATEGORIES or not expense_date:
            flash("Please provide a valid title, positive amount, category, and date.", "error")
            return render_template("add_expense.html", categories=CATEGORIES, today=today_str)

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                """
                INSERT INTO expenses (user_id, title, amount, category, expense_date, description)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (session["user_id"], title, amount, category, expense_date, description),
            )
            conn.commit()
            flash("Expense saved successfully.", "success")
            return redirect(url_for("view_expenses"))
        finally:
            cursor.close()
            conn.close()

    return render_template("add_expense.html", categories=CATEGORIES, today=today_str)


@app.route("/expenses")
@login_required
def view_expenses():
    user_id = session["user_id"]
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()
    start_date_raw = request.args.get("start_date", "").strip()
    end_date_raw = request.args.get("end_date", "").strip()

    start_date = parse_iso_date(start_date_raw) if start_date_raw else ""
    end_date = parse_iso_date(end_date_raw) if end_date_raw else ""

    if (start_date_raw and not start_date) or (end_date_raw and not end_date):
        flash("Invalid date filter ignored.", "error")

    query = """
        SELECT id, title, amount, category, expense_date, description
        FROM expenses
        WHERE user_id = %s
    """
    params = [user_id]

    if search:
        query += " AND (title LIKE %s OR description LIKE %s)"
        like_term = f"%{search}%"
        params.extend([like_term, like_term])

    if category and category in CATEGORIES:
        query += " AND category = %s"
        params.append(category)

    if start_date:
        query += " AND expense_date >= %s"
        params.append(start_date)

    if end_date:
        query += " AND expense_date <= %s"
        params.append(end_date)

    query += " ORDER BY expense_date DESC, id DESC"

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        cursor.execute(query, tuple(params))
        expenses = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    total_filtered = sum(float(item["amount"]) for item in expenses)

    return render_template(
        "view_expenses.html",
        expenses=expenses,
        categories=CATEGORIES,
        search=search,
        selected_category=category,
        start_date=start_date or "",
        end_date=end_date or "",
        total_filtered=total_filtered,
    )


@app.route("/expenses/<int:expense_id>/edit", methods=["GET", "POST"])
@login_required
def edit_expense(expense_id):
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        cursor.execute(
            "SELECT id, title, amount, category, expense_date, description FROM expenses WHERE id = %s AND user_id = %s",
            (expense_id, user_id),
        )
        expense = cursor.fetchone()
        if not expense:
            flash("Expense not found.", "error")
            return redirect(url_for("view_expenses"))

        if request.method == "POST":
            title = request.form.get("title", "").strip()
            amount = parse_amount(request.form.get("amount", ""))
            category = request.form.get("category", "").strip()
            expense_date = parse_iso_date(request.form.get("expense_date", ""))
            description = request.form.get("description", "").strip()

            if not title or len(title) > 120 or amount is None or category not in CATEGORIES or not expense_date:
                flash("Please fill in all required fields accurately.", "error")
                return render_template("edit_expense.html", expense=expense, categories=CATEGORIES)

            cursor.execute(
                """
                UPDATE expenses
                SET title = %s, amount = %s, category = %s, expense_date = %s, description = %s
                WHERE id = %s AND user_id = %s
                """,
                (title, amount, category, expense_date, description, expense_id, user_id),
            )
            conn.commit()
            flash("Expense updated successfully.", "success")
            return redirect(url_for("view_expenses"))

        return render_template("edit_expense.html", expense=expense, categories=CATEGORIES)
    finally:
        cursor.close()
        conn.close()


@app.route("/expenses/<int:expense_id>/delete", methods=["POST"])
@login_required
def delete_expense(expense_id):
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute(
            "DELETE FROM expenses WHERE id = %s AND user_id = %s",
            (expense_id, user_id),
        )
        conn.commit()
        if cursor.rowcount == 0:
            flash("Expense not found.", "error")
        else:
            flash("Expense deleted.", "success")
    finally:
        cursor.close()
        conn.close()
    return redirect(url_for("view_expenses"))


@app.route("/reports")
@login_required
def reports():
    return render_template("reports.html", categories=CATEGORIES)


@app.route("/api/reports-data")
@login_required
def reports_data():
    user_id = session["user_id"]
    today = date.today()
    today_str = today.isoformat()
    daily_start = (today - timedelta(days=13)).isoformat()
    weekly_start = (today - timedelta(weeks=7)).isoformat()

    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)
    try:
        # Daily report (last 14 days)
        cursor.execute(
            """
            SELECT DATE_FORMAT(expense_date, '%Y-%m-%d') AS label, COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = %s AND expense_date >= %s AND expense_date <= %s
            GROUP BY expense_date
            ORDER BY expense_date ASC
            """,
            (user_id, daily_start, today_str),
        )
        daily = cursor.fetchall()

        # Weekly report (last 8 weeks)
        cursor.execute(
            """
            SELECT DATE_FORMAT(expense_date, '%x-W%v') AS label, COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = %s AND expense_date >= %s AND expense_date <= %s
            GROUP BY DATE_FORMAT(expense_date, '%x-W%v')
            ORDER BY label ASC
            """,
            (user_id, weekly_start, today_str),
        )
        weekly = cursor.fetchall()

        # Monthly report (latest 12 months in chronological order)
        cursor.execute(
            """
            SELECT DATE_FORMAT(expense_date, '%Y-%m') AS label, COALESCE(SUM(amount), 0) AS total
            FROM expenses
            WHERE user_id = %s
            GROUP BY DATE_FORMAT(expense_date, '%Y-%m')
            ORDER BY label DESC
            LIMIT 12
            """,
            (user_id,),
        )
        monthly = cursor.fetchall()
        monthly.reverse()

        # Category breakdown
        cursor.execute(
            """
            SELECT category AS label, COALESCE(SUM(amount), 0) AS total, COUNT(*) AS count
            FROM expenses
            WHERE user_id = %s
            GROUP BY category
            ORDER BY total DESC
            """,
            (user_id,),
        )
        by_category = cursor.fetchall()
    finally:
        cursor.close()
        conn.close()

    return jsonify(
        {
            "daily": [{"label": r["label"], "total": float(r["total"])} for r in daily],
            "weekly": [{"label": r["label"], "total": float(r["total"])} for r in weekly],
            "monthly": [{"label": r["label"], "total": float(r["total"])} for r in monthly],
            "by_category": [
                {"label": r["label"], "total": float(r["total"]), "count": int(r["count"])}
                for r in by_category
            ],
        }
    )


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=5000)