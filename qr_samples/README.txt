SAMPLE MACHINE QR CODES (demo data)
- ALL_MACHINE_QR_LABELS.pdf : print this, 9 labels per A4 page. Stick one on each machine.
- <CODE>.png (TM-02.png ...)  : one label per machine, to show on screen or send to a phone.
Scan with: Member / Trainer portal > Machines > Scan (inside the app), or the phone camera.
Demo tokens are FIXED, so these labels still work after "seed_demo --reset".
These QR codes open  http://localhost:5173/scan/<token>.  Phone camera scanning needs your computer's address instead:
    python manage.py export_qr_labels --out qr_labels --base-url http://192.168.1.10:5173
(the in-app scanner works with any address).
The gym ENTRANCE QR is not printable on purpose: it changes every minute. Show it from Admin > Attendance.
