"""One-page receipt for a paid membership: the data, a PDF, and the email that carries both.

The email is sent to the address of the signed-in member after the server has confirmed the payment. A problem with the
mail server never undoes a payment: it is written to the payment's event log and the member can ask for a copy again."""
import io
import logging
from decimal import Decimal
from html import escape

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.utils import timezone

log = logging.getLogger(__name__)


def money(x, symbol='Rs. '):
    return f'{symbol}{Decimal(x):,.2f}'


def receipt_data(p):
    """Everything printed on the receipt, in plain values. Used by the API, the PDF and the email."""
    from apps.audit.services import get_setting
    paid_at = timezone.localtime(p.paid_at) if p.paid_at else None
    ref = p.gateway_payment_id or p.gateway_order_id or ''
    return {
        'receipt_no': p.receipt_no, 'gym': get_setting('gym_name'), 'client': p.client.user.full_name, 'email': p.client.user.email,
        'plan': p.plan.name, 'plan_days': p.plan.duration_days,
        'period': f'{p.membership.start_date:%d %b %Y} to {p.membership.end_date:%d %b %Y}' if p.membership else None,
        'original_amount': p.original_amount, 'discount': p.discount_amount, 'amount_paid': p.amount, 'currency': p.currency,
        'paid_at': p.paid_at, 'paid_on': f'{paid_at:%d %b %Y, %I:%M %p}' if paid_at else '', 'status': p.status,
        'offer': p.offer.code if p.offer else None,
        'gateway': p.get_gateway_display() if p.gateway != 'mock' else 'Test payment', 'method_note': p.method_note,
        'reference': ref,
    }


def render_pdf(p):
    """A single A4 page. Built-in fonts only, so it looks the same on every computer."""
    from reportlab.lib.colors import HexColor
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas
    d = receipt_data(p)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    c.setTitle(f'Receipt {d["receipt_no"]}')
    c.setAuthor(d['gym'])
    w, h = A4
    ink, soft, line, lime = HexColor('#111111'), HexColor('#666666'), HexColor('#dddddd'), HexColor('#c3f400')
    m = 48
    c.setFillColor(HexColor('#0b0b0b'))
    c.rect(0, h - 120, w, 120, stroke=0, fill=1)
    c.setFillColor(lime)
    c.rect(0, h - 124, w, 4, stroke=0, fill=1)
    c.setFillColor(HexColor('#ffffff'))
    c.setFont('Helvetica-Bold', 22)
    c.drawString(m, h - 62, d['gym'])
    c.setFont('Helvetica', 10)
    c.setFillColor(HexColor('#bbbbbb'))
    c.drawString(m, h - 82, 'Membership receipt')
    c.setFillColor(lime)
    c.setFont('Helvetica-Bold', 12)
    c.drawRightString(w - m, h - 62, f'Receipt {d["receipt_no"]}')
    c.setFillColor(HexColor('#bbbbbb'))
    c.setFont('Helvetica', 10)
    c.drawRightString(w - m, h - 82, d['paid_on'])

    y = h - 170
    def label(x, yy, text):
        c.setFont('Helvetica-Bold', 8); c.setFillColor(soft); c.drawString(x, yy, text.upper())
    def value(x, yy, text, size=12, bold=False):
        c.setFont('Helvetica-Bold' if bold else 'Helvetica', size); c.setFillColor(ink); c.drawString(x, yy, str(text)[:60])
    label(m, y, 'Billed to');            value(m, y - 18, d['client'], 14, True);  value(m, y - 36, d['email'], 10)
    label(w / 2 + 10, y, 'Payment');     value(w / 2 + 10, y - 18, d['gateway'] + (f' ({d["method_note"]})' if d['method_note'] else ''), 12, True)
    if d['reference']:
        value(w / 2 + 10, y - 36, f'Ref {d["reference"]}', 10)

    y -= 90
    c.setFillColor(HexColor('#f4f4f4')); c.rect(m, y - 8, w - 2 * m, 26, stroke=0, fill=1)
    label(m + 10, y + 4, 'Description'); c.setFont('Helvetica-Bold', 8); c.setFillColor(soft); c.drawRightString(w - m - 10, y + 4, 'AMOUNT')
    y -= 34
    value(m + 10, y, f'{d["plan"]} membership', 13, True)
    c.setFont('Helvetica', 10); c.setFillColor(soft)
    c.drawString(m + 10, y - 16, f'{d["plan_days"]} days' + (f'   |   {d["period"]}' if d['period'] else ''))
    c.setFont('Helvetica', 12); c.setFillColor(ink); c.drawRightString(w - m - 10, y, money(d['original_amount']))
    y -= 40
    c.setStrokeColor(line); c.line(m, y + 12, w - m, y + 12)
    if Decimal(d['discount']) > 0:
        c.setFont('Helvetica', 11); c.setFillColor(soft)
        c.drawString(m + 10, y - 4, f'Offer discount{" (" + d["offer"] + ")" if d["offer"] else ""}')
        c.setFillColor(ink); c.drawRightString(w - m - 10, y - 4, '- ' + money(d['discount']))
        y -= 30
    c.setFillColor(HexColor('#0b0b0b')); c.roundRect(m, y - 40, w - 2 * m, 48, 8, stroke=0, fill=1)
    c.setFillColor(HexColor('#ffffff')); c.setFont('Helvetica-Bold', 11); c.drawString(m + 16, y - 20, 'TOTAL PAID')
    c.setFillColor(lime); c.setFont('Helvetica-Bold', 20); c.drawRightString(w - m - 16, y - 24, money(d['amount_paid']))

    y -= 90
    if d['status'] == 'refunded':
        c.saveState(); c.setFillColor(HexColor('#b91c1c')); c.setFont('Helvetica-Bold', 36); c.translate(w / 2, y - 10); c.rotate(12)
        c.drawCentredString(0, 0, 'REFUNDED'); c.restoreState()
    else:
        c.setFillColor(HexColor('#047857')); c.setFont('Helvetica-Bold', 11); c.drawString(m, y, 'PAID IN FULL')
        c.setFillColor(soft); c.setFont('Helvetica', 10)
        c.drawString(m, y - 16, 'Your membership is active for the dates above. Keep this receipt for your records.')
    c.setStrokeColor(line); c.line(m, 90, w - m, 90)
    c.setFont('Helvetica', 8.5); c.setFillColor(soft)
    c.drawString(m, 72, 'This is a computer-generated receipt and needs no signature. It was sent to the email address on your account.')
    c.drawString(m, 60, f'Questions? Open Support in the Flexoryn app or ask at the front desk.   |   {d["gym"]}')
    c.showPage()
    c.save()
    return buf.getvalue()


def _email_html(d):
    row = lambda k, v: f'<tr><td style="padding:8px 0;color:#6b7280;font-size:14px">{escape(k)}</td><td style="padding:8px 0;text-align:right;font-size:14px;color:#111">{escape(str(v))}</td></tr>'
    rows = row('Plan', f'{d["plan"]} ({d["plan_days"]} days)')
    if d['period']:
        rows += row('Valid', d['period'])
    rows += row('Price', money(d['original_amount'], '₹'))
    if Decimal(d['discount']) > 0:
        rows += row(f'Discount {("(" + d["offer"] + ")") if d["offer"] else ""}', '- ' + money(d['discount'], '₹'))
    rows += row('Paid by', d['gateway'] + (f' ({d["method_note"]})' if d['method_note'] else ''))
    if d['reference']:
        rows += row('Reference', d['reference'])
    return (
        '<!doctype html><html><body style="margin:0;padding:24px;background:#f4f5f7;font-family:Arial,Helvetica,sans-serif;color:#111">'
        '<table role="presentation" align="center" width="100%" style="max-width:520px;background:#fff;border-radius:14px;overflow:hidden">'
        f'<tr><td style="background:#0b0b0b;padding:22px 28px"><p style="margin:0;font-size:20px;font-weight:700;color:#fff">{escape(d["gym"])}</p>'
        f'<p style="margin:4px 0 0;font-size:13px;color:#c3f400">Receipt {escape(d["receipt_no"] or "")}</p></td></tr>'
        f'<tr><td style="padding:24px 28px"><p style="margin:0 0 4px;font-size:16px">Hi {escape(d["client"].split()[0] if d["client"] else "there")},</p>'
        '<p style="margin:0 0 18px;font-size:14px;color:#374151">Thank you. Your payment went through and your membership is active. Your one-page receipt is attached as a PDF.</p>'
        f'<table role="presentation" width="100%" style="border-top:1px solid #e5e7eb;border-bottom:1px solid #e5e7eb">{rows}</table>'
        f'<p style="margin:18px 0 0;font-size:13px;color:#6b7280">Total paid</p><p style="margin:0;font-size:30px;font-weight:700">{money(d["amount_paid"], "₹")}</p>'
        f'<p style="margin:6px 0 0;font-size:12px;color:#6b7280">Paid on {escape(d["paid_on"])}</p>'
        '<p style="margin:22px 0 0;font-size:12px;color:#6b7280">You can open this receipt again any time in the app under Membership. '
        'This is an automatic email, so please do not reply with personal details.</p></td></tr></table></body></html>')


def _email_text(d):
    lines = [f'{d["gym"]} - receipt {d["receipt_no"]}', '', f'Hi {d["client"]},', 'Thank you. Your payment went through and your membership is active.', '',
             f'Plan: {d["plan"]} ({d["plan_days"]} days)']
    if d['period']:
        lines.append(f'Valid: {d["period"]}')
    lines += [f'Price: {money(d["original_amount"])}']
    if Decimal(d['discount']) > 0:
        lines.append(f'Discount: - {money(d["discount"])}')
    lines += [f'Total paid: {money(d["amount_paid"])}', f'Paid on: {d["paid_on"]}', '', 'Your one-page receipt is attached as a PDF.']
    return '\n'.join(lines)


def send_receipt_email(p, *, resend=False):
    """Email the receipt to the member. Returns True when the mail server accepted it. Never raises."""
    from apps.memberships.models import Payment
    if p.status != Payment.Status.PAID or not p.receipt_no:
        return False
    to = p.client.user.email
    if not to:
        return False
    d = receipt_data(p)
    try:
        msg = EmailMultiAlternatives(f'Your receipt {d["receipt_no"]} - {d["gym"]}', _email_text(d), settings.DEFAULT_FROM_EMAIL, [to],
                                     reply_to=[settings.EMAIL_REPLY_TO] if settings.EMAIL_REPLY_TO else None)
        msg.attach_alternative(_email_html(d), 'text/html')
        msg.attach(f'Receipt-{d["receipt_no"]}.pdf', render_pdf(p), 'application/pdf')
        ok = msg.send(fail_silently=False) == 1
    except Exception as exc:  # the payment already succeeded: never fail it because of mail
        from apps.accounts.otp_delivery import diagnose
        log.warning('Receipt email failed: %s', diagnose(exc))
        ok = False
    p.add_event('server', 'receipt_emailed' if ok else 'receipt_email_failed', resend=resend)
    p.save(update_fields=['events', 'updated_at'])
    return ok
