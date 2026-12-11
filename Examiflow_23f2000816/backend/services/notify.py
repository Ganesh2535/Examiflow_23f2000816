"""Sending email (SMTP, or saved to outbox/ when no server is running) and Google Chat messages."""

import json
import os
import smtplib
import urllib.request
from datetime import datetime
from email.message import EmailMessage
from flask import current_app


def send_email(to, subject, html):
    """Send via SMTP; if unreachable, save to ./outbox so demos still work."""
    cfg = current_app.config
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, cfg["MAIL_FROM"], to
    msg.set_content("This email contains HTML content.")
    msg.add_alternative(html, subtype="html")
    try:
        with smtplib.SMTP(cfg["SMTP_HOST"], cfg["SMTP_PORT"], timeout=5) as s:
            if cfg["SMTP_STARTTLS"]:
                s.starttls()
            if cfg["SMTP_USER"]:
                s.login(cfg["SMTP_USER"], cfg["SMTP_PASSWORD"])
            s.send_message(msg)
        return True
    except Exception as e:  # noqa
        os.makedirs(cfg["OUTBOX_DIR"], exist_ok=True)
        name = f"{datetime.now():%Y%m%d_%H%M%S_%f}_{to.replace('@', '_at_')}.html"
        with open(os.path.join(cfg["OUTBOX_DIR"], name), "w", encoding="utf-8") as f:
            f.write(f"<!-- To: {to} | Subject: {subject} | SMTP error: {e} -->\n{html}")
        current_app.logger.warning("SMTP failed (%s); saved to outbox/%s", e, name)
        return False


def send_gchat(text):
    url = current_app.config["GCHAT_WEBHOOK_URL"]
    if not url:
        return False
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
        )
        urllib.request.urlopen(req, timeout=5)
        return True
    except Exception as e:  # noqa
        current_app.logger.warning("Google Chat webhook failed: %s", e)
        return False
