import os, smtplib
from email.mime.text import MIMEText
from email.utils import formataddr
from src.utils.logging import log
from src.utils.config import config

def send_email(subject: str, body: str) -> bool:
    if not (config.email.smtp_host and config.email.smtp_user and config.email.smtp_pass and config.email.email_to):
        log("email_skip", reason="smtp_not_configured")
        return False
    try:
        msg = MIMEText(body, "plain", "utf-8")
        msg["From"] = formataddr(["StockAgent", config.email.email_from or config.email.smtp_user])
        msg["To"] = ", ".join(config.email.email_to)
        msg["Subject"] = subject
        s = smtplib.SMTP(config.email.smtp_host, config.email.smtp_port, timeout=15)
        s.starttls()
        s.login(config.email.smtp_user, config.email.smtp_pass)
        s.sendmail(config.email.email_from or config.email.smtp_user, config.email.email_to, msg.as_string())
        s.quit()
        log("email_sent", subject=subject)
        return True
    except Exception as e:
        log("email_fail", error=str(e))
        return False

def send_sms(text: str) -> bool:
    # TODO: integrate Aliyun SMS here if needed
    log("sms_stub", text=text[:200])
    return False
