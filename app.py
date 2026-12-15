# CareerPilot: AI-assisted integration reference for the CS50x final project.
# ChatGPT helped scaffold the Flask routes, validation, SQL queries and tests.
# Review, adapt and document your own contributions before submitting.
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from flask import (
    Flask, abort, flash, g, redirect, render_template, request, session, url_for
)
from werkzeug.security import check_password_hash, generate_password_hash

from helpers import login_required

BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY"),
    DATABASE=str(BASE_DIR / "careerpilot.db"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=128 * 1024,
    CAREERPILOT_TZ=os.environ.get("CAREERPILOT_TZ", "Asia/Colombo"),
)
if not app.config["SECRET_KEY"]:
    raise RuntimeError("Set SECRET_KEY in your terminal before starting Flask.")

STATUSES = ("Saved", "Applied", "Under Review", "Interview", "Offer", "Rejected")
INTERVIEW_TYPES = ("Technical", "HR", "Online assessment", "Other")
CATEGORIES = ("Technical", "Behavioral", "Company research", "Resume", "General")
APPLICATION_FIELDS = ("company", "position", "status", "applied_date", "deadline", "job_url", "notes")


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    get_db().executescript((BASE_DIR / "schema.sql").read_text(encoding="utf-8"))
    get_db().commit()


@app.cli.command("init-db")
def init_db_command():
    init_db()
    print("CareerPilot database is ready.")


def local_now():
    return datetime.now(ZoneInfo(app.config["CAREERPILOT_TZ"]))


@app.template_global()
def csrf_token():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(32)
    return session["csrf_token"]


@app.before_request
def protect_forms():
    if request.method == "POST":
        expected = session.get("csrf_token", "")
        submitted = request.form.get("csrf_token", "")
        if not expected or not secrets.compare_digest(expected.encode(), submitted.encode()):
            abort(400, description="Invalid or expired form. Reload the page and try again.")


@app.before_request
def load_user():
    if request.endpoint == "static":
        return
    g.user = None
    if session.get("user_id") is not None:
        g.user = get_db().execute(
            "SELECT id, name, email FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if g.user is None:
            session.clear()


@app.errorhandler(400)
@app.errorhandler(404)
@app.errorhandler(413)
def show_error(error):
    return render_template("error.html", error=error), error.code


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("index"))
    name, email = "", ""
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirmation = request.form.get("confirmation", "")
        error = None
        if not name or len(name) > 100:
            error = "Enter a name of 1 to 100 characters."
        elif len(email) > 254 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            error = "Please enter a valid email address."
        elif not 8 <= len(password) <= 128:
            error = "Password must contain 8 to 128 characters."
        elif password != confirmation:
            error = "Passwords do not match."
        if error:
            flash(error, "danger")
        else:
            db = get_db()
            try:
                db.execute(
                    "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                    (name, email, generate_password_hash(password)),
                )
                db.commit()
            except sqlite3.IntegrityError:
                db.rollback()
                flash("Email address already registered.", "danger")
            else:
                flash("Account created. Please sign in.", "success")
                return redirect(url_for("login"))
    return render_template("register.html", name=name, email=email)


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("index"))
    email = ""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user or len(password) > 128 or not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.", "danger")
        else:
            session.clear()
            session["user_id"] = user["id"]
            flash("Welcome back!", "success")
            return redirect(url_for("index"))
    return render_template("login.html", email=email)


@app.post("/logout")
@login_required
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("login"))


@app.get("/")
@login_required
def index():
    db = get_db()
    user_id = session["user_id"]
    now = local_now()
    today = now.date()
    counts = {status: 0 for status in STATUSES}
    for row in db.execute(
        "SELECT status, COUNT(*) AS n FROM applications WHERE user_id = ? GROUP BY status", (user_id,)
    ):
        counts[row["status"]] = row["n"]
    total = sum(counts.values())
    submitted = total - counts["Saved"]
    offer_rate = round(100 * counts["Offer"] / submitted) if submitted else 0
    upcoming = db.execute(
        """SELECT i.*, a.company, a.position FROM interviews i
        JOIN applications a ON a.id = i.application_id
        WHERE a.user_id = ? AND datetime(i.interview_date) >= datetime(?)
        ORDER BY datetime(i.interview_date), i.id""",
        (user_id, now.strftime("%Y-%m-%d %H:%M:%S")),
    ).fetchall()
    deadlines = db.execute(
        """SELECT id, company, position, deadline FROM applications
        WHERE user_id = ? AND status = 'Saved' AND deadline BETWEEN ? AND ?
        ORDER BY deadline, id LIMIT 5""",
        (user_id, today.isoformat(), (today + timedelta(days=14)).isoformat()),
    ).fetchall()
    recent = db.execute(
        "SELECT * FROM applications WHERE user_id = ? ORDER BY id DESC LIMIT 5", (user_id,)
    ).fetchall()
    tasks = db.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(completed), 0) AS done FROM preparation_tasks WHERE user_id = ?",
        (user_id,),
    ).fetchone()
    return render_template(
        "index.html", counts=counts, total=total, submitted=submitted,
        pending=counts["Applied"] + counts["Under Review"], offer_rate=offer_rate,
        upcoming=upcoming, deadlines=deadlines, recent=recent, tasks=tasks,
    )


def read_application_form():
    data = {key: request.form.get(key, "").strip() for key in APPLICATION_FIELDS}
    if not data["company"] or not data["position"]:
        return data, "Company and position are required."
    if len(data["company"]) > 120 or len(data["position"]) > 120 or len(data["notes"]) > 4000:
        return data, "Company, position or notes are too long."
    if data["status"] not in STATUSES:
        return data, "Invalid application status."
    for key in ("applied_date", "deadline"):
        if data[key]:
            try:
                parsed = date.fromisoformat(data[key])
                if parsed.isoformat() != data[key]:
                    raise ValueError
            except ValueError:
                return data, "Enter dates in YYYY-MM-DD format."
    if data["job_url"]:
        try:
            url = urlsplit(data["job_url"])
            if (url.scheme not in ("http", "https") or not url.hostname or url.username or url.password
                    or any(ch.isspace() for ch in data["job_url"]) or len(data["job_url"]) > 2000):
                raise ValueError
        except ValueError:
            return data, "Enter a valid HTTP or HTTPS job posting URL."
    return data, None


def application_values(data):
    return (data["company"], data["position"], data["status"], data["applied_date"] or None,
            data["deadline"] or None, data["job_url"], data["notes"])


def owned_application(application_id):
    row = get_db().execute(
        "SELECT * FROM applications WHERE id = ? AND user_id = ?", (application_id, session["user_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row


@app.get("/applications")
@login_required
def applications():
    search = request.args.get("search", "").strip()[:120]
    selected_status = request.args.get("status", "")
    query = "SELECT * FROM applications WHERE user_id = ?"
    params = [session["user_id"]]
    if search:
        query += " AND (company LIKE ? OR position LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if selected_status in STATUSES:
        query += " AND status = ?"
        params.append(selected_status)
    else:
        selected_status = ""
    records = get_db().execute(query + " ORDER BY id DESC", params).fetchall()
    return render_template("applications.html", applications=records, statuses=STATUSES,
                           search=search, selected_status=selected_status)


@app.route("/applications/add", methods=["GET", "POST"])
@login_required
def add_application():
    data = {"status": "Applied", "applied_date": local_now().date().isoformat()}
    if request.method == "POST":
        data, error = read_application_form()
        if error:
            flash(error, "danger")
        else:
            db = get_db()
            db.execute(
                """INSERT INTO applications (user_id, company, position, status, applied_date, deadline, job_url, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (session["user_id"], *application_values(data)),
            )
            db.commit()
            flash("Application added.", "success")
            return redirect(url_for("applications"))
    return render_template("application_form.html", application=data, statuses=STATUSES, editing=False)


@app.route("/applications/<int:application_id>/edit", methods=["GET", "POST"])
@login_required
def edit_application(application_id):
    data = dict(owned_application(application_id))
    if request.method == "POST":
        data, error = read_application_form()
        if error:
            flash(error, "danger")
        else:
            db = get_db()
            db.execute(
                """UPDATE applications SET company=?, position=?, status=?, applied_date=?, deadline=?, job_url=?, notes=?
                WHERE id=? AND user_id=?""",
                (*application_values(data), application_id, session["user_id"]),
            )
            db.commit()
            flash("Application updated.", "success")
            return redirect(url_for("applications"))
    return render_template("application_form.html", application=data, statuses=STATUSES, editing=True)


@app.post("/applications/<int:application_id>/delete")
@login_required
def delete_application(application_id):
    db = get_db()
    result = db.execute("DELETE FROM applications WHERE id=? AND user_id=?", (application_id, session["user_id"]))
    if result.rowcount == 0:
        abort(404)
    db.commit()
    flash("Application and its interview records deleted.", "success")
    return redirect(url_for("applications"))


def owned_interview(interview_id):
    row = get_db().execute(
        """SELECT i.* FROM interviews i JOIN applications a ON a.id=i.application_id
        WHERE i.id=? AND a.user_id=?""", (interview_id, session["user_id"])
    ).fetchone()
    if row is None:
        abort(404)
    return row


def interview_form():
    data = {key: request.form.get(key, "").strip() for key in
            ("application_id", "interview_date", "interview_type", "notes")}
    try:
        application_id = int(data["application_id"])
        if not 1 <= application_id <= 9223372036854775807:
            raise ValueError
    except ValueError:
        return data, "Choose an application."
    if not get_db().execute("SELECT 1 FROM applications WHERE id=? AND user_id=?",
                            (application_id, session["user_id"])).fetchone():
        return data, "Choose one of your own applications."
    try:
        parsed = datetime.strptime(data["interview_date"], "%Y-%m-%dT%H:%M")
        data["interview_date"] = parsed.strftime("%Y-%m-%dT%H:%M")
    except ValueError:
        return data, "Choose a valid interview date and time."
    if data["interview_type"] not in INTERVIEW_TYPES or len(data["notes"]) > 4000:
        return data, "Choose an interview type and keep notes within 4000 characters."
    data["application_id"] = application_id
    return data, None


@app.route("/interviews", methods=["GET", "POST"])
@login_required
def interviews():
    db = get_db()
    data = {"interview_type": "Technical"}
    if request.method == "POST":
        data, error = interview_form()
        if error:
            flash(error, "danger")
        else:
            db.execute("INSERT INTO interviews (application_id, interview_date, interview_type, notes) VALUES (?, ?, ?, ?)",
                       (data["application_id"], data["interview_date"], data["interview_type"], data["notes"]))
            db.commit()
            flash("Interview scheduled.", "success")
            return redirect(url_for("interviews"))
    rows = db.execute(
        """SELECT i.*, a.company, a.position FROM interviews i JOIN applications a ON a.id=i.application_id
        WHERE a.user_id=? ORDER BY datetime(i.interview_date), i.id""", (session["user_id"],)
    ).fetchall()
    choices = db.execute("SELECT id, company, position FROM applications WHERE user_id=? ORDER BY company, id",
                         (session["user_id"],)).fetchall()
    return render_template("interviews.html", interviews=rows, choices=choices, data=data,
                           types=INTERVIEW_TYPES, now=local_now().strftime("%Y-%m-%dT%H:%M"), editing=False)


@app.route("/interviews/<int:interview_id>/edit", methods=["GET", "POST"])
@login_required
def edit_interview(interview_id):
    db = get_db()
    data = dict(owned_interview(interview_id))
    if request.method == "POST":
        data, error = interview_form()
        if error:
            flash(error, "danger")
        else:
            db.execute(
                """UPDATE interviews SET application_id=?, interview_date=?, interview_type=?, notes=?
                WHERE id=? AND application_id IN (SELECT id FROM applications WHERE user_id=?)""",
                (data["application_id"], data["interview_date"], data["interview_type"], data["notes"],
                 interview_id, session["user_id"]),
            )
            db.commit()
            flash("Interview updated.", "success")
            return redirect(url_for("interviews"))
    choices = db.execute("SELECT id, company, position FROM applications WHERE user_id=? ORDER BY company, id",
                         (session["user_id"],)).fetchall()
    return render_template("interview_edit.html", choices=choices, data=data, types=INTERVIEW_TYPES, editing=True)


@app.post("/interviews/<int:interview_id>/delete")
@login_required
def delete_interview(interview_id):
    db = get_db()
    result = db.execute(
        "DELETE FROM interviews WHERE id=? AND application_id IN (SELECT id FROM applications WHERE user_id=?)",
        (interview_id, session["user_id"]),
    )
    if not result.rowcount:
        abort(404)
    db.commit()
    flash("Interview removed.", "success")
    return redirect(url_for("interviews"))


@app.route("/preparation", methods=["GET", "POST"])
@login_required
def preparation():
    db = get_db()
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        category = request.form.get("category", "")
        if not title or len(title) > 200 or category not in CATEGORIES:
            flash("Enter a task of 1 to 200 characters and choose a category.", "danger")
        else:
            db.execute("INSERT INTO preparation_tasks (user_id, title, category) VALUES (?, ?, ?)",
                       (session["user_id"], title, category))
            db.commit()
            flash("Preparation task added.", "success")
            return redirect(url_for("preparation"))
    tasks = db.execute("SELECT * FROM preparation_tasks WHERE user_id=? ORDER BY completed, id DESC",
                       (session["user_id"],)).fetchall()
    completed = sum(task["completed"] for task in tasks)
    return render_template("preparation.html", tasks=tasks, categories=CATEGORIES, completed=completed)


@app.post("/preparation/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    db = get_db()
    result = db.execute("UPDATE preparation_tasks SET completed=1-completed WHERE id=? AND user_id=?",
                        (task_id, session["user_id"]))
    if not result.rowcount:
        abort(404)
    db.commit()
    return redirect(url_for("preparation"))


@app.post("/preparation/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    db = get_db()
    result = db.execute("DELETE FROM preparation_tasks WHERE id=? AND user_id=?", (task_id, session["user_id"]))
    if not result.rowcount:
        abort(404)
    db.commit()
    flash("Task removed.", "success")
    return redirect(url_for("preparation"))


if __name__ == "__main__":
    app.run()
