"""A tiny real SMTP server for tests (Python 3.13 no longer ships smtpd). Speaks EHLO, STARTTLS, AUTH PLAIN/LOGIN, MAIL, RCPT, DATA."""
import base64
import socketserver
import ssl
import threading
from email import message_from_bytes, policy


class Handler(socketserver.StreamRequestHandler):
    def reply(self, text):
        self.wfile.write(text.encode() + b'\r\n')
        self.wfile.flush()

    def handle(self):
        srv = self.server
        self.reply('220 fake.smtp ESMTP ready')
        authed = not srv.credentials
        sender, rcpts = None, []
        while True:
            line = self.rfile.readline()
            if not line:
                return
            cmd = line.decode(errors='replace').strip()
            up = cmd.upper()
            if up.startswith('EHLO') or up.startswith('HELO'):
                feats = ['250-fake.smtp', '250-SIZE 10485760']
                if srv.tls_context and not isinstance(self.connection, ssl.SSLSocket):
                    feats.append('250-STARTTLS')
                if srv.credentials:
                    feats.append('250-AUTH PLAIN LOGIN')
                feats.append('250 8BITMIME')
                self.wfile.write(('\r\n'.join(feats) + '\r\n').encode())
                self.wfile.flush()
            elif up == 'STARTTLS':
                self.reply('220 Ready to start TLS')
                self.connection = srv.tls_context.wrap_socket(self.connection, server_side=True)
                self.rfile = self.connection.makefile('rb')
                self.wfile = self.connection.makefile('wb')
            elif up.startswith('AUTH PLAIN'):
                parts = cmd.split(None, 2)
                blob = parts[2] if len(parts) > 2 else None
                if blob is None:
                    self.reply('334 ')
                    blob = self.rfile.readline().decode().strip()
                _, user, pw = base64.b64decode(blob).decode().split('\x00')
                authed = self._check(user, pw)
            elif up.startswith('AUTH LOGIN'):
                self.reply('334 ' + base64.b64encode(b'Username:').decode())
                user = base64.b64decode(self.rfile.readline().strip()).decode()
                self.reply('334 ' + base64.b64encode(b'Password:').decode())
                pw = base64.b64decode(self.rfile.readline().strip()).decode()
                authed = self._check(user, pw)
            elif up.startswith('MAIL FROM'):
                if not authed:
                    self.reply('530 5.7.0 Authentication required')
                    continue
                sender = cmd.split(':', 1)[1].strip().split()[0].strip('<>')
                if srv.allowed_sender and sender != srv.allowed_sender:
                    self.reply('553 5.7.1 Sender address rejected')
                    sender = None
                    continue
                self.reply('250 OK')
            elif up.startswith('RCPT TO'):
                to = cmd.split(':', 1)[1].strip().strip('<>')
                if to in srv.bad_recipients:
                    self.reply('550 5.1.1 No such user')
                else:
                    rcpts.append(to)
                    self.reply('250 OK')
            elif up == 'DATA':
                self.reply('354 End data with <CR><LF>.<CR><LF>')
                chunks = []
                while True:
                    row = self.rfile.readline()
                    if row in (b'.\r\n', b''):
                        break
                    chunks.append(row[1:] if row.startswith(b'..') else row)
                srv.messages.append({'from': sender, 'to': list(rcpts), 'message': message_from_bytes(b''.join(chunks), policy=policy.default)})
                rcpts.clear()
                self.reply('250 OK queued')
            elif up == 'RSET':
                self.reply('250 OK')
            elif up == 'NOOP':
                self.reply('250 OK')
            elif up == 'QUIT':
                self.reply('221 Bye')
                return
            else:
                self.reply('502 Not implemented')

    def _check(self, user, pw):
        ok = self.server.credentials == (user, pw)
        self.reply('235 2.7.0 Authentication successful' if ok else '535 5.7.8 Authentication credentials invalid')
        return ok


class FakeSMTP(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(self, credentials=None, tls_context=None, implicit_ssl=False, allowed_sender=None, bad_recipients=()):
        super().__init__(('127.0.0.1', 0), Handler)
        self.credentials, self.tls_context, self.implicit_ssl = credentials, tls_context, implicit_ssl
        self.allowed_sender, self.bad_recipients = allowed_sender, set(bad_recipients)
        self.messages = []
        self._thread = threading.Thread(target=self.serve_forever, daemon=True)

    @property
    def port(self):
        return self.server_address[1]

    def get_request(self):
        sock, addr = super().get_request()
        if self.implicit_ssl and self.tls_context:
            sock = self.tls_context.wrap_socket(sock, server_side=True)
        return sock, addr

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *exc):
        self.shutdown()
        self.server_close()
