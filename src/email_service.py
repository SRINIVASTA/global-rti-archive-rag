import os
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import streamlit as st


class EnterpriseEmailService:
    """SMTP Pipeline reading [gmail] username and app_password from st.secrets."""

    @staticmethod
    def send_report(
        recipient_string: str,
        attachment_path: str,
        subject: str | None = None,
        body: str | None = None,
    ) -> int:
        if not os.path.exists(attachment_path):
            raise FileNotFoundError(f"Attachment target missing: {attachment_path}")

        try:
            gmail_cfg = st.secrets["gmail"]
            sender_email = str(gmail_cfg["username"]).strip()
            app_password = str(gmail_cfg["app_password"]).strip()
        except Exception as exc:
            raise ValueError("Missing [gmail] username or app_password in Streamlit Secrets.") from exc

        if not sender_email or not app_password:
            raise ValueError("Both 'username' and 'app_password' under [gmail] must be filled in Streamlit Secrets.")

        recipient_list = [email.strip() for email in recipient_string.split(",") if email.strip()]
        if not recipient_list:
            raise ValueError("No valid recipient email addresses found.")

        email_subject = subject or "Automated Briefing: Global Open Government & RTI Research Report"
        email_body = body or (
            "Hello,\n\nPlease find attached the compiled Open Government & RTI Public Records Research Report."
        )

        msg = MIMEMultipart()
        msg["From"] = sender_email
        msg["To"] = ", ".join(recipient_list)
        msg["Subject"] = email_subject
        msg.attach(MIMEText(email_body, "plain"))

        with open(attachment_path, "rb") as f:
            part = MIMEApplication(f.read(), Name=os.path.basename(attachment_path))
            part["Content-Disposition"] = f'attachment; filename="{os.path.basename(attachment_path)}"'
            msg.attach(part)

        smtp_host = "smtp." + "gmail.com"
        server = smtplib.SMTP(smtp_host, 587)
        try:
            server.starttls()
            server.login(sender_email, app_password)
            server.sendmail(sender_email, recipient_list, msg.as_string())
        finally:
            server.quit()

        return len(recipient_list)
