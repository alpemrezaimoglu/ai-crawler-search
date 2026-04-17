from __future__ import annotations

import json
import queue
import threading
import time
import urllib.request
import urllib.error
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from .db import Database
from .html_tools import extract_document, tokenize, normalize_url


@dataclass
class FrontierItem:
    frontier_id: int
    job_id: int
    url: str
    depth: int


class CrawlService:
    def __init__(self, db_path: str, worker_count: int = 4, queue_limit: int = 100, max_pages_per_second: float = 2.0):
        self.db = Database(db_path)
        self.worker_count = worker_count
        self.queue_limit = queue_limit
        self.max_pages_per_second = max_pages_per_second
        self.frontier_queue: queue.Queue[FrontierItem] = queue.Queue(maxsize=queue_limit)
        self.shutdown_flag = threading.Event()
        self.threads = []
        self.scheduler_thread: Optional[threading.Thread] = None
        self._rate_lock = threading.Lock()
        self._last_fetch_time = 0.0
        self._start_background_threads()

    def _start_background_threads(self):
        self.scheduler_thread = threading.Thread(target=self._scheduler_loop, name="scheduler", daemon=True)
        self.scheduler_thread.start()
        for i in range(self.worker_count):
            t = threading.Thread(target=self._worker_loop, name=f"worker-{i}", daemon=True)
            t.start()
            self.threads.append(t)

    def stop(self):
        self.shutdown_flag.set()

    def create_job(self, origin: str, max_depth: int) -> int:
        normalized = normalize_url(origin, origin)
        if not normalized:
            raise ValueError("origin must be an http/https URL")
        with self.db.tx() as conn:
            cur = conn.execute(
                "INSERT INTO crawl_jobs (origin, max_depth, status) VALUES (?, ?, 'active')",
                (normalized, max_depth),
            )
            job_id = cur.lastrowid
            conn.execute("INSERT OR IGNORE INTO seen_urls (url) VALUES (?)", (normalized,))
            conn.execute(
                "INSERT OR IGNORE INTO job_pages (job_id, url, depth, discovered_from) VALUES (?, ?, ?, ?)",
                (job_id, normalized, 0, None),
            )
            conn.execute(
                "INSERT OR IGNORE INTO frontier (job_id, url, depth, status) VALUES (?, ?, ?, 'queued')",
                (job_id, normalized, 0),
            )
        return job_id

    def _scheduler_loop(self):
        while not self.shutdown_flag.is_set():
            try:
                if self.frontier_queue.full():
                    time.sleep(0.1)
                    continue
                available = self.queue_limit - self.frontier_queue.qsize()
                batch = max(1, min(25, available))
                rows = self.db.query_all(
                    """
                    SELECT id, job_id, url, depth
                    FROM frontier
                    WHERE status = 'queued'
                    ORDER BY id ASC
                    LIMIT ?
                    """,
                    (batch,),
                )
                if not rows:
                    self._refresh_job_statuses()
                    time.sleep(0.25)
                    continue
                for row in rows:
                    with self.db.tx() as conn:
                        updated = conn.execute(
                            "UPDATE frontier SET status='in_memory', updated_at=CURRENT_TIMESTAMP WHERE id=? AND status='queued'",
                            (row["id"],),
                        )
                    if updated.rowcount == 1:
                        self.frontier_queue.put(FrontierItem(row["id"], row["job_id"], row["url"], row["depth"]))
            except Exception:
                time.sleep(0.5)

    def _refresh_job_statuses(self):
        with self.db.tx() as conn:
            conn.execute(
                """
                UPDATE crawl_jobs
                SET status = CASE
                    WHEN EXISTS (SELECT 1 FROM frontier f WHERE f.job_id = crawl_jobs.id AND f.status IN ('queued', 'in_memory', 'in_progress'))
                        THEN 'active'
                    ELSE 'complete'
                END
                """
            )

    def _worker_loop(self):
        while not self.shutdown_flag.is_set():
            try:
                item = self.frontier_queue.get(timeout=0.25)
            except queue.Empty:
                continue
            try:
                self._process_item(item)
            finally:
                self.frontier_queue.task_done()

    def _respect_rate_limit(self):
        if self.max_pages_per_second <= 0:
            return
        interval = 1.0 / self.max_pages_per_second
        with self._rate_lock:
            now = time.monotonic()
            elapsed = now - self._last_fetch_time
            if elapsed < interval:
                time.sleep(interval - elapsed)
            self._last_fetch_time = time.monotonic()

    def _fetch(self, url: str):
        self._respect_rate_limit()
        req = urllib.request.Request(url, headers={"User-Agent": "MultiAgentCrawler/1.0 (+localhost)"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw = resp.read()
            content_type = resp.headers.get_content_type()
            status = getattr(resp, "status", 200)
            text = raw.decode(resp.headers.get_content_charset() or "utf-8", errors="replace")
            return status, content_type, text

    def _save_page_and_index(self, url: str, status_code: int, content_type: str, html: str):
        title, body, links = extract_document(url, html)
        tokens = tokenize(body)
        title_tokens = set(tokenize(title))
        counts = Counter(tokens)
        with self.db.tx() as conn:
            conn.execute(
                """
                INSERT INTO pages (url, title, body, status_code, content_type, fetch_error)
                VALUES (?, ?, ?, ?, ?, NULL)
                ON CONFLICT(url) DO UPDATE SET
                    title=excluded.title,
                    body=excluded.body,
                    status_code=excluded.status_code,
                    content_type=excluded.content_type,
                    fetch_error=NULL,
                    fetched_at=CURRENT_TIMESTAMP
                """,
                (url, title, body, status_code, content_type),
            )
            conn.execute("DELETE FROM inverted_index WHERE url=?", (url,))
            conn.executemany(
                "INSERT INTO inverted_index (term, url, tf, in_title) VALUES (?, ?, ?, ?)",
                [(term, url, tf, 1 if term in title_tokens else 0) for term, tf in counts.items()],
            )
            conn.execute(
                "UPDATE seen_urls SET fetched=1, fetched_at=CURRENT_TIMESTAMP, last_error=NULL WHERE url=?",
                (url,),
            )
        return links

    def _record_fetch_error(self, url: str, message: str):
        with self.db.tx() as conn:
            conn.execute(
                "INSERT INTO pages (url, fetch_error, status_code, content_type, body, title) VALUES (?, ?, NULL, NULL, '', '') ON CONFLICT(url) DO UPDATE SET fetch_error=excluded.fetch_error, fetched_at=CURRENT_TIMESTAMP",
                (url, message),
            )
            conn.execute(
                "INSERT OR IGNORE INTO seen_urls (url, fetched, last_error) VALUES (?, 0, ?)",
                (url, message),
            )
            conn.execute(
                "UPDATE seen_urls SET last_error=? WHERE url=?",
                (message, url),
            )

    def _discover_links(self, job_id: int, source_url: str, source_depth: int, links: list[str]):
        job = self.db.query_one("SELECT max_depth FROM crawl_jobs WHERE id=?", (job_id,))
        if not job:
            return
        max_depth = job["max_depth"]
        next_depth = source_depth + 1
        if next_depth > max_depth:
            return
        with self.db.tx() as conn:
            for link in links:
                conn.execute(
                    "INSERT OR IGNORE INTO job_pages (job_id, url, depth, discovered_from) VALUES (?, ?, ?, ?)",
                    (job_id, link, next_depth, source_url),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO links (from_url, to_url, job_id, depth) VALUES (?, ?, ?, ?)",
                    (source_url, link, job_id, next_depth),
                )
                existing = conn.execute("SELECT fetched FROM seen_urls WHERE url=?", (link,)).fetchone()
                if existing is None:
                    conn.execute("INSERT INTO seen_urls (url, fetched) VALUES (?, 0)", (link,))
                    conn.execute(
                        "INSERT OR IGNORE INTO frontier (job_id, url, depth, status) VALUES (?, ?, ?, 'queued')",
                        (job_id, link, next_depth),
                    )

    def _process_item(self, item: FrontierItem):
        with self.db.tx() as conn:
            conn.execute(
                "UPDATE frontier SET status='in_progress', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (item.frontier_id,),
            )
        try:
            page = self.db.query_one("SELECT url, fetch_error FROM pages WHERE url=?", (item.url,))
            if page is not None and page["fetch_error"] is None:
                links = [row["to_url"] for row in self.db.query_all("SELECT to_url FROM links WHERE from_url=?", (item.url,))]
            else:
                status_code, content_type, text = self._fetch(item.url)
                if "html" not in (content_type or ""):
                    with self.db.tx() as conn:
                        conn.execute(
                            "INSERT INTO pages (url, title, body, status_code, content_type, fetch_error) VALUES (?, '', '', ?, ?, NULL) ON CONFLICT(url) DO UPDATE SET status_code=excluded.status_code, content_type=excluded.content_type, fetch_error=NULL, fetched_at=CURRENT_TIMESTAMP",
                            (item.url, status_code, content_type),
                        )
                        conn.execute(
                            "UPDATE seen_urls SET fetched=1, fetched_at=CURRENT_TIMESTAMP, last_error=NULL WHERE url=?",
                            (item.url,),
                        )
                    links = []
                else:
                    links = self._save_page_and_index(item.url, status_code, content_type, text)
            self._discover_links(item.job_id, item.url, item.depth, links)
            with self.db.tx() as conn:
                conn.execute(
                    "UPDATE frontier SET status='done', updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (item.frontier_id,),
                )
        except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError) as e:
            self._record_fetch_error(item.url, str(e))
            with self.db.tx() as conn:
                conn.execute(
                    "UPDATE frontier SET status='failed', last_error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (str(e), item.frontier_id),
                )
        except Exception as e:
            self._record_fetch_error(item.url, f"unexpected error: {e}")
            with self.db.tx() as conn:
                conn.execute(
                    "UPDATE frontier SET status='failed', last_error=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (str(e), item.frontier_id),
                )

    def search(self, query: str, limit: int = 50):
        terms = tokenize(query)
        if not terms:
            return []
        placeholders = ",".join("?" for _ in terms)
        sql = f"""
        SELECT
            jp.url AS relevant_url,
            cj.origin AS origin_url,
            jp.depth AS depth,
            SUM(ii.tf + (CASE WHEN ii.in_title = 1 THEN 3 ELSE 0 END)) AS score
        FROM inverted_index ii
        JOIN job_pages jp ON jp.url = ii.url
        JOIN crawl_jobs cj ON cj.id = jp.job_id
        WHERE ii.term IN ({placeholders})
        GROUP BY jp.job_id, jp.url
        HAVING score > 0
        ORDER BY score DESC, jp.depth ASC, relevant_url ASC
        LIMIT ?
        """
        rows = self.db.query_all(sql, (*terms, limit))
        return [
            {
                "relevant_url": row["relevant_url"],
                "origin_url": row["origin_url"],
                "depth": row["depth"],
                "score": row["score"],
            }
            for row in rows
        ]

    def status(self):
        counts = self.db.query_one(
            """
            SELECT
                (SELECT COUNT(*) FROM crawl_jobs WHERE status='active') AS active_jobs,
                (SELECT COUNT(*) FROM crawl_jobs WHERE status='complete') AS complete_jobs,
                (SELECT COUNT(*) FROM frontier WHERE status='queued') AS queued_frontier,
                (SELECT COUNT(*) FROM frontier WHERE status='in_memory') AS in_memory_frontier,
                (SELECT COUNT(*) FROM frontier WHERE status='in_progress') AS in_progress_frontier,
                (SELECT COUNT(*) FROM frontier WHERE status='done') AS done_frontier,
                (SELECT COUNT(*) FROM pages WHERE fetch_error IS NULL) AS indexed_pages,
                (SELECT COUNT(*) FROM pages WHERE fetch_error IS NOT NULL) AS failed_pages
            """
        )
        recent_jobs = self.db.query_all(
            "SELECT id, origin, max_depth, status, created_at FROM crawl_jobs ORDER BY id DESC LIMIT 10"
        )
        return {
            "active_jobs": counts["active_jobs"],
            "complete_jobs": counts["complete_jobs"],
            "queued_frontier": counts["queued_frontier"],
            "in_memory_frontier": counts["in_memory_frontier"],
            "in_progress_frontier": counts["in_progress_frontier"],
            "done_frontier": counts["done_frontier"],
            "indexed_pages": counts["indexed_pages"],
            "failed_pages": counts["failed_pages"],
            "worker_count": self.worker_count,
            "queue_depth": self.frontier_queue.qsize(),
            "queue_limit": self.queue_limit,
            "backpressure_active": self.frontier_queue.qsize() >= self.queue_limit,
            "max_pages_per_second": self.max_pages_per_second,
            "recent_jobs": [dict(row) for row in recent_jobs],
        }

    def export_status_json(self):
        return json.dumps(self.status(), indent=2)
