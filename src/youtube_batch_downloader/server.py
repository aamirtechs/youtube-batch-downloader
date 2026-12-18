"""Local companion server for the browser extension.

The extension cannot run yt-dlp or ffmpeg by itself, so it sends the
video URLs it finds on YouTube pages to this small server running on
the same computer. The server then downloads them with the same engine
as the CLI, several videos in parallel.

Safety: it binds to 127.0.0.1 only, requires a custom header that
ordinary websites cannot send without a CORS preflight (which this
server only answers for browser extension origins), and validates
every URL and preset before accepting a job.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any
from urllib.parse import urlparse

from . import __version__
from .core import PRESETS, DownloadOptions, download

DEFAULT_PORT = 8765
MAX_URLS_PER_JOB = 500
REQUIRED_HEADER = "X-Youtube-Batch-Downloader"


def validate_payload(payload: Any) -> DownloadOptions:
    """Turn a JSON payload from the extension into DownloadOptions."""
    if not isinstance(payload, dict):
        raise ValueError("Payload must be a JSON object.")
    urls = payload.get("urls")
    if not isinstance(urls, list) or not urls:
        raise ValueError("Give at least one URL.")
    if len(urls) > MAX_URLS_PER_JOB:
        raise ValueError(f"Too many URLs. Maximum is {MAX_URLS_PER_JOB} per job.")
    clean_urls = []
    for url in urls:
        if not isinstance(url, str):
            raise ValueError("Every URL must be text.")
        parsed = urlparse(url.strip())
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError(f"Not a valid URL: {url!r}")
        clean_urls.append(url.strip())
    preset = payload.get("preset", "mp4-1080")
    if preset not in PRESETS:
        raise ValueError(f"Unknown preset: {preset!r}")
    jobs = payload.get("jobs", 3)
    if not isinstance(jobs, int) or not 1 <= jobs <= 8:
        raise ValueError("Jobs must be a whole number from 1 to 8.")
    subtitles = payload.get("subtitles")
    if subtitles is not None and not isinstance(subtitles, str):
        raise ValueError("Subtitles must be text like 'en' or 'en,ur'.")
    return DownloadOptions(
        urls=clean_urls,
        output_dir=str(payload.get("output_dir") or "downloads"),
        preset=preset,
        subtitles=subtitles or None,
        embed_thumbnail=bool(payload.get("embed_thumbnail")),
        embed_metadata=bool(payload.get("embed_metadata")),
        jobs=jobs,
        fast=True,
    )


class JobStore:
    """Thread-safe record of download jobs started by the extension."""

    def __init__(self) -> None:
        self._jobs: dict[str, dict[str, Any]] = {}
        self._lock = threading.Lock()

    def start(self, options: DownloadOptions) -> str:
        job_id = uuid.uuid4().hex[:12]
        job = {
            "id": job_id,
            "status": "running",
            "urls": len(options.urls),
            "preset": options.preset,
            "started_at": int(time.time()),
            "finished_at": None,
            "exit_code": None,
            "error": None,
        }
        with self._lock:
            self._jobs[job_id] = job

        def worker() -> None:
            try:
                code = download(options)
                job["exit_code"] = code
                job["status"] = "done" if code == 0 else "finished_with_errors"
            except Exception as exc:  # report, never crash the server
                job["status"] = "error"
                job["error"] = str(exc)
            job["finished_at"] = int(time.time())

        threading.Thread(target=worker, daemon=True).start()
        return job_id

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            return sorted(
                self._jobs.values(), key=lambda j: j["started_at"], reverse=True
            )


def _extension_origin(origin: str | None) -> bool:
    return bool(origin) and origin.startswith(
        ("chrome-extension://", "moz-extension://", "safari-web-extension://")
    )


def make_handler(store: JobStore):
    class Handler(BaseHTTPRequestHandler):
        server_version = f"youtube-batch-downloader/{__version__}"

        def log_message(self, format, *args):  # keep the terminal quiet
            pass

        def _send_json(self, status: int, body: dict[str, Any]) -> None:
            data = json.dumps(body).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            origin = self.headers.get("Origin")
            if _extension_origin(origin):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Access-Control-Allow-Headers", REQUIRED_HEADER + ", Content-Type")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.end_headers()
            self.wfile.write(data)

        def do_OPTIONS(self):  # CORS preflight from the extension
            self._send_json(204, {})

        def do_GET(self):
            if self.path == "/health":
                self._send_json(
                    200,
                    {
                        "ok": True,
                        "app": "youtube-batch-downloader",
                        "version": __version__,
                        "presets": sorted(PRESETS),
                    },
                )
            elif self.path == "/jobs":
                self._send_json(200, {"jobs": store.list()})
            else:
                self._send_json(404, {"error": "Not found."})

        def do_POST(self):
            if self.path != "/download":
                self._send_json(404, {"error": "Not found."})
                return
            if self.headers.get(REQUIRED_HEADER) != "1":
                self._send_json(
                    403,
                    {"error": "Missing extension header. Websites cannot start downloads."},
                )
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
                payload = json.loads(self.rfile.read(length) or b"{}")
                options = validate_payload(payload)
            except (ValueError, json.JSONDecodeError) as exc:
                self._send_json(400, {"error": str(exc)})
                return
            job_id = store.start(options)
            self._send_json(
                202,
                {
                    "ok": True,
                    "job_id": job_id,
                    "urls": len(options.urls),
                    "preset": options.preset,
                    "message": f"Downloading {len(options.urls)} video(s) as {options.preset}.",
                },
            )

    return Handler


def serve(port: int = DEFAULT_PORT, output_dir: str = "downloads") -> int:
    store = JobStore()
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(store))
    print(f"YouTube Batch Downloader companion is running on http://127.0.0.1:{port}")
    print(f"Downloads will save to: {output_dir}")
    print("Keep this window open while you use the browser extension. Ctrl+C stops it.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    return 0
