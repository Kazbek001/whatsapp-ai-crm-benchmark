"""A fake llama.cpp endpoint for testing the pipeline. NEVER use its output as results."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from assistant.rules import MultilingualRules

_RULES = MultilingualRules()


class Handler(BaseHTTPRequestHandler):
    counter = 0
    lock = threading.Lock()

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        text = body["messages"][-1]["content"]
        with Handler.lock:
            Handler.counter += 1
            broken = Handler.counter % 23 == 0
        content = (
            "not json"
            if broken
            else json.dumps({"intent": _RULES.classify(text).intent, "case_ref": ""})
        )
        data = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


def start():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server
