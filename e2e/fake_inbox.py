"""A local test mailbox for the browser specs. It speaks real SMTP (with login) and writes every received message to a file.

    python e2e/fake_inbox.py 2525 /tmp/inbox.jsonl
Point the backend at it with EMAIL_HOST=127.0.0.1 EMAIL_PORT=2525 EMAIL_USE_TLS=false EMAIL_HOST_USER=gym@flexoryn.test EMAIL_HOST_PASSWORD=app-pass-1234
"""
import json
import pathlib
import re
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'backend'))
from tests.fake_smtp import FakeSMTP  # noqa: E402

port, out = int(sys.argv[1]), sys.argv[2]
open(out, 'w').close()


import socketserver  # noqa: E402

srv = FakeSMTP.__new__(FakeSMTP)
socketserver.ThreadingTCPServer.__init__(srv, ('127.0.0.1', port), __import__('tests.fake_smtp', fromlist=['Handler']).Handler)
srv.credentials, srv.tls_context, srv.implicit_ssl, srv.allowed_sender, srv.bad_recipients, srv.messages = ('gym@flexoryn.test', 'app-pass-1234'), None, False, None, set(), []
import threading  # noqa: E402
threading.Thread(target=srv.serve_forever, daemon=True).start()
print('inbox ready on', port, flush=True)
while True:
    time.sleep(0.3)
    if srv.messages:
        with open(out, 'a') as fh:
            while srv.messages:
                m = srv.messages.pop(0)
                text = m['message'].get_body(('plain',)).get_content()
                code = re.search(r'\b(\d{6})\b', text)
                fh.write(json.dumps({'to': m['to'][0], 'subject': m['message']['Subject'], 'code': code.group(1) if code else None, 'attachments': [(a.get_filename(), a.get_content_type(), len(a.get_payload(decode=True) or b'')) for a in m['message'].iter_attachments()], 'at': time.time()}) + '\n')
