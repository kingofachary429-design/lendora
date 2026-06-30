from database import get_connection


def send_notification(user_email, title, message):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO notifications
        (
            user_email,
            title,
            message
        )
        VALUES(?,?,?)
    """, (
        user_email,
        title,
        message
    ))

    conn.commit()
    conn.close()