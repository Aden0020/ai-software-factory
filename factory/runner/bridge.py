#!/usr/bin/env python3
"""Basic B host bridge.

n8n runs inside a Docker container (see `docker inspect n8n`) with no mount
of this repo and none of python3/git/claude on its PATH, so an Execute
Command node inside that container cannot run run_task.py directly. This
tiny HTTP server runs on the host instead, reachable from inside the
container as http://host.docker.internal:8765 (Docker Desktop's built-in
host alias), and just shells out to run_task.py on request:

  start-task's "Run Unattended Agent" node  -> GET /start?issue=N
  resume-task's "Resume Unattended Agent"   -> GET /resume?issue=N

It must already be running on the host for Basic B to do anything - it is
not started automatically. Run it with the same GITHUB_TOKEN exported that
run_task.py needs (see README.md); this process' environment is what every
run_task.py subprocess (and the Claude Code run inside it) inherits.
"""
import json
import subprocess
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO_DIR = Path(__file__).resolve().parents[2]
PORT = 8765


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        issue = qs.get("issue", [None])[0]

        if parsed.path == "/health":
            self._respond(200, {"ok": True})
            return

        if parsed.path not in ("/start", "/resume") or not issue:
            self._respond(404, {"error": "use /start?issue=N or /resume?issue=N"})
            return

        mode = parsed.path.strip("/")
        proc = subprocess.run(
            [sys.executable, str(REPO_DIR / "factory" / "runner" / "run_task.py"), mode, issue],
            cwd=REPO_DIR, capture_output=True, text=True,
        )
        self._respond(200, {
            "ok": proc.returncode == 0,
            "stdout": proc.stdout[-4000:],
            "stderr": proc.stderr[-4000:],
        })

    def _respond(self, code, body):
        payload = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, fmt, *args):
        print(f"[bridge] {self.address_string()} - {fmt % args}")


def main():
    if not __import__("os").environ.get("GITHUB_TOKEN"):
        print("WARNING: GITHUB_TOKEN is not set in this shell - run_task.py will fail "
              "to talk to GitHub. Export it before starting this bridge.", file=sys.stderr)
    with ThreadingHTTPServer(("0.0.0.0", PORT), Handler) as httpd:
        print(f"Basic B bridge listening on 0.0.0.0:{PORT} (repo: {REPO_DIR})")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
