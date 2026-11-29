"""Local SMTP sink for manual integration tests; no email leaves this machine."""

import json
import html
import re
import socketserver
from datetime import datetime, timezone
from email import policy
from email.parser import Parser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread


OUTPUT = Path(__file__).resolve().parents[1] / ".test-mail" / "messages.jsonl"


class SMTPHandler(socketserver.StreamRequestHandler):
    def send(self, response):
        self.wfile.write((response + "\r\n").encode("ascii"))
        self.wfile.flush()

    def handle(self):
        self.send("220 localhost Ergon test mail")
        sender = None
        recipients = []
        while line := self.rfile.readline():
            command = line.decode("utf-8", "replace").strip()
            upper = command.upper()
            if upper.startswith("EHLO"):
                self.send("250-localhost")
                self.send("250 SIZE 10485760")
            elif upper.startswith("HELO"):
                self.send("250 localhost")
            elif upper.startswith("MAIL FROM:"):
                sender = command[10:]
                self.send("250 OK")
            elif upper.startswith("RCPT TO:"):
                recipients.append(command[8:])
                self.send("250 OK")
            elif upper == "DATA":
                self.send("354 End data with <CR><LF>.<CR><LF>")
                lines = []
                while data_line := self.rfile.readline():
                    if data_line in (b".\r\n", b".\n"):
                        break
                    if data_line.startswith(b".."):
                        data_line = data_line[1:]
                    lines.append(data_line)
                OUTPUT.parent.mkdir(exist_ok=True)
                with OUTPUT.open("a", encoding="utf-8") as output:
                    output.write(json.dumps({
                        "at": datetime.now(timezone.utc).isoformat(),
                        "sender": sender,
                        "recipients": recipients,
                        "data": b"".join(lines).decode("utf-8", "replace"),
                    }, ensure_ascii=False) + "\n")
                self.send("250 OK")
            elif upper == "RSET":
                sender = None
                recipients = []
                self.send("250 OK")
            elif upper == "NOOP":
                self.send("250 OK")
            elif upper == "QUIT":
                self.send("221 Bye")
                break
            else:
                self.send("502 Command not implemented")


class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True


class InboxHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/inbox"):
            self.send_error(404)
            return
        messages = []
        if OUTPUT.exists():
            for line in OUTPUT.read_text(encoding="utf-8").splitlines():
                try:
                    entry = json.loads(line)
                    parsed = Parser(policy=policy.default).parsestr(entry["data"])
                    plain = parsed.get_body(preferencelist=("plain",))
                    content = plain.get_content() if plain else entry["data"]
                    links = re.findall(r"https?://[^\s<>]+", content)
                    messages.append((entry, parsed.get("Subject", "Mensagem"), content, links))
                except (ValueError, KeyError):
                    continue
        cards = []
        for entry, subject, content, links in reversed(messages):
            link_items = "".join(
                f'<a href="{html.escape(url, quote=True)}">Abrir link do email</a>'
                for url in links
            )
            cards.append(
                '<article>'
                f'<div class="meta">{html.escape(entry["at"])} · Para: {html.escape(", ".join(entry["recipients"]))}</div>'
                f'<h2>{html.escape(str(subject))}</h2>'
                f'<pre>{html.escape(content)}</pre><div class="links">{link_items}</div>'
                '</article>'
            )
        page = (
            '<!doctype html><html lang="pt-BR"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<meta http-equiv="refresh" content="5"><title>Ergon · Emails de teste</title>'
            '<style>body{font:16px system-ui,sans-serif;background:#f5f8fa;color:#173047;max-width:880px;margin:40px auto;padding:0 18px}'
            'h1{margin-bottom:5px}p,.meta{color:#667d8d}article{background:white;border:1px solid #dce8eb;border-radius:12px;padding:20px;margin:16px 0}'
            'h2{font-size:1.15rem}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px system-ui,sans-serif}'
            '.links a{display:inline-block;background:#15a99d;color:white;padding:10px 14px;border-radius:8px;text-decoration:none;margin:4px 8px 0 0}'
            '</style><h1>Emails de teste do Ergon</h1><p>Caixa local. Atualização automática a cada 5 segundos.</p>'
            + ("".join(cards) if cards else '<article>Nenhum email recebido ainda.</article>') + '</html>'
        ).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(page)))
        self.end_headers()
        self.wfile.write(page)


if __name__ == "__main__":
    with Server(("127.0.0.1", 1025), SMTPHandler) as server, \
         ThreadingHTTPServer(("127.0.0.1", 8025), InboxHandler) as inbox:
        Thread(target=inbox.serve_forever, daemon=True).start()
        print("SMTP de teste: 127.0.0.1:1025; caixa: http://127.0.0.1:8025/", flush=True)
        server.serve_forever()
