import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS crawl_jobs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    origin TEXT NOT NULL,
    max_depth INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS seen_urls (
    url TEXT PRIMARY KEY,
    fetched INTEGER NOT NULL DEFAULT 0,
    fetched_at TEXT,
    last_error TEXT
);

CREATE TABLE IF NOT EXISTS pages (
    url TEXT PRIMARY KEY,
    title TEXT,
    body TEXT,
    fetched_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status_code INTEGER,
    content_type TEXT,
    fetch_error TEXT
);

CREATE TABLE IF NOT EXISTS job_pages (
    job_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    depth INTEGER NOT NULL,
    discovered_from TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (job_id, url),
    FOREIGN KEY(job_id) REFERENCES crawl_jobs(id)
);

CREATE TABLE IF NOT EXISTS frontier (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id INTEGER NOT NULL,
    url TEXT NOT NULL,
    depth INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'queued',
    last_error TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(job_id, url),
    FOREIGN KEY(job_id) REFERENCES crawl_jobs(id)
);

CREATE TABLE IF NOT EXISTS links (
    from_url TEXT NOT NULL,
    to_url TEXT NOT NULL,
    job_id INTEGER NOT NULL,
    depth INTEGER NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (from_url, to_url, job_id)
);

CREATE TABLE IF NOT EXISTS inverted_index (
    term TEXT NOT NULL,
    url TEXT NOT NULL,
    tf INTEGER NOT NULL,
    in_title INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (term, url)
);

CREATE INDEX IF NOT EXISTS idx_frontier_status ON frontier(status, id);
CREATE INDEX IF NOT EXISTS idx_job_pages_url ON job_pages(url);
CREATE INDEX IF NOT EXISTS idx_inverted_term ON inverted_index(term);
CREATE INDEX IF NOT EXISTS idx_pages_fetched_at ON pages(fetched_at);
"""


class Database:
    def __init__(self, db_path: str):
        self.db_path = str(Path(db_path))
        self._local = threading.local()
        self._init_db()

    def _get_conn(self):
        conn = getattr(self._local, "conn", None)
        if conn is None:
            conn = sqlite3.connect(self.db_path, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            self._local.conn = conn
        return conn

    def _init_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.executescript(SCHEMA)
        conn.commit()
        conn.close()

    @contextmanager
    def tx(self):
        conn = self._get_conn()
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def query_all(self, sql: str, params=()):
        conn = self._get_conn()
        return conn.execute(sql, params).fetchall()

    def query_one(self, sql: str, params=()):
        conn = self._get_conn()
        return conn.execute(sql, params).fetchone()
