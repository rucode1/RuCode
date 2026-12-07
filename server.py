#!/usr/bin/env python3
"""What Messenger relay server (no dependencies, Python 3.8+).

Run:   python3 server.py 8080
Then put  http://YOUR_HOST:8080  into What Messenger (ClickGUI, top-left panel).
For internet use put it behind HTTPS (nginx/caddy) and use https://... in the client.

It keeps who is online (to show the What Visuals logo next to nicknames) and the last messages.
There is no account verification: anyone can claim any nickname. Do not rely on it for security.
"""
import json
import re
import sys
import threading
import time
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PRESENCE_TTL = 15      # seconds without sync -> user is offline
MAX_MESSAGES = 300
MAX_TEXT = 200
NAME_RE = re.compile(r"^[A-Za-z0-9_]{1,16}$")

lock = threading.Lock()
users = {}                      # uuid -> {"name": str, "seen": float}
messages = deque(maxlen=MAX_MESSAGES)
next_id = 1
last_send = {}                  # uuid -> time


def online_list():
    now = time.time()
    for uid in [u for u, v in users.items() if now - v["seen"] > PRESENCE_TTL]:
        del users[uid]
    return [{"name": v["name"], "uuid": uid} for uid, v in users.items()]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _body(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if n > 4096:
                return None
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return None

    def do_GET(self):
        if self.path.startswith("/health"):
            with lock:
                self._json(200, {"ok": True, "online": len(online_list())})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        global next_id
        body = self._body()
        if not isinstance(body, dict):
            return self._json(400, {"error": "bad request"})
        uid = str(body.get("uuid", ""))[:40] or "?"
        name = str(body.get("name", ""))
        if not NAME_RE.match(name):
            return self._json(400, {"error": "bad name"})
        with lock:
            users[uid] = {"name": name, "seen": time.time()}
            if self.path.startswith("/send"):
                text = str(body.get("text", "")).strip()[:MAX_TEXT]
                now = time.time()
                if text and now - last_send.get(uid, 0) >= 0.8:
                    last_send[uid] = now
                    messages.append({"id": next_id, "name": name, "text": text, "ts": int(now * 1000)})
                    next_id += 1
                return self._json(200, {"ok": True})
            if self.path.startswith("/sync"):
                since = int(body.get("since", 0) or 0)
                new = [m for m in messages if m["id"] > since]
                return self._json(200, {"online": online_list(), "messages": new[-100:], "last": next_id - 1})
        self._json(404, {"error": "not found"})


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    print("What Messenger server on port", port)
    ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
