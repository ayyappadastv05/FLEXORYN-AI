"""One-page receipt: created when a payment is confirmed, emailed to the member, downloadable, and private."""
import io

import pytest
from django.core import mail
from pypdf import PdfReader

from apps.memberships.models import Payment

from .test_payments import pay
from .factories import make_offer, make_plan

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan(db):
    return make_plan()


def paid(as_client, plan, django_capture_on_commit_callbacks, coupon=None):
    with django_capture_on_commit_callbacks(execute=True):
        _, v = pay(as_client, plan.id, coupon)
    assert v.status_code == 200, v.data
    return Payment.objects.get(receipt_no=v.data['receipt_no'])


def test_the_member_gets_the_receipt_by_email_with_a_one_page_pdf(as_client, client_user, plan, django_capture_on_commit_callbacks):
    p = paid(as_client, plan, django_capture_on_commit_callbacks)
    assert len(mail.outbox) == 1
    m = mail.outbox[0]
    assert m.to == [client_user.email] and p.receipt_no in m.subject
    assert '₹' in m.alternatives[0][0] and p.receipt_no in m.alternatives[0][0]
    name, data, kind = m.attachments[0]
    assert kind == 'application/pdf' and name == f'Receipt-{p.receipt_no}.pdf'
    pdf = PdfReader(io.BytesIO(data))
    assert len(pdf.pages) == 1
    text = pdf.pages[0].extract_text()
    assert p.receipt_no in text and 'TOTAL PAID' in text and client_user.full_name in text
    assert Payment.objects.get(pk=p.pk).events[-1]['event'] == 'receipt_emailed'


def test_no_email_for_a_failed_or_unpaid_payment(as_client, plan, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        o = as_client.post('/api/payments/create-order/', {'plan': plan.id}, format='json').data
        as_client.post('/api/payments/report-failure/', {'order_id': o['order_id'], 'reason': 'x'}, format='json')
    assert mail.outbox == []


def test_a_repeat_verify_does_not_send_a_second_email(as_client, plan, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        order, v = pay(as_client, plan.id)
        chk = as_client.post('/api/payments/mock-checkout/', {'order_id': order.data['order_id'], 'outcome': 'success'}, format='json').data
        as_client.post('/api/payments/verify/', {k: chk[k] for k in ('order_id', 'payment_id', 'signature')}, format='json')
    assert len(mail.outbox) == 1


def test_a_mail_problem_never_undoes_the_payment(as_client, client_user, plan, monkeypatch, django_capture_on_commit_callbacks):
    def boom(self, fail_silently=False):
        raise OSError('mail server down')
    monkeypatch.setattr('django.core.mail.EmailMultiAlternatives.send', boom)
    p = paid(as_client, plan, django_capture_on_commit_callbacks)
    p.refresh_from_db()
    assert p.status == 'paid' and p.membership_id and p.events[-1]['event'] == 'receipt_email_failed'


def test_discount_shows_on_the_receipt_and_the_pdf(as_client, plan, django_capture_on_commit_callbacks):
    make_offer(code='SAVE10', kind='percent', value=10)
    p = paid(as_client, plan, django_capture_on_commit_callbacks, coupon='SAVE10')
    pdf = PdfReader(io.BytesIO(mail.outbox[-1].attachments[0][1])).pages[0].extract_text()
    assert 'SAVE10' in pdf and 'Offer discount' in pdf
    assert as_client.get(f'/api/payments/{p.pk}/receipt/').data['offer'] == 'SAVE10'


def test_download_pdf_and_email_a_copy(as_client, client_user, plan, django_capture_on_commit_callbacks):
    p = paid(as_client, plan, django_capture_on_commit_callbacks)
    r = as_client.get(f'/api/payments/{p.pk}/receipt-pdf/')
    assert r.status_code == 200 and r['Content-Type'] == 'application/pdf' and r.content[:4] == b'%PDF'
    mail.outbox.clear()
    r = as_client.post(f'/api/payments/{p.pk}/email-receipt/')
    assert r.status_code == 200 and r.data['sent'] is True and mail.outbox[0].to == [client_user.email]


def test_receipts_are_private(as_client, as_trainer, as_maint, as_admin, other_client_user, plan, django_capture_on_commit_callbacks):
    p = paid(as_client, plan, django_capture_on_commit_callbacks)
    from .conftest import client_for
    other = client_for(other_client_user)
    for c in (other, as_trainer, as_maint):
        for url, method in ((f'/api/payments/{p.pk}/receipt/', 'get'), (f'/api/payments/{p.pk}/receipt-pdf/', 'get'), (f'/api/payments/{p.pk}/email-receipt/', 'post')):
            assert getattr(c, method)(url).status_code in (403, 404)
    assert as_admin.get(f'/api/payments/{p.pk}/receipt-pdf/').status_code == 200


def test_an_unpaid_payment_has_no_receipt(as_client, plan):
    o = as_client.post('/api/payments/create-order/', {'plan': plan.id}, format='json').data
    p = Payment.objects.get(gateway_order_id=o['order_id'])
    assert as_client.get(f'/api/payments/{p.pk}/receipt/').status_code == 400
    assert as_client.get(f'/api/payments/{p.pk}/receipt-pdf/').status_code == 400
