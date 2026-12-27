"""Фейковый GitHub Contents API для тестов. Повторяет поведение, на которое опирается экспорт.

Поведение:
- запрос без правильного токена получает 401;
- GET несуществующего файла получает 404;
- PUT создаёт файл (201) или обновляет его (200) и требует верный sha при обновлении (иначе 409).
"""
import base64
import hashlib
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse


class FakeGitHub:
    def __init__(self, token: str):
        self.token = token
        self.files: dict = {}     # путь -> {"sha": str, "content": bytes}
        self.requests: list = []  # журнал: method, path, headers, body
        self._server = ThreadingHTTPServer(("127.0.0.1", 0), self._handler())
        self.url = f"http://127.0.0.1:{self._server.server_address[1]}"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self._server.shutdown()
        self._server.server_close()

    def _handler(self):
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _send(self, code, obj):
                raw = json.dumps(obj).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

            def _key(self):
                path = urlparse(self.path).path
                return path.split("/contents/", 1)[1] if "/contents/" in path else None

            def _authorized(self):
                return self.headers.get("Authorization") == f"Bearer {fake.token}"

            def do_GET(self):
                fake.requests.append({"method": "GET", "path": self.path,
                                      "headers": dict(self.headers), "body": None})
                if not self._authorized():
                    return self._send(401, {"message": "Bad credentials"})
                entry = fake.files.get(self._key())
                if entry is None:
                    return self._send(404, {"message": "Not Found"})
                return self._send(200, {"sha": entry["sha"],
                                        "content": base64.b64encode(entry["content"]).decode("ascii")})

            def do_PUT(self):
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length) or b"{}")
                fake.requests.append({"method": "PUT", "path": self.path,
                                      "headers": dict(self.headers), "body": body})
                if not self._authorized():
                    return self._send(401, {"message": "Bad credentials"})
                key = self._key()
                raw = base64.b64decode(body["content"])
                existing = fake.files.get(key)
                if existing is not None and body.get("sha") != existing["sha"]:
                    return self._send(409, {"message": "sha wasn't supplied or does not match"})
                if existing is None and body.get("sha"):
                    return self._send(422, {"message": "sha given for a new file"})
                sha = hashlib.sha1(raw).hexdigest()
                fake.files[key] = {"sha": sha, "content": raw}
                commit_sha = hashlib.sha1((sha + "commit").encode("utf-8")).hexdigest()
                commit = {"sha": commit_sha,
                          "html_url": f"https://github.com/electis/church-of-christ/commit/{commit_sha}"}
                return self._send(200 if existing else 201, {"content": {"sha": sha}, "commit": commit})

        return Handler
