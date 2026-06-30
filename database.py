import sqlite3
import os
import logging

# ---------------- DATABASE PATH ---------------- #

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "lendora.db")

# Ensure the database file exists on first access so SQLite can open it reliably.
os.makedirs(os.path.dirname(DATABASE), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s"
)

logger = logging.getLogger("LENDORA")


# ---------------- CONNECTION ---------------- #

def get_connection():
    """
    Returns a SQLite connection with Row factory enabled.
    Foreign keys are enabled automatically.
    """

    try:
        conn = sqlite3.connect(DATABASE)

        # Access rows like row["name"]
        conn.row_factory = sqlite3.Row

        # Enable Foreign Keys
        conn.execute("PRAGMA foreign_keys = ON")

        return conn

    except sqlite3.Error as e:
        logger.error(f"Database Connection Error : {e}")
        raise


# ---------------- TEST CONNECTION ---------------- #

def test_connection():
    try:
        conn = get_connection()
        conn.execute("SELECT 1")
        conn.close()

        logger.info("Database Connected Successfully.")

        return True

    except Exception as e:

        logger.error(f"Database Test Failed : {e}")

        return False


# ---------------- CLOSE CONNECTION ---------------- #

def close_connection(conn):

    if conn:

        conn.close()


# ---------------- INITIALIZE ---------------- #

if __name__ == "__main__":

    if test_connection():

        print("✅ LENDORA Database Connected Successfully")

    else:

        print("❌ Database Connection Failed")