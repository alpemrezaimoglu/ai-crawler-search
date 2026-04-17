from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .indexer import CrawlService

UI = """<!doctype html>
<html>
<head>
  <meta charset=\"utf-8\" />
  <title>Multi-Agent Crawler</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 900px; margin: 24px auto; line-height: 1.4; }
    input, button { padding: 8px; margin: 4px 0; }
    code, pre { background: #f5f5f5; padding: 8px; display: block; overflow:auto; }
    .row { display: flex; gap: 12px; flex-wrap: wrap; }
    .col { flex: 1; min-width: 280px; }
  </style>
</head>
<body>
  <h1>Multi-Agent Crawler</h1>
  <div class=\"row\">
    <div class=\"col\">
      <h2>Start Indexing</h2>
      <input id=\"origin\" style=\"width:100%\" placeholder=\"https://example.com\" />
      <input id=\"depth\" type=\"number\" value=\"1\" min=\"0\" />
      <button onclick=\"startJob()\">Start</button>
      <pre id=\"indexResult\"></pre>
    </div>
    <div class=\"col\">
      <h2>Search</h2>
      <input id=\"query\" style=\"width:100%\" placeholder=\"search terms\" />
      <button onclick=\"runSearch()\">Search</button>
      <pre id=\"searchResult\"></pre>
    </div>
  </div>
  <h2>Status</h2>
  <button onclick=\"loadStatus()\">Refresh</button>
  <pre id=\"status\"></pre>
<script>
async function startJob() {
  const res = await fetch('/index', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify({origin: document.getElementById('origin').value, k: Number(document.getElementById('depth').value)})
  });
  document.getElementById('indexResult').textContent = JSON.stringify(await res.json(), null, 2);
  loadStatus();
}
async function runSearch() {
  const q = encodeURIComponent(document.getElementById('query').value);
  const res = await fetch('/search?q=' + q);
  document.getElementById('searchResult').textContent = JSON.stringify(await res.json(), null, 2);
}
async function loadStatus() {
  const res = await fetch('/status');
  document.getElementById('status').textContent = JSON.stringify(await res.json(), null, 2);
}
loadStatus();
setInterval(loadStatus, 3000);
</script>
</body>
</html>"""


class CrawlerHandler(BaseHTTPRequestHandler):
    service: CrawlService = None  # type: ignore

    def _json(self, status: int, payload):
        body = json.dumps(payload, indent=2).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        if parsed.path == "/":
            body = UI.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if parsed.path == "/status":
            self._json(200, self.service.status())
            return
        if parsed.path == "/search":
            query = parse_qs(parsed.query).get("q", [""])[0]
            results = self.service.search(query)
            self._json(200, {"query": query, "results": results})
            return
        self._json(404, {"error": "not found"})

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except json.JSONDecodeError:
            self._json(400, {"error": "invalid json"})
            return
        if parsed.path == "/index":
            origin = payload.get("origin", "")
            k = int(payload.get("k", 0))
            try:
                job_id = self.service.create_job(origin, k)
            except Exception as e:
                self._json(400, {"error": str(e)})
                return
            self._json(202, {"job_id": job_id, "origin": origin, "k": k})
            return
        self._json(404, {"error": "not found"})

    def log_message(self, format, *args):
        return


class CrawlerHTTPServer(ThreadingHTTPServer):
    daemon_threads = True


def serve(host: str, port: int, db_path: str, workers: int, queue_limit: int, max_pages_per_second: float):
    service = CrawlService(db_path=db_path, worker_count=workers, queue_limit=queue_limit, max_pages_per_second=max_pages_per_second)
    CrawlerHandler.service = service
    httpd = CrawlerHTTPServer((host, port), CrawlerHandler)
    try:
        httpd.serve_forever()
    finally:
        service.stop()
        httpd.server_close()
