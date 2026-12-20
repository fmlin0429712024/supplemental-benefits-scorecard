"""Gate as a tiny HTTP service (Cloud Run). Same image as the pipeline, different entrypoint.

POST /          Eventarc CloudEvent for a new object in the bucket (storage.object.finalized)
POST /deadline  Cloud Scheduler: log an ERROR naming every overdue set and its missing sources
GET  /healthz   readiness

On "run" it starts the pipeline Cloud Run Job through the Run Admin API, using the
service's own identity (metadata server token). No client libraries, no keys.
"""
from __future__ import annotations

import json
import logging
import os
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

from scorecard.gate.core import on_marker, overdue
from scorecard.worker.storage import from_env

log = logging.getLogger("scorecard.gate")


def _log(severity: str, msg: str, **fields) -> None:
    # One JSON line per event: Cloud Logging reads "severity" and makes the rest searchable.
    print(json.dumps({"severity": severity, "message": msg, **fields}), flush=True)


def run_request(delivery_set: str) -> dict:
    """Body for jobs:run. Names the claimed set; never let the job guess "latest"."""
    return {"overrides": {"containerOverrides": [{"env": [{"name": "DELIVERY_SET", "value": delivery_set}]}]}}


def start_job(delivery_set: str) -> str:
    project, region, job = (os.environ[k] for k in ("PROJECT_ID", "REGION", "PIPELINE_JOB"))
    meta = urllib.request.Request(
        "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token",
        headers={"Metadata-Flavor": "Google"})
    token = json.load(urllib.request.urlopen(meta, timeout=5))["access_token"]
    url = f"https://run.googleapis.com/v2/projects/{project}/locations/{region}/jobs/{job}:run"
    req = urllib.request.Request(url, data=json.dumps(run_request(delivery_set)).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req, timeout=30)).get("name", "")


class Handler(BaseHTTPRequestHandler):
    def _reply(self, code: int, body: dict) -> None:
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self._reply(200, {"ok": True}) if self.path == "/healthz" else self._reply(404, {})

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        storage = from_env()
        if self.path == "/deadline":
            late = overdue(storage)
            for s, missing in late.items():
                _log("ERROR", f"delivery set {s} incomplete at deadline", delivery_set=s, missing=missing)
            return self._reply(200, {"overdue": late})
        # Eventarc (binary mode): object name in the ce-subject header, "objects/<name>"; JSON body also has it.
        name = (self.headers.get("ce-subject") or "").removeprefix("objects/")
        if not name and body:
            name = json.loads(body).get("name", "")
        d = on_marker(storage, name)
        if d.action == "run":
            execution = start_job(d.delivery_set)
            _log("INFO", f"delivery set {d.delivery_set} complete; pipeline started",
                 delivery_set=d.delivery_set, execution=execution)
        elif d.action != "ignored":
            _log("INFO", f"delivery set {d.delivery_set}: {d.action}", delivery_set=d.delivery_set,
                 present=d.present, missing=d.missing)
        self._reply(200, d.__dict__)  # 2xx always: a retry would not change the answer

    def log_message(self, *args):  # silence default access log; we log structured lines
        pass


def main() -> None:
    HTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Handler).serve_forever()


if __name__ == "__main__":
    main()
