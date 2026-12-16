from django.conf import settings
from django.core.checks import Error, Tags, Warning, register


@register(Tags.security, deploy=True)
def email_is_ready_for_production(app_configs, **kwargs):
    """One-time codes are sent by email, so a production server with no working mail set-up locks everyone out."""
    problems = []
    if settings.EMAIL_IS_BREVO:
        return problems
    if not settings.EMAIL_IS_SMTP:
        problems.append(Error('Email is not set to SMTP, so sign-in codes would never reach anyone.',
                              hint='Set EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD, or BREVO_API_KEY (see docs/EMAIL_SMTP_SETUP.md).', id='accounts.E001'))
        return problems
    if settings.EMAIL_HOST in ('', 'localhost', '127.0.0.1') or not settings.EMAIL_HOST_USER or not settings.EMAIL_HOST_PASSWORD:
        problems.append(Error('SMTP is selected but the host or login is missing.',
                              hint='Fill EMAIL_HOST, EMAIL_HOST_USER and EMAIL_HOST_PASSWORD, then run: python manage.py test_email --to you@example.com', id='accounts.E002'))
    if not (settings.EMAIL_USE_TLS or settings.EMAIL_USE_SSL):
        problems.append(Warning('SMTP is not encrypted, so the password and the codes cross the network in clear text.',
                                hint='Use EMAIL_USE_TLS=true with port 587, or EMAIL_USE_SSL=true with port 465.', id='accounts.W001'))
    if settings.DEFAULT_FROM_EMAIL.endswith('flexoryn.local>'):
        problems.append(Warning('DEFAULT_FROM_EMAIL is still the placeholder, so providers will reject or spam-folder the mail.',
                                hint='Set DEFAULT_FROM_EMAIL=Flexoryn AI <address you are allowed to send from>.', id='accounts.W002'))
    return problems
