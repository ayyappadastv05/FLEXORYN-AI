"""Sends one-time codes through SMTP or Brevo's HTTPS transactional email API."""
import logging

from django.conf import settings
from django.core.mail import EmailMultiAlternatives

log = logging.getLogger(__name__)


class OtpDeliveryError(Exception):
    pass


def _subject_and_text(code, purpose):
    what = 'finish creating your account' if purpose == 'register' else 'sign in'
    minutes = max(settings.OTP_TTL_SECONDS // 60, 1)
    return (f'Your Flexoryn AI code: {code}',
            f'Your Flexoryn AI code to {what} is {code}.\nIt works once and expires in {minutes} minutes.\n'
            'If you did not ask for it, ignore this message. Nobody from the gym will ever ask you for this code.')


def _html(code, purpose):
    what = 'finish creating your account' if purpose == 'register' else 'sign in'
    minutes = max(settings.OTP_TTL_SECONDS // 60, 1)
    return (
        '<!doctype html><html><body style="margin:0;padding:24px;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#1c1f26">'
        '<table role="presentation" align="center" width="100%" style="max-width:440px;background:#ffffff;border-radius:12px;padding:28px">'
        '<tr><td><p style="margin:0 0 4px;font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#6b7280">Flexoryn AI</p>'
        f'<p style="margin:0 0 18px;font-size:16px">Use this code to {what}:</p>'
        f'<p style="margin:0 0 18px;font-size:34px;font-weight:700;letter-spacing:.35em;font-family:Consolas,Menlo,monospace">{code}</p>'
        f'<p style="margin:0 0 10px;font-size:14px;color:#374151">It works once and expires in {minutes} minutes.</p>'
        '<p style="margin:0;font-size:12px;color:#6b7280">If you did not ask for it, ignore this message. '
        'Nobody from the gym will ever ask you for this code.</p></td></tr></table></body></html>')


def diagnose(exc):
    """A short, plain reason for an SMTP failure, for the server log and the test_email command. Never includes the password."""
    import smtplib
    import socket
    import ssl
    if isinstance(exc, smtplib.SMTPAuthenticationError):
        return 'The mail server rejected the user name or password (EMAIL_HOST_USER / EMAIL_HOST_PASSWORD). Gmail and Outlook need an app password, not the normal one.'
    if isinstance(exc, smtplib.SMTPSenderRefused):
        return 'The mail server does not allow this From address. Set DEFAULT_FROM_EMAIL to an address your provider has verified.'
    if isinstance(exc, smtplib.SMTPRecipientsRefused):
        return 'The mail server refused the recipient address.'
    if isinstance(exc, smtplib.SMTPNotSupportedError):
        return 'The server does not offer the requested feature. Check EMAIL_USE_TLS (port 587) versus EMAIL_USE_SSL (port 465).'
    if isinstance(exc, (ssl.SSLError, ssl.CertificateError)):
        return 'The secure connection failed. Use port 587 with EMAIL_USE_TLS=true, or port 465 with EMAIL_USE_SSL=true, and check the host name.'
    if isinstance(exc, (socket.timeout, TimeoutError)):
        return 'The mail server did not answer in time. Check EMAIL_HOST and EMAIL_PORT, and that the host allows outgoing mail on that port.'
    if isinstance(exc, (smtplib.SMTPConnectError, smtplib.SMTPServerDisconnected, ConnectionError, socket.gaierror, OSError)):
        return 'Could not connect to the mail server. Check EMAIL_HOST and EMAIL_PORT; some hosts block outgoing mail ports.'
    if isinstance(exc, smtplib.SMTPException):
        return f'The mail server replied with an error ({exc.__class__.__name__}).'
    return f'Unexpected error ({exc.__class__.__name__}).'


def send_email(destination, code, purpose):
    subject, body = _subject_and_text(code, purpose)
    if settings.EMAIL_IS_BREVO:
        import requests
        payload = {
            'sender': {'name': settings.BREVO_SENDER_NAME, 'email': settings.BREVO_SENDER_EMAIL},
            'to': [{'email': destination}],
            'subject': subject,
            'textContent': body,
            'htmlContent': _html(code, purpose),
        }
        if settings.EMAIL_REPLY_TO:
            payload['replyTo'] = {'email': settings.EMAIL_REPLY_TO}
        try:
            response = requests.post(
                'https://api.brevo.com/v3/smtp/email',
                headers={'api-key': settings.BREVO_API_KEY, 'accept': 'application/json',
                         'content-type': 'application/json'},
                json=payload, timeout=settings.EMAIL_TIMEOUT)
            if response.status_code not in (200, 201, 202):
                log.warning('Brevo OTP email failed: HTTP %s', response.status_code)
                raise OtpDeliveryError('The email provider rejected the message. Check the Brevo sender and API key.')
            return
        except requests.RequestException as exc:
            log.warning('Brevo OTP email request failed: %s', exc.__class__.__name__)
            raise OtpDeliveryError('The email provider could not be reached. Please try again.') from exc
    try:
        message = EmailMultiAlternatives(subject, body, settings.DEFAULT_FROM_EMAIL, [destination],
                                         reply_to=[settings.EMAIL_REPLY_TO] if settings.EMAIL_REPLY_TO else None)
        message.attach_alternative(_html(code, purpose), 'text/html')
        if message.send(fail_silently=False) != 1:
            raise OtpDeliveryError('The mail server did not accept the message.')
    except Exception as exc:  # SMTP down, refused, bad credentials
        log.warning('OTP email failed: %s', diagnose(exc))
        raise OtpDeliveryError('The email could not be sent.') from exc
    if not settings.EMAIL_IS_SMTP:
        log.warning('[console email] NOT SENT: SMTP is not set up, so this code only appears in this window. See docs/EMAIL_SMTP_SETUP.md')


def is_live():
    """True when a real email provider is configured."""
    smtp_ready = bool(settings.EMAIL_IS_SMTP and settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD)
    return bool(settings.EMAIL_IS_CONFIGURED or smtp_ready)
