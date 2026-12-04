import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MAX_UPDATE_BYTES = 1024 * 1024
WEBHOOK_SECRET = os.environ.get("TELEGRAM_WEBHOOK_SECRET", "").encode()


class BotHandler(BaseHTTPRequestHandler):
    def respond(self, status, payload=None):
        self.send_response(status)
        if payload is None:
            self.end_headers()
            return

        body = json.dumps(payload).encode()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, {"status": "ok"})
        else:
            self.respond(404)

    def do_POST(self):
        if self.path != "/webhook":
            self.respond(404)
            return

        provided_secret = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        if not WEBHOOK_SECRET or not hmac.compare_digest(provided_secret.encode(), WEBHOOK_SECRET):
            self.respond(403)
            return

        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_UPDATE_BYTES:
                self.respond(400)
                return
            update = json.loads(self.rfile.read(size))
        except (ValueError, UnicodeError):
            self.respond(400)
            return

        message = update.get("message") if isinstance(update, dict) else None
        chat = message.get("chat") if isinstance(message, dict) else None
        chat_id = chat.get("id") if isinstance(chat, dict) else None
        text = message.get("text") if isinstance(message, dict) else None
        if type(chat_id) is not int or not isinstance(text, str):
            self.respond(200)
            return

        command = text.split(maxsplit=1)[0].split("@", 1)[0] if text.strip() else ""
        replies = {
            "/start": "Привет! Я бот проекта cloudtechnology. Команды: /start, /help.",
            "/help": "Доступные команды: /start, /help.",
        }
        if command in replies:
            self.respond(200, {"method": "sendMessage", "chat_id": chat_id, "text": replies[command]})
        else:
            self.respond(200)


if __name__ == "__main__":
    if not WEBHOOK_SECRET:
        raise SystemExit("TELEGRAM_WEBHOOK_SECRET is required")
    port = int(os.environ.get("PORT", "8080"))
    with ThreadingHTTPServer(("0.0.0.0", port), BotHandler) as server:
        server.serve_forever()
