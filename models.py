from database import get_connection


def create_tables():
    """Create the SQLite schema if it does not already exist."""
    # This keeps the app and the init_db script on the same database path and schema.

    conn = get_connection()
    cur = conn.cursor()
    conn.execute("PRAGMA foreign_keys = ON")

    # ---------------- USERS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        name TEXT NOT NULL,

        email TEXT UNIQUE NOT NULL,

        mobile TEXT NOT NULL,

        password TEXT NOT NULL,

        aadhaar TEXT,

        pan TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    # ---------------- OTP ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS otps(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        email TEXT,

        name TEXT,

        mobile TEXT,

        password TEXT,

        aadhaar TEXT,

        pan TEXT,

        otp TEXT,

        expires_at INTEGER,

        used INTEGER DEFAULT 0

    )
    """)

    # ---------------- ITEMS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS items(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        owner TEXT,

        item_name TEXT,

        category TEXT,

        price REAL,

        description TEXT,

        image TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    # ---------------- IMAGES ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS images(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        item_id INTEGER,

        filename TEXT,

        FOREIGN KEY(item_id)
        REFERENCES items(id)
        ON DELETE CASCADE

    )
    """)

    # ---------------- BOOKINGS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS bookings(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        username TEXT,

        item_name TEXT,

        from_date TEXT,

        to_date TEXT,

        amount REAL,

        status TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    # ---------------- DELIVERY PARTNERS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS delivery_partners(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        name TEXT,

        lat REAL,

        lng REAL,

        status TEXT

    )
    """)

    # ---------------- WISHLIST ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS wishlist(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        user_email TEXT NOT NULL,

        item_id INTEGER NOT NULL,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        UNIQUE(user_email, item_id),

        FOREIGN KEY(item_id)
        REFERENCES items(id)
        ON DELETE CASCADE

    )
    """)

    # ---------------- REVIEWS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS reviews(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        item_id INTEGER NOT NULL,

        user_name TEXT NOT NULL,

        rating INTEGER NOT NULL,

        review TEXT,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

        FOREIGN KEY(item_id)
        REFERENCES items(id)
        ON DELETE CASCADE

    )
    """)

    # ---------------- NOTIFICATIONS ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS notifications(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        user_email TEXT NOT NULL,

        title TEXT NOT NULL,

        message TEXT NOT NULL,

        is_read INTEGER DEFAULT 0,

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    # ---------------- USER PROFILE ---------------- #

    cur.execute("""
    CREATE TABLE IF NOT EXISTS user_profiles(

        id INTEGER PRIMARY KEY AUTOINCREMENT,

        email TEXT UNIQUE,

        full_name TEXT,

        mobile TEXT,

        address TEXT,

        city TEXT,

        state TEXT,

        pincode TEXT,

        profile_photo TEXT,

        kyc_status TEXT DEFAULT 'Pending',

        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP

    )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":

    create_tables()

    print("✅ All Tables Created Successfully")