from flask import Flask, render_template, request, redirect, url_for, flash
import sqlite3
import os
import uuid
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "findit.db")

app = Flask(__name__)
app.secret_key = os.environ.get("FINDIT_SECRET_KEY", "change-this-secret-key")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

CATEGORIES = ["Electronics", "Accessories", "Documents", "Others"]
ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def valid_required_fields(form, date_field):
    fields = ["item_name", "category", "description", "location", date_field]
    return all(form.get(field, "").strip() for field in fields)


def save_photo(photo):
    if not photo or not photo.filename:
        return None

    filename = secure_filename(photo.filename)
    extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        return False

    photo_name = f"{uuid.uuid4()}_{filename}"
    photo.save(os.path.join(UPLOAD_FOLDER, photo_name))
    return photo_name


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS lost_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_name TEXT NOT NULL,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            location TEXT NOT NULL,
            date_lost TEXT NOT NULL,
            photo TEXT
        )
    """)
    conn.execute("""
    CREATE TABLE IF NOT EXISTS found_items (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        item_name TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        location TEXT NOT NULL,
        date_found TEXT NOT NULL,
        photo TEXT
    )
""")
    conn.commit()
    conn.close()


@app.route("/")
def home():
    query = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()

    conn = get_db()
    lost_items = conn.execute(
        "SELECT *, 'lost' AS status FROM lost_items"
        " WHERE (? = '' OR item_name LIKE ? OR description LIKE ? OR location LIKE ?)"
        " AND (? = '' OR category = ?) "
        " ORDER BY id DESC",
        (query, f"%{query}%", f"%{query}%", f"%{query}%", category, category),
    ).fetchall()
    found_items = conn.execute(
        "SELECT *, 'found' AS status FROM found_items"
        " WHERE (? = '' OR item_name LIKE ? OR description LIKE ? OR location LIKE ?)"
        " AND (? = '' OR category = ?) "
        " ORDER BY id DESC",
        (query, f"%{query}%", f"%{query}%", f"%{query}%", category, category),
    ).fetchall()
    conn.close()

    items = sorted(
        list(lost_items) + list(found_items),
        key=lambda item: item["id"],
        reverse=True,
    )
    return render_template(
        "index.html",
        items=items,
        categories=CATEGORIES,
        query=query,
        selected_category=category,
    )


@app.route("/report-lost", methods=["GET", "POST"])
def report_lost():
    if request.method == "POST":
        if not valid_required_fields(request.form, "date_lost"):
            flash("Please complete all required fields.", "error")
            return redirect(url_for("report_lost"))

        photo_name = save_photo(request.files.get("photo"))
        if photo_name is False:
            flash("Please upload a JPG, PNG, or WebP image.", "error")
            return redirect(url_for("report_lost"))

        conn = get_db()
        conn.execute("""
            INSERT INTO lost_items
            (item_name, category, description, location, date_lost, photo)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            request.form["item_name"].strip(),
            request.form["category"].strip(),
            request.form["description"].strip(),
            request.form["location"].strip(),
            request.form["date_lost"].strip(),
            photo_name,
        ))
        conn.commit()
        conn.close()

        flash("Your lost item has been reported successfully!", "success")
        return redirect(url_for("report_lost"))

    return render_template("report_lost.html", categories=CATEGORIES)


@app.route("/report-found", methods=["GET", "POST"])
def report_found():
    if request.method == "POST":
        if not valid_required_fields(request.form, "date_found"):
            flash("Please complete all required fields.", "error")
            return redirect(url_for("report_found"))

        photo_name = save_photo(request.files.get("photo"))
        if photo_name is False:
            flash("Please upload a JPG, PNG, or WebP image.", "error")
            return redirect(url_for("report_found"))

        conn = get_db()

        conn.execute("""
            INSERT INTO found_items
            (item_name, category, description, location, date_found, photo)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            request.form["item_name"].strip(),
            request.form["category"].strip(),
            request.form["description"].strip(),
            request.form["location"].strip(),
            request.form["date_found"].strip(),
            photo_name,
        ))

        conn.commit()
        conn.close()

        flash("Found item reported successfully!", "success")
        return redirect(url_for("report_found"))

    return render_template("report_found.html", categories=CATEGORIES)


init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
   