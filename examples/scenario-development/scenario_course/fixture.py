"""Run only on your own authoring host; stop with Ctrl-C."""

from contextlib import suppress
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from scenario_course.bounded_http import EXPECTED


class FixtureHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(EXPECTED)))
        self.end_headers()
        self.wfile.write(EXPECTED)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    with ThreadingHTTPServer(("127.0.0.1", 8765), FixtureHandler) as server:
        print("Synthetic fixture: http://127.0.0.1:8765/health (Ctrl-C to stop)")
        with suppress(KeyboardInterrupt):
            server.serve_forever()
