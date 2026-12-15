"""Print-ready QR labels for every machine: a PDF sheet (9 labels per A4 page) plus one PNG per machine.

    python manage.py export_qr_labels --out qr_labels --base-url http://192.168.1.10:5173

The QR holds <base-url>/scan/<token>. The in-app scanner only needs the token, so it works with any base URL; use your phone-reachable address
if members will scan with the phone's own camera app. A label stays valid until the QR is regenerated for that machine. The 5-digit number under the QR never changes."""
from pathlib import Path

import qrcode
from django.conf import settings
from django.core.management.base import BaseCommand
from PIL import Image, ImageDraw, ImageFont

from apps.equipment.models import Equipment

W, H = 1240, 1754            # A4 at 150 dpi
LIME, INK, PAPER = (195, 244, 0), (10, 10, 10), (255, 255, 255)


def font(size, bold=True):
    for f in (f'/usr/share/fonts/truetype/dejavu/DejaVuSans{"-Bold" if bold else ""}.ttf', f'/usr/share/fonts/truetype/liberation/LiberationSans-{"Bold" if bold else "Regular"}.ttf'):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default(size)


def label(eq, base):
    """One 540 x 880 px label: QR on top, machine code, and the 5-digit backup number at the bottom."""
    w, h = 540, 880
    im = Image.new('RGB', (w, h), INK); d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), 34, outline=LIME, width=6)
    d.text((w // 2, 52), 'FLEXORYN AI', font=font(30), fill=LIME, anchor='mm')
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=2)
    qr.add_data(f'{base}/scan/{eq.qr_token}'); qr.make(fit=True)
    img = qr.make_image(fill_color='#0a0a0a', back_color='white').convert('RGB').resize((420, 420), Image.NEAREST)
    d.rounded_rectangle((50, 90, w - 50, 510), 22, fill=PAPER); im.paste(img, (60, 90))
    name = eq.name if len(eq.name) <= 22 else eq.name[:21] + '.'
    d.text((w // 2, 565), name.upper(), font=font(36), fill=(255, 255, 255), anchor='mm')
    d.rounded_rectangle((w // 2 - 95, 610, w // 2 + 95, 665), 27, fill=LIME)
    d.text((w // 2, 638), eq.code, font=font(34), fill=INK, anchor='mm')
    d.text((w // 2, 700), eq.location or '', font=font(24, False), fill=(190, 190, 190), anchor='mm')
    d.text((w // 2, 738), 'Scan: status, safety, report a problem', font=font(21, False), fill=(140, 140, 140), anchor='mm')
    # The backup number: if the camera cannot read the QR, type these 5 digits in the app instead.
    d.rounded_rectangle((40, 765, w - 40, 855), 22, fill=PAPER)
    d.text((w // 2, 790), 'QR will not scan? Enter this number:', font=font(21, False), fill=INK, anchor='mm')
    code = eq.backup_code or ''
    d.text((w // 2, 826), f'{code[:2]} {code[2:]}', font=font(52), fill=INK, anchor='mm')
    return im


class Command(BaseCommand):
    help = 'Write print-ready QR labels for every machine (PDF sheet + one PNG each).'

    def add_arguments(self, p):
        p.add_argument('--out', default='qr_labels')
        p.add_argument('--base-url', default=settings.FRONTEND_BASE_URL)

    def handle(self, *a, out, base_url, **kw):
        out_dir = Path(out); out_dir.mkdir(parents=True, exist_ok=True)
        base = base_url.rstrip('/'); eqs = list(Equipment.objects.exclude(status='retired').order_by('code'))
        pages, per = [], 9    # 3 columns x 3 rows of 340 x 554 px labels
        for i in range(0, len(eqs), per):
            page = Image.new('RGB', (W, H), PAPER)
            for j, eq in enumerate(eqs[i:i + per]):
                page.paste(label(eq, base).resize((340, 554), Image.LANCZOS), (65 + (j % 3) * 385, 40 + (j // 3) * 570))
            pages.append(page)
        for eq in eqs:
            label(eq, base).save(out_dir / f'{eq.code}.png')
        if pages:
            pages[0].save(out_dir / 'ALL_MACHINE_QR_LABELS.pdf', save_all=True, append_images=pages[1:], resolution=150)
        self.stdout.write(self.style.SUCCESS(f'{len(eqs)} labels written to {out_dir.resolve()} (QR points to {base}/scan/<token>)'))
