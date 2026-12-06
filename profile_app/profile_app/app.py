"""
Additional Exercise 3: Profile Management with Image Upload (Flask)

Requirements covered
    Input        : display name (text) + file upload (.jpg, .png, .jpeg only)
    Calculations : - check file extension AND MIME type (plus the file signature)
                   - secure filename via werkzeug.utils.secure_filename
                   - save image to static/uploads
                   - store image filename + display name in the users (profile) table
                   - users can only update THEIR OWN profile (current_user.id)
    Output       : dashboard with picture + updated name, flash message on update,
                   image rendered with url_for('static', filename='uploads/' + ...)
"""

import os
import sqlite3
import uuid

from flask import (Flask, flash, g, redirect, render_template, request,
                   url_for)
from flask_login import (LoginManager, UserMixin, current_user, login_required,
                         login_user, logout_user)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

# ----------------------------------------------------------------------
# Configuration
# ----------------------------------------------------------------------
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "profile_app.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_MIME_TYPES = {"image/jpeg", "image/png"}
MAX_UPLOAD_BYTES = 2 * 1024 * 1024          # 2 MB

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_BYTES

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message_category = "warning"


# ----------------------------------------------------------------------
# Database helpers
# ----------------------------------------------------------------------
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id             INTEGER PRIMARY KEY AUTOINCREMENT,
            username       TEXT NOT NULL UNIQUE,
            password_hash  TEXT NOT NULL,
            display_name   TEXT NOT NULL,
            image_filename TEXT
        )
    """)
    db.commit()
    db.close()


# ----------------------------------------------------------------------
# User model for Flask-Login
# ----------------------------------------------------------------------
class User(UserMixin):
    def __init__(self, row):
        self.id = row["id"]
        self.username = row["username"]
        self.display_name = row["display_name"]
        self.image_filename = row["image_filename"]


@login_manager.user_loader
def load_user(user_id):
    row = get_db().execute(
        "SELECT * FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    return User(row) if row else None


# ----------------------------------------------------------------------
# Upload validation helpers
# ----------------------------------------------------------------------
def allowed_extension(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def allowed_mime_type(file_storage):
    return file_storage.mimetype in ALLOWED_MIME_TYPES


def has_image_signature(file_storage):
    """Check the first bytes of the file (the 'magic number') for JPEG or PNG."""
    header = file_storage.stream.read(8)
    file_storage.stream.seek(0)
    return header.startswith(b"\xff\xd8\xff") or header.startswith(b"\x89PNG\r\n\x1a\n")


def build_secure_filename(original_name, user_id):
    """secure_filename() + a user id and random token so names never collide."""
    stem, ext = os.path.splitext(original_name)
    stem = secure_filename(stem) or "image"
    ext = ext.lower().lstrip(".")
    return f"user{user_id}_{uuid.uuid4().hex[:10]}_{stem}.{ext}"


# ----------------------------------------------------------------------
# Routes
# ----------------------------------------------------------------------
@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        display_name = request.form.get("display_name", "").strip()
        password = request.form.get("password", "")

        if not username or not display_name or len(password) < 6:
            flash("Fill in all fields. Password must be at least 6 characters.", "danger")
            return render_template("register.html")

        db = get_db()
        try:
            db.execute(
                "INSERT INTO users (username, password_hash, display_name) "
                "VALUES (?, ?, ?)",
                (username, generate_password_hash(password), display_name),
            )
            db.commit()
        except sqlite3.IntegrityError:
            flash("That username is already taken.", "danger")
            return render_template("register.html")

        flash("Account created. Please log in.", "success")
        return redirect(url_for("login"))

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        row = get_db().execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()

        if row and check_password_hash(row["password_hash"], password):
            login_user(User(row))
            flash(f"Welcome back, {row['display_name']}!", "success")
            return redirect(url_for("dashboard"))

        flash("Invalid username or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been logged out.", "success")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html", user=current_user)


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        display_name = request.form.get("display_name", "").strip()
        file = request.files.get("profile_image")

        if not display_name:
            flash("Display name cannot be empty.", "danger")
            return redirect(url_for("profile"))

        new_filename = None

        # A file was chosen -> validate it
        if file and file.filename:
            if not allowed_extension(file.filename):
                flash("Invalid file type. Only .jpg, .jpeg and .png are allowed.", "danger")
                return redirect(url_for("profile"))
            if not allowed_mime_type(file):
                flash("Invalid MIME type. The file must be a JPEG or PNG image.", "danger")
                return redirect(url_for("profile"))
            if not has_image_signature(file):
                flash("The file content is not a real JPEG/PNG image.", "danger")
                return redirect(url_for("profile"))

            new_filename = build_secure_filename(file.filename, current_user.id)
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], new_filename))

        # Only the logged-in user's own row is updated (id comes from current_user,
        # never from the form). COALESCE keeps the old picture if no new one was sent.
        db = get_db()
        old_filename = current_user.image_filename
        db.execute(
            "UPDATE users SET display_name = ?, "
            "image_filename = COALESCE(?, image_filename) WHERE id = ?",
            (display_name, new_filename, current_user.id),
        )
        db.commit()

        # Remove the replaced picture so the uploads folder does not fill up
        if new_filename and old_filename:
            old_path = os.path.join(
                app.config["UPLOAD_FOLDER"], os.path.basename(old_filename)
            )
            if os.path.exists(old_path):
                os.remove(old_path)

        flash("Profile updated successfully!", "success")
        return redirect(url_for("dashboard"))

    return render_template("profile.html", user=current_user)


@app.errorhandler(413)
def file_too_large(error):
    flash("File too large. Maximum size is 2 MB.", "danger")
    return redirect(url_for("profile"))


init_db()

if __name__ == "__main__":
    app.run(debug=True)
