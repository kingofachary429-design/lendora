from ai import suggest_price
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
import sqlite3
import models
from database import get_connection
from payment_gateway import create_order
from notification_service import send_notification

# Initialize the SQLite schema once when the app starts so routes can use the tables immediately.
# This fixes missing-table errors such as users/otps/items not existing on first run.
models.create_tables()

import os
import re
import time
import secrets
import logging

from functools import wraps
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import bcrypt

# =========================
# Load Environment
# =========================

load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

app = Flask(
    __name__,
    template_folder=os.path.join(BASE_DIR, "templates"),
    static_folder=os.path.join(BASE_DIR, "static")
)

# =========================
# Configuration
# =========================

app.config["SECRET_KEY"] = os.getenv(
    "SECRET_KEY",
    secrets.token_hex(32)
)

UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

ALLOWED_EXTENSIONS = {
    "png",
    "jpg",
    "jpeg",
    "webp"
}

DEV_MODE = os.getenv("DEV_MODE", "True") == "True"

# =========================
# Logging
# =========================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

logger = logging.getLogger("LENDORA")

# =========================
# Login Attempts
# =========================

login_attempts = {}

# =========================
# Helper Functions
# =========================



def allowed_file(filename):

    return (
        "." in filename and
        filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def generate_otp():

    if DEV_MODE:
        return "1234"

    import random
    return str(random.randint(1000, 9999))


def valid_aadhaar(aadhaar):

    return aadhaar.isdigit() and len(aadhaar) == 12


def valid_pan(pan):

    return re.match(
        r"^[A-Z]{5}[0-9]{4}[A-Z]$",
        pan.upper()
    ) is not None


def hash_password(password):

    return generate_password_hash(password)


def is_valid_password_hash(hashed):

    if not isinstance(hashed, str) or not hashed:
        return False

    return bool(re.match(r'^(scrypt:|pbkdf2:|argon2:|\$2[aby]\$)', hashed))


def check_password_hash_compatible(password, hashed):

    if not isinstance(hashed, str) or not hashed:
        return False

    if hashed.startswith(("$2a$", "$2b$", "$2y$")):
        try:
            return bcrypt.checkpw(
                password.encode(),
                hashed.encode()
            )
        except (ValueError, TypeError):
            return False

    try:
        return check_password_hash(
            hashed,
            password
        )

    except ValueError:
        # Legacy plain-text storage can still be upgraded safely.
        return password == hashed


def verify_password(password, hashed):

    return check_password_hash_compatible(password, hashed)


def cleanup_invalid_password_hashes():

    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT id, password FROM users")
    rows = cursor.fetchall()

    invalid_ids = []

    for row in rows:
        stored = row["password"]
        if isinstance(stored, str) and "$" in stored and not is_valid_password_hash(stored):
            invalid_ids.append((row["id"],))

    if invalid_ids:
        cursor.executemany(
            "UPDATE users SET password=NULL WHERE id=?",
            invalid_ids
        )
        conn.commit()
        logger.warning(
            "Cleaned invalid password hashes for %d user(s).",
            len(invalid_ids)
        )

    conn.close()


def login_required(f):

    @wraps(f)
    def wrapper(*args, **kwargs):

        if "user_email" not in session:

            flash(
                "Please login first.",
                "warning"
            )

            return redirect(
                url_for("login")
            )

        return f(*args, **kwargs)

    return wrapper


# ---------------- HOME ---------------- #

@app.before_request
def initialize_security():
    if not hasattr(app, '_security_initialized'):
        cleanup_invalid_password_hashes()
        app._security_initialized = True

@app.route("/")
def home():
    return render_template("index.html")

from flask import render_template

@app.route("/otp")
def otp():
    return redirect(url_for("signup"))


# ---------------- SIGNUP ---------------- #

@app.route("/signup", methods=["GET", "POST"])
def signup():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        mobile = request.form.get("mobile", "").strip()
        password = request.form.get("password", "")
        aadhaar = request.form.get("aadhaar", "").strip()
        pan = request.form.get("pan", "").strip().upper()

        if not all([name, email, mobile, password]):
            flash("Please fill all required fields.", "danger")
            return redirect(url_for("signup"))

        if aadhaar and not valid_aadhaar(aadhaar):
            flash("Invalid Aadhaar Number.", "danger")
            return redirect(url_for("signup"))

        if pan and not valid_pan(pan):
            flash("Invalid PAN Number.", "danger")
            return redirect(url_for("signup"))

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT id FROM users WHERE email=?",
            (email,)
        )

        if cursor.fetchone():
            conn.close()
            flash("Email already registered.", "warning")
            return redirect(url_for("login"))

        # Create user directly (no OTP verification)

        hashed = hash_password(password)

        cursor.execute("""
            INSERT INTO users
            (
                name,
                email,
                mobile,
                password,
                aadhaar,
                pan
            )
            VALUES(?,?,?,?,?,?)
        """, (
            name,
            email,
            mobile,
            hashed,
            aadhaar,
            pan
        ))

        conn.commit()
        conn.close()

        logger.info(f"Created account for {email}")

        flash(
            "Account created successfully.",
            "success"
        )

        return redirect(url_for("login"))

    return render_template("signup.html")


# ---------------- LOGIN ---------------- #

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        ip = request.remote_addr

        attempts = login_attempts.get(ip, [])

        cutoff = time.time() - 300

        attempts = [x for x in attempts if x > cutoff]

        if len(attempts) >= 5:

            flash(
                "Too many login attempts. Try again later.",
                "danger"
            )

            return redirect(url_for("login"))

        email = request.form.get(
            "email",
            ""
        ).strip().lower()

        password = request.form.get(
            "password",
            ""
        )

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT * FROM users WHERE email=?",
            (email,)
        )

        user = cursor.fetchone()

        if user and verify_password(password, user["password"]):
            if not is_valid_password_hash(user["password"]):
                try:
                    updated_hash = hash_password(password)
                    cursor.execute(
                        "UPDATE users SET password=? WHERE email=?",
                        (updated_hash, email)
                    )
                    conn.commit()
                except Exception:
                    logger.exception("Failed to upgrade legacy password hash for %s", email)

            login_attempts[ip] = []
            session["user_email"] = email
            session["user_name"] = user["name"]

            flash("Welcome back!", "success")
            conn.close()
            return redirect(url_for("dashboard"))

        attempts.append(time.time())
        login_attempts[ip] = attempts

        conn.close()
        flash("Invalid Email or Password.", "danger")
        return redirect(url_for("login"))

    return render_template("login.html")
# ---------------- DASHBOARD ---------------- #

@app.route("/dashboard")
@login_required
def dashboard():

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM items
        ORDER BY id DESC
    """)

    items = cur.fetchall()

    items_with_images = []

    for item in items:

        cur.execute(
            "SELECT filename FROM images WHERE item_id=? LIMIT 1",
            (item["id"],)
        )

        image = cur.fetchone()

        items_with_images.append({
            "item": item,
            "image": image["filename"] if image else None
        })

    cur.execute("""
        SELECT
            name,
            lat,
            lng,
            status
        FROM delivery_partners
    """)

    partners = cur.fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        items=items_with_images,
        partners=partners
    )


# ---------------- UPLOAD ---------------- #

@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():

    if request.method == "POST":

        owner = session.get("user_name")

        item_name = request.form.get("item_name")
        category = request.form.get("category")
        price = request.form.get("price")
        description = request.form.get("description")

        if not all([item_name, category, price]):

            flash(
                "Please fill required fields.",
                "danger"
            )

            return redirect(url_for("upload"))

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO items
            (
                owner,
                item_name,
                category,
                price,
                description,
                image
            )
            VALUES(?,?,?,?,?,?)
        """, (
            owner,
            item_name,
            category,
            price,
            description,
            "demo.jpg"
        ))

        item_id = cursor.lastrowid

        files = request.files.getlist("images")

        for file in files:

            if file and file.filename:

                if not allowed_file(file.filename):
                    continue

                filename = secure_filename(file.filename)

                filename = (
                    f"{int(time.time())}_{filename}"
                )

                file.save(
                    os.path.join(
                        app.config["UPLOAD_FOLDER"],
                        filename
                    )
                )

                cursor.execute(
                    """
                    INSERT INTO images
                    (item_id,filename)
                    VALUES(?,?)
                    """,
                    (item_id, filename)
                )

        conn.commit()
        conn.close()

        flash(
            "Item uploaded successfully.",
            "success"
        )

        return redirect(url_for("items"))

    return render_template("upload.html")


# ---------------- ITEMS ---------------- #

@app.route("/items")
def items():

    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    conn = get_connection()
    cursor = conn.cursor()

    query = """
        SELECT *
        FROM items
        WHERE 1=1
    """

    params = []

    if search:
        query += """
        AND (
            item_name LIKE ?
            OR description LIKE ?
        )
        """

        params.extend([
            f"%{search}%",
            f"%{search}%"
        ])

    if category:
        query += " AND category=? "
        params.append(category)

    query += " ORDER BY id DESC "

    cursor.execute(query, params)

    items = cursor.fetchall()

    items_with_images = []

    for it in items:

        cursor.execute(
            "SELECT filename FROM images WHERE item_id=?",
            (it["id"],)
        )

        imgs = [x[0] for x in cursor.fetchall()]

        items_with_images.append({

            "item": it,

            "images": imgs

        })

    conn.close()

    return render_template(
        "items.html",
        items=items_with_images,
        search=search,
        category=category
    )


# OTP verification removed — users are created directly during signup.


# ---------------- AI PRICE ---------------- #

@app.route("/ai_price", methods=["POST"])
def ai_price():

    category = request.form.get("category")
    price = request.form.get("price")

    prediction = suggest_price(
        category,
        price
    )

    return jsonify({
        "success": True,
        "suggested_price": prediction
    })
# ---------------- BOOKING ---------------- #

@app.route("/booking", methods=["GET", "POST"])
@login_required
def booking():

    if request.method == "POST":

        username = session.get("user_name")

        item_name = request.form.get("item_name")
        from_date = request.form.get("from_date")
        to_date = request.form.get("to_date")
        amount = request.form.get("amount")

        if not all([item_name, from_date, to_date, amount]):

            flash(
                "Please fill all required fields.",
                "danger"
            )

            return redirect(url_for("booking"))

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            INSERT INTO bookings
            (
                username,
                item_name,
                from_date,
                to_date,
                amount,
                status
            )
            VALUES(?,?,?,?,?,?)
        """, (
            username,
            item_name,
            from_date,
            to_date,
            amount,
            "Booked"
        ))

        conn.commit()
        conn.close()

        flash(
            "Booking Successful!",
            "success"
        )

        return redirect(url_for("payment"))

    return render_template("booking.html")


# ---------------- PAYMENT ---------------- #

@app.route("/payment")
@login_required
def payment():

    return render_template("payment.html")


# ---------------- BOOKING HISTORY ---------------- #

@app.route("/booking_history")
@login_required
def booking_history():

    username = session.get("user_name")

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            item_name,
            from_date,
            to_date,
            amount,
            status
        FROM bookings
        WHERE username=?
        ORDER BY id DESC
    """, (
        username,
    ))

    bookings = cur.fetchall()

    conn.close()

    return render_template(
        "booking_history.html",
        bookings=bookings
    )


# ---------------- LOGOUT ---------------- #

@app.route("/logout")
@login_required
def logout():

    session.clear()

    flash(
        "Logged out successfully.",
        "success"
    )

    return redirect(url_for("login"))


# ---------------- ERROR HANDLERS ---------------- #

@app.errorhandler(404)
def page_not_found(error):

    return render_template(
        "404.html"
    ), 404


@app.errorhandler(500)
def internal_server(error):

    logger.exception(error)

    return render_template(
        "500.html"
    ), 500


# ---------------- SECURITY HEADERS ---------------- #

@app.after_request
def add_security_headers(response):

    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

    return response


# ---------------- START APPLICATION ---------------- #

if __name__ == "__main__":

    logger.info("LENDORA Startup Server Started")

    app.run(
        host="0.0.0.0",
        port=5000,
        debug=DEV_MODE
    )


@app.route("/admin")
@login_required
def admin():

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) total FROM users")
    total_users = cur.fetchone()["total"]

    cur.execute("SELECT COUNT(*) total FROM items")
    total_items = cur.fetchone()["total"]

    cur.execute("SELECT COUNT(*) total FROM bookings")
    total_bookings = cur.fetchone()["total"]

    cur.execute("SELECT IFNULL(SUM(amount),0) revenue FROM bookings")
    revenue = cur.fetchone()["revenue"]

    cur.execute("""
        SELECT *
        FROM bookings
        ORDER BY id DESC
        LIMIT 10
    """)

    bookings = cur.fetchall()

    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        total_items=total_items,
        total_bookings=total_bookings,
        revenue=revenue,
        bookings=bookings
    ) 
from gemini_ai import ask_lendora


@app.route("/chatbot", methods=["POST"])
def chatbot():

    question = request.json.get("question")

    answer = ask_lendora(question)

    return jsonify({
        "answer": answer
    })
# ---------------- WISHLIST ---------------- #

@app.route("/wishlist")
@login_required
def wishlist():

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            items.*
        FROM wishlist
        JOIN items
        ON wishlist.item_id = items.id
        WHERE wishlist.user_email=?
    """, (
        session["user_email"],
    ))

    items = cur.fetchall()

    conn.close()

    return render_template(
        "wishlist.html",
        items=items
    )


@app.route("/wishlist/add/<int:item_id>")
@login_required
def add_to_wishlist(item_id):

    conn = get_connection()
    cur = conn.cursor()

    try:

        cur.execute("""
            INSERT INTO wishlist
            (
                user_email,
                item_id
            )
            VALUES(?,?)
        """, (
            session["user_email"],
            item_id
        ))

        conn.commit()

        flash(
            "Added to Wishlist ❤️",
            "success"
        )

    except:

        flash(
            "Item already exists in Wishlist.",
            "warning"
        )

    conn.close()

    return redirect(url_for("items"))


@app.route("/wishlist/remove/<int:item_id>")
@login_required
def remove_wishlist(item_id):

    conn = get_connection()

    cur = conn.cursor()

    cur.execute("""
        DELETE FROM wishlist
        WHERE
        user_email=?
        AND item_id=?
    """, (
        session["user_email"],
        item_id
    ))

    conn.commit()

    conn.close()

    flash(
        "Removed from Wishlist.",
        "success"
    )

    return redirect(url_for("wishlist"))
# ---------------- REVIEWS ---------------- #

@app.route("/review/<int:item_id>", methods=["GET", "POST"])
@login_required
def review(item_id):

    conn = get_connection()
    cur = conn.cursor()

    if request.method == "POST":

        rating = request.form.get("rating")
        review = request.form.get("review")

        cur.execute("""
            INSERT INTO reviews
            (
                item_id,
                user_name,
                rating,
                review
            )
            VALUES(?,?,?,?)
        """, (
            item_id,
            session["user_name"],
            rating,
            review
        ))

        conn.commit()

        flash(
            "Review Submitted Successfully!",
            "success"
        )

    cur.execute("""
        SELECT *
        FROM reviews
        WHERE item_id=?
        ORDER BY id DESC
    """, (
        item_id,
    ))

    reviews = cur.fetchall()

    conn.close()

    return render_template(
        "review.html",
        reviews=reviews,
        item_id=item_id
    )
@app.route("/create_payment/<int:amount>")
@login_required
def create_payment(amount):

    order = create_order(amount)

    return render_template(
        "razorpay.html",
        order=order,
        key="YOUR_RAZORPAY_KEY_ID"
    )
@app.route("/tracking")
@login_required
def tracking():

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            name,
            lat,
            lng,
            status
        FROM delivery_partners
    """)

    partners = cur.fetchall()

    conn.close()

    return render_template(
        "tracking.html",
        partners=partners
    )


@app.route("/notifications")
@login_required
def notifications():

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT *
        FROM notifications
        WHERE user_email=?
        ORDER BY id DESC
    """, (
        session["user_email"],
    ))

    notifications = cur.fetchall()

    conn.close()

    return render_template(
        "notifications.html",
        notifications=notifications
    )
@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():

    conn = get_connection()
    cur = conn.cursor()

    if request.method == "POST":

        full_name = request.form["full_name"]
        mobile = request.form["mobile"]
        address = request.form["address"]
        city = request.form["city"]
        state = request.form["state"]
        pincode = request.form["pincode"]

        cur.execute("""
        INSERT OR REPLACE INTO user_profiles
        (
            email,
            full_name,
            mobile,
            address,
            city,
            state,
            pincode
        )
        VALUES(?,?,?,?,?,?,?)
        """,(
            session["user_email"],
            full_name,
            mobile,
            address,
            city,
            state,
            pincode
        ))

        conn.commit()

        flash("Profile Updated Successfully","success")

    cur.execute(
        "SELECT * FROM user_profiles WHERE email=?",
        (session["user_email"],)
    )

    profile = cur.fetchone()

    conn.close()

    return render_template(
        "profile.html",
        profile=profile
    )


@app.route("/owner_dashboard")
@login_required
def owner_dashboard():

    conn = get_connection()
    cur = conn.cursor()

    owner = session["user_name"]

    cur.execute(
        "SELECT COUNT(*) total FROM items WHERE owner=?",
        (owner,)
    )
    total_items = cur.fetchone()["total"]

    cur.execute("""
        SELECT COUNT(*) total
        FROM bookings
        WHERE item_name IN (
            SELECT item_name
            FROM items
            WHERE owner=?
        )
    """, (owner,))
    total_bookings = cur.fetchone()["total"]

    cur.execute("""
        SELECT IFNULL(SUM(amount),0) revenue
        FROM bookings
        WHERE item_name IN (
            SELECT item_name
            FROM items
            WHERE owner=?
        )
    """, (owner,))
    revenue = cur.fetchone()["revenue"]

    cur.execute("""
        SELECT *
        FROM items
        WHERE owner=?
        ORDER BY id DESC
    """, (owner,))
    my_items = cur.fetchall()

    conn.close()

    return render_template(
        "owner_dashboard.html",
        total_items=total_items,
        total_bookings=total_bookings,
        revenue=revenue,
        my_items=my_items
    )