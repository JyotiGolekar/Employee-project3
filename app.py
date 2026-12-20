import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash

app = Flask(__name__)
app.secret_key = "employee-secret-key"

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db.sqlite")
PER_PAGE = 5
DEPARTMENTS = ["HR", "Engineering", "Sales", "Marketing", "Finance", "Support"]


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    # Delete the database if it exists, then regenerate it
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE employees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            phone TEXT,
            department TEXT NOT NULL,
            position TEXT NOT NULL
        )
        """
    )
    conn.commit()
    conn.close()


@app.route("/")
def index():
    q = request.args.get("q", "").strip()
    department = request.args.get("department", "").strip()
    page = request.args.get("page", 1, type=int)
    page = max(page, 1)

    where = []
    params = []
    if q:
        where.append("(name LIKE ? OR email LIKE ? OR position LIKE ?)")
        like = f"%{q}%"
        params.extend([like, like, like])
    if department:
        where.append("department = ?")
        params.append(department)
    where_sql = "WHERE " + " AND ".join(where) if where else ""

    conn = get_db()
    total = conn.execute(
        f"SELECT COUNT(*) FROM employees {where_sql}", params
    ).fetchone()[0]

    total_pages = max((total + PER_PAGE - 1) // PER_PAGE, 1)
    page = min(page, total_pages)
    offset = (page - 1) * PER_PAGE

    employees = conn.execute(
        f"SELECT * FROM employees {where_sql} ORDER BY id DESC LIMIT ? OFFSET ?",
        params + [PER_PAGE, offset],
    ).fetchall()
    conn.close()

    return render_template(
        "index.html",
        employees=employees,
        departments=DEPARTMENTS,
        q=q,
        department=department,
        page=page,
        total_pages=total_pages,
        total=total,
    )


def back_to_list():
    return redirect(
        url_for(
            "index",
            q=request.form.get("q", ""),
            department=request.form.get("filter_department", ""),
            page=request.form.get("page", 1),
        )
    )


@app.route("/add", methods=["POST"])
def add():
    name = request.form["name"].strip()
    email = request.form["email"].strip()
    phone = request.form.get("phone", "").strip()
    department = request.form["department"]
    position = request.form["position"].strip()

    conn = get_db()
    try:
        conn.execute(
            "INSERT INTO employees (name, email, phone, department, position) VALUES (?, ?, ?, ?, ?)",
            (name, email, phone, department, position),
        )
        conn.commit()
        flash("Employee added successfully.", "success")
    except sqlite3.IntegrityError:
        flash("An employee with this email already exists.", "danger")
    finally:
        conn.close()
    return back_to_list()


@app.route("/edit/<int:emp_id>", methods=["POST"])
def edit(emp_id):
    name = request.form["name"].strip()
    email = request.form["email"].strip()
    phone = request.form.get("phone", "").strip()
    department = request.form["department"]
    position = request.form["position"].strip()

    conn = get_db()
    try:
        conn.execute(
            "UPDATE employees SET name=?, email=?, phone=?, department=?, position=? WHERE id=?",
            (name, email, phone, department, position, emp_id),
        )
        conn.commit()
        flash("Employee updated successfully.", "success")
    except sqlite3.IntegrityError:
        flash("An employee with this email already exists.", "danger")
    finally:
        conn.close()
    return back_to_list()


@app.route("/delete/<int:emp_id>", methods=["POST"])
def delete(emp_id):
    conn = get_db()
    conn.execute("DELETE FROM employees WHERE id = ?", (emp_id,))
    conn.commit()
    conn.close()
    flash("Employee deleted.", "warning")
    return back_to_list()


if __name__ == "__main__":
    init_db()
    app.run(debug=True, use_reloader=False)