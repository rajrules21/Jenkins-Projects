from contextlib import contextmanager
import os
import re
import sqlite3
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static"),
)
app.secret_key = os.environ.get("FLASK_SECRET_KEY") or os.urandom(24)


def get_db_path() -> str:
    return os.environ.get("DB_PATH", os.path.join(BASE_DIR, "loginapp.db"))


@contextmanager
def get_connection():
    conn = sqlite3.connect(get_db_path())
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def create_table():
    with get_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS accounts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT NOT NULL UNIQUE,
                password TEXT NOT NULL,
                email TEXT NOT NULL
            )
            """
        )
        conn.commit()


create_table()


@app.route("/health")
def health():
    return jsonify({"status": "healthy", "service": "flask-login-app"}), 200


@app.route("/")
def index():
    return render_template("index.html", msg="")


@app.route("/login", methods=["GET", "POST"])
def login():
    msg = ""
    if request.method == "POST" and "username" in request.form and "password" in request.form:
        username = request.form["username"].strip()
        password = request.form["password"]
        with get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT id, username, password FROM accounts WHERE username = ?", (username,))
            account = cursor.fetchone()

        if account and check_password_hash(account[2], password):
            session["loggedin"] = True
            session["id"] = account[0]
            session["username"] = account[1]
            msg = "Logged in successfully!"
            return render_template("index.html", msg=msg)
        msg = "Incorrect username / password!"
    return render_template("login.html", msg=msg)


@app.route("/logout")
def logout():
    session.pop("loggedin", None)
    session.pop("id", None)
    session.pop("username", None)
    return redirect(url_for("login"))


@app.route("/register", methods=["GET", "POST"])
def register():
    msg = ""
    if (
        request.method == "POST"
        and "username" in request.form
        and "password" in request.form
        and "email" in request.form
    ):
        username = request.form["username"].strip()
        password = request.form["password"]
        email = request.form["email"].strip()

        if not username or not password or not email:
            msg = "Please fill out the form!"
        elif not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
            msg = "Invalid email address!"
        elif not re.fullmatch(r"[A-Za-z0-9_]+", username):
            msg = "Username must contain only letters, numbers, and underscores!"
        else:
            hashed_pw = generate_password_hash(password)
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT id FROM accounts WHERE username = ?", (username,))
                if cursor.fetchone():
                    msg = "Account already exists!"
                else:
                    cursor.execute(
                        "INSERT INTO accounts (username, password, email) VALUES (?, ?, ?)",
                        (username, hashed_pw, email),
                    )
                    conn.commit()
                    msg = "You have successfully registered!"
    elif request.method == "POST":
        msg = "Please fill out the form!"
    return render_template("register.html", msg=msg)


if __name__ == "__main__":
    port = int(os.getenv("PORT", "5000"))
    debug_mode = os.getenv("FLASK_DEBUG", "false").lower() == "true"
    app.run(host="0.0.0.0", port=port, debug=debug_mode)
