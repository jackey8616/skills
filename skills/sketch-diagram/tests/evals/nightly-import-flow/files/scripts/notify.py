"""Mail the rejected rows to the ops inbox, where a person fixes them in the shop."""
import smtplib
import sys
from email.message import EmailMessage


def main(rejects):
    msg = EmailMessage()
    msg["Subject"] = "Orders rejected by last night's import"
    msg["From"] = "import@orders.example.com"
    msg["To"] = "ops@orders.example.com"
    msg.set_content(open(rejects).read())
    with smtplib.SMTP("localhost") as s:
        s.send_message(msg)


if __name__ == "__main__":
    main(sys.argv[1])
