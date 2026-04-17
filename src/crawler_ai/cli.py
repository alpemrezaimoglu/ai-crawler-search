from __future__ import annotations

import argparse
import json
import sys
import urllib.request

from .server import serve


def _request_json(url: str, method: str = "GET", payload: dict | None = None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local multi-agent crawler and search service")
    sub = parser.add_subparsers(dest="command", required=True)

    serve_cmd = sub.add_parser("serve", help="start the local crawler service")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8000)
    serve_cmd.add_argument("--db", default="crawler.db")
    serve_cmd.add_argument("--workers", type=int, default=4)
    serve_cmd.add_argument("--queue-limit", type=int, default=100)
    serve_cmd.add_argument("--rate", type=float, default=2.0, help="max pages fetched per second")

    index_cmd = sub.add_parser("index", help="submit an indexing job to the running service")
    index_cmd.add_argument("origin")
    index_cmd.add_argument("k", type=int)
    index_cmd.add_argument("--server", default="http://127.0.0.1:8000")

    search_cmd = sub.add_parser("search", help="search the running service")
    search_cmd.add_argument("query")
    search_cmd.add_argument("--server", default="http://127.0.0.1:8000")

    status_cmd = sub.add_parser("status", help="show service status")
    status_cmd.add_argument("--server", default="http://127.0.0.1:8000")

    args = parser.parse_args(argv)
    if args.command == "serve":
        serve(args.host, args.port, args.db, args.workers, args.queue_limit, args.rate)
        return 0
    if args.command == "index":
        print(json.dumps(_request_json(f"{args.server}/index", method="POST", payload={"origin": args.origin, "k": args.k}), indent=2))
        return 0
    if args.command == "search":
        q = urllib.parse.quote(args.query)
        print(json.dumps(_request_json(f"{args.server}/search?q={q}"), indent=2))
        return 0
    if args.command == "status":
        print(json.dumps(_request_json(f"{args.server}/status"), indent=2))
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
