from flask_mail import Mail, Message

mail = Mail()

def init_mail(app):

    app.config["MAIL_SERVER"] = "smtp.gmail.com"
    app.config["MAIL_PORT"] = 587
    app.config["MAIL_USE_TLS"] = True
    app.config["MAIL_USERNAME"] = "YOUR_EMAIL@gmail.com"
    app.config["MAIL_PASSWORD"] = "YOUR_APP_PASSWORD"

    mail.init_app(app)


def send_otp(email, otp):

    msg = Message(
        subject="LENDORA OTP Verification",
        sender="YOUR_EMAIL@gmail.com",
        recipients=[email]
    )

    msg.body = f"""
Hello,

Your LENDORA verification OTP is:

{otp}

This OTP is valid for 5 minutes.

Team LENDORA
"""

    mail.send(msg)