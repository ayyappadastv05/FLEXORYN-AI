"""Django email backend that sends transactional mail through Brevo's HTTPS API."""
import base64
import logging
from email.utils import parseaddr

import requests
from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend

logger = logging.getLogger(__name__)


class BrevoEmailBackend(BaseEmailBackend):
    """Send Django EmailMessage objects through Brevo (HTTPS, port 443)."""

    endpoint = "https://api.brevo.com/v3/smtp/email"

    def send_messages(self, email_messages):
        if not email_messages:
            return 0
        api_key = getattr(settings, "BREVO_API_KEY", "")
        sender_email = getattr(settings, "BREVO_SENDER_EMAIL", "")
        sender_name = getattr(settings, "BREVO_SENDER_NAME", "Flexoryn AI")
        if not api_key or not sender_email:
            logger.error("Brevo email is selected but BREVO_API_KEY or BREVO_SENDER_EMAIL is missing.")
            if self.fail_silently:
                return 0
            raise RuntimeError("Brevo email is not configured. Set BREVO_API_KEY and BREVO_SENDER_EMAIL.")

        sent = 0
        session = requests.Session()
        for message in email_messages:
            recipients = message.recipients()
            if not recipients:
                continue
            from_name, from_email = parseaddr(message.from_email or "")
            payload = {
                "sender": {"name": from_name or sender_name, "email": from_email or sender_email},
                "to": [{"email": address} for address in message.to] or [{"email": address} for address in recipients],
                "subject": message.subject or "Flexoryn AI",
            }
            html_body = None
            for alternative, mimetype in getattr(message, "alternatives", []):
                if mimetype == "text/html":
                    html_body = alternative
                    break
            if message.content_subtype == "html":
                html_body = message.body
            if html_body is not None:
                payload["htmlContent"] = html_body
                payload["textContent"] = message.body if message.content_subtype != "html" else ""
            else:
                payload["textContent"] = message.body
            attachments = []
            for att in getattr(message, "attachments", []):   # receipts carry a PDF
                if isinstance(att, tuple) and len(att) == 3:
                    name, content, _mimetype = att
                    raw = content.encode() if isinstance(content, str) else bytes(content)
                    attachments.append({"name": name, "content": base64.b64encode(raw).decode()})
            if attachments:
                payload["attachment"] = attachments
            cc = list(getattr(message, "cc", []) or [])
            if cc:
                payload["cc"] = [{"email": a} for a in cc]
            reply_to = getattr(message, "reply_to", None)
            if reply_to:
                payload["replyTo"] = {"email": reply_to[0]}
            try:
                response = session.post(
                    self.endpoint,
                    headers={
                        "accept": "application/json",
                        "api-key": api_key,
                        "content-type": "application/json",
                    },
                    json=payload,
                    timeout=15,
                )
                response.raise_for_status()
                sent += 1
            except requests.RequestException as exc:
                logger.warning("Brevo transactional email request failed: %s", exc.__class__.__name__)
                if not self.fail_silently:
                    raise
        return sent
