import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, g

app = Flask(__name__)
app.secret_key = "change-this-secret"

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db.sqlite")
PER_PAGE = 5
DEPARTMENTS = ["HR", "Engineering", "Sales", "Marketing", "Finance", "Support"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    # Delete the database if it exists, then regenerate it
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    conn.execute(
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            department TEXT NOT NULL,
            position TEXT NOT NULL,
            salary REAL NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


def read_form():
    return (
        request.form.get("name", "").strip(),
        request.form.get("email", "").strip(),
        request.form.get("department", "").strip(),
        request.form.get("position", "").strip(),
        request.form.get("salary", "").strip(),
    )


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    page = max(request.args.get("page", 1, type=int), 1)

    where, params = [], []
    if q:
        where.append("(name LIKE ? OR email LIKE ? OR position LIKE ?)")
        params += [f"%{q}%"] * 3
    if department:
        where.append("department = ?")
        params.append(department)
    where_sql = "WHERE " + " AND ".join(where) if where else ""

    db = get_db()
    total = db.execute(f"SELECT COUNT(*) FROM employees {where_sql}", params).fetchone()[0]
    total_pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    page = min(page, total_pages)

    employees = db.execute(
        f"SELECT * FROM employees {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, (page - 1) * PER_PAGE],
    ).fetchall()

    return render_template(
        "index.html",
        employees=employees,
        q=q,
        department=department,
        departments=DEPARTMENTS,
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.route("/dashboard")
def dashboard():
    db = get_db()

    stats = db.execute(
        "SELECT COUNT(*) AS total, COALESCE(AVG(salary), 0) AS avg_salary, "
        "COALESCE(SUM(salary), 0) AS total_salary, COALESCE(MAX(salary), 0) AS max_salary "
        "FROM employees"
    ).fetchone()

    rows = db.execute(
        "SELECT department, COUNT(*) AS cnt, AVG(salary) AS avg_salary, SUM(salary) AS total_salary "
        "FROM employees GROUP BY department ORDER BY department"
    ).fetchall()

    top_paid = db.execute(
        "SELECT name, salary FROM employees ORDER BY salary DESC LIMIT 5"
    ).fetchall()

    # Salary distribution buckets
    buckets = [
        ("< 30k", 0, 30000),
        ("30k - 60k", 30000, 60000),
        ("60k - 90k", 60000, 90000),
        ("90k - 120k", 90000, 120000),
        ("120k+", 120000, None),
    ]
    bucket_labels, bucket_counts = [], []
    for label, low, high in buckets:
        if high is None:
            n = db.execute("SELECT COUNT(*) FROM employees WHERE salary >= ?", (low,)).fetchone()[0]
        else:
            n = db.execute(
                "SELECT COUNT(*) FROM employees WHERE salary >= ? AND salary < ?", (low, high)
            ).fetchone()[0]
        bucket_labels.append(label)
        bucket_counts.append(n)

    chart_data = {
        "departments": [r["department"] for r in rows],
        "counts": [r["cnt"] for r in rows],
        "avg_salaries": [round(r["avg_salary"], 2) for r in rows],
        "top_names": [r["name"] for r in top_paid],
        "top_salaries": [r["salary"] for r in top_paid],
        "bucket_labels": bucket_labels,
        "bucket_counts": bucket_counts,
    }

    return render_template(
        "dashboard.html",
        stats=stats,
        chart_data=chart_data,
        department_count=len(rows),
    )


@app.route("/add", methods=["POST"])
def add():
    name, email, department, position, salary = read_form()
    if not all([name, email, department, position, salary]):
        flash("All fields are required.", "danger")
        return redirect(url_for("index"))
    try:
        db = get_db()
        db.execute(
            "INSERT INTO employees (name, email, department, position, salary) VALUES (?, ?, ?, ?, ?)",
            (name, email, department, position, float(salary)),
        )
        db.commit()
        flash("Employee added.", "success")
    except sqlite3.IntegrityError:
        flash("An employee with that email already exists.", "danger")
    except ValueError:
        flash("Salary must be a number.", "danger")
    return redirect(url_for("index"))


@app.route("/edit/<int:emp_id>", methods=["POST"])
def edit(emp_id):
    name, email, department, position, salary = read_form()
    if not all([name, email, department, position, salary]):
        flash("All fields are required.", "danger")
        return redirect(request.referrer or url_for("index"))
    try:
        db = get_db()
        db.execute(
            "UPDATE employees SET name=?, email=?, department=?, position=?, salary=? WHERE id=?",
            (name, email, department, position, float(salary), emp_id),
        )
        db.commit()
        flash("Employee updated.", "success")
    except sqlite3.IntegrityError:
        flash("An employee with that email already exists.", "danger")
    except ValueError:
        flash("Salary must be a number.", "danger")
    return redirect(request.referrer or url_for("index"))


@app.route("/delete/<int:emp_id>", methods=["POST"])
def delete(emp_id):
    db = get_db()
    db.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    db.commit()
    flash("Employee deleted.", "success")
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True, use_reloader=False)