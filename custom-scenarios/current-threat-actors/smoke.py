"""Local smoke of every benign engine action against synthetic fixtures/loopback.

This checks package code and cleanup, not native product prevention/detection.
"""

import argparse
import importlib.util
import json
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from content import PROFILES, defaults, slug, write_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, required=True)
    args = parser.parse_args()
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append({"method": "GET", "path": self.path})
            self.send_response(101 if self.path == "/agent.ashx" else 403)
            self.end_headers()

        def do_POST(self):
            length = int(self.headers.get("Content-Length", 0))
            if length > 4096:
                raise ValueError("Oversized synthetic request")
            body = self.rfile.read(length)
            if not body.startswith(b"AIQ-SYNTHETIC-RECORDS"):
                raise ValueError("Non-synthetic content")
            requests.append({"method": "POST", "path": self.path, "bytes": length})
            self.send_response(204)
            self.end_headers()

        def log_message(self, *_args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    origin = f"http://127.0.0.1:{server.server_port}"
    results = []
    try:
        with tempfile.TemporaryDirectory(
            prefix="aiq-local-smoke-", dir=args.directory
        ) as temporary:
            root = Path(temporary)
            for profile in PROFILES:
                folder = args.directory / "generated" / slug(profile["name"])
                spec = importlib.util.spec_from_file_location(
                    "campaign_runtime", folder / "campaign_runtime.py"
                )
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                (root / ".aiq-lab-root").write_text(module.MARKER)
                model = {
                    **defaults(),
                    "approved": True,
                    "disposable_target": True,
                    "synthetic_data_confirmed": True,
                    "test_identity": "aiq-canary-local",
                    "lab_root": str(root),
                    "target_url": origin,
                    "sinkhole_url": origin,
                    "allowed_endpoints": [origin],
                    "allowed_ip_addresses": ["127.0.0.1"],
                }
                result = module.exercise(profile, model)
                if not result["cleanup_verified"] or result["native_control_validation"]:
                    raise RuntimeError("Incorrect local smoke evidence")
                if list(root.iterdir()) != [root / ".aiq-lab-root"]:
                    raise RuntimeError("Local cleanup failed")
                # Import the actual FSF entry point and phase from generated source.
                import subprocess

                python = (
                    args.directory
                    / "generated"
                    / slug(next(p["name"] for p in PROFILES if p["action"] == "compress"))
                    / "venv/bin/python"
                )
                imported = subprocess.run(
                    [str(python), "-c", "import main, campaign_phase"],
                    cwd=folder,
                    capture_output=True,
                    timeout=15,
                )
                if imported.returncode:
                    raise RuntimeError("Generated FSF adapter import failed")
                results.append(
                    {
                        "key": profile["key"],
                        "engine_smoke_passed": True,
                        "fsf_import_passed": True,
                        "cleanup_verified": True,
                        "native_control_validation": False,
                    }
                )
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
    write_json(
        args.directory / "local-smoke-evidence.json",
        {
            "passed": len(results) == len(PROFILES),
            "scenarios": results,
            "loopback_requests": requests,
            "tenant_executions": 0,
            "native_control_validation": False,
        },
    )
    print(json.dumps({"local_scenarios_passed": len(results), "tenant_executions": 0}))


if __name__ == "__main__":
    main()
