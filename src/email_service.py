import os
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import streamlit as st


class EnterpriseEmailService:
    """SMTP Pipeline supporting multi-part payloads for secure document distribution."""

    @staticmethod
    def send_report(
        recipient_string: str,
        attachment_path: str,
        sender_email: str | None = None,
        app_password: str | None = None,
        subject: str | None = None,
        body: str | None = None,
    ):
        if not os.path.exists(attachment_path):
            raise FileNotFoundError(f"Attachment target missing: {attachment_path}")

        email_secrets = st.secrets.get("email", {})
        s_email = sender_email or email_secrets.get("sender_email")
        s_pass = app_password or email_secrets.get("app_password")

        if not s_email or not s_pass:
            raise ValueError("Missing sender_email or app_password in st.secrets['email'].")

        recipient_list = [email.strip() for email in recipient_string.split(",") if email.strip()]
        if not recipient_list:
            raise ValueError("No valid recipient email addresses found.")

        email_subject = subject or email_secrets.get(
            "default_subject", "Automated Briefing: Global Open Government & RTI Research Report"
        )
        email_body = body or (
            "Hello,\n\nPlease find attached the compiled Open Government & RTI Public Records Research Report."
        )

        msg = MIMEMultipart()
        msg["From"] = s_email
        msg["To"] = ", ".join(recipient_list)
        msg["Subject"] = email_subject

        msg.attach(MIMEText(email_body, "plain"))

        with open(attachment_path, "rb") as f:
            part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part["Content-Disposition"] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            msg.attach(part)

        server = smtplib.SMTP("https://gmail.com", 587)
        try:
            server.starttls()
            server.login(s_email, s_pass)
            server.sendmail(s_email, recipient_list, msg.as_string())
        finally:
            server.quit()

        return len(recipient_list)
