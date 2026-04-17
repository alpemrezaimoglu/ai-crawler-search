# Multi-Agent Web Crawler & Search System

This repository contains a localhost web crawler and search system built mostly with Python's standard library to satisfy the assignment constraints. The implementation supports:

- `index(origin, k)`: crawl from an origin URL up to depth `k`
- never crawl the same URL twice globally
- back pressure through a bounded in-memory frontier queue plus a fetch-rate limit
- `search(query)`: query indexed content while indexing is still running
- a built-in web UI and CLI
- resumable local state through SQLite persistence

## Why this architecture

The system runs as one long-lived local service. It stores crawl jobs, frontier state, discovered pages, and the inverted index in SQLite using WAL mode so readers can search while workers continue indexing. A scheduler thread moves work from persistent frontier storage into a bounded in-memory queue. Worker threads fetch pages, parse HTML, index tokens, discover more links, and commit results incrementally.

That means the system is single-machine friendly, can scale to large crawls better than a purely in-memory approach, and can survive a restart without losing everything.

## Repository structure

```text
src/crawler_ai/
  cli.py                  # CLI entrypoint
  db.py                   # SQLite schema and connection helper
  html_tools.py           # HTML parsing, URL normalization, tokenization
  indexer.py              # crawler/indexer/search logic
  server.py               # localhost HTTP server + simple browser UI
agents/
  architect.md
  crawler_agent.md
  indexing_agent.md
  search_agent.md
  qa_agent.md
tests/
  test_html_tools.py
product_prd.md
recommendation.md
multi_agent_workflow.md
README.md
```

## Requirements

- Python 3.11+ recommended
- No external packages required

## How to run

### 1) Start the service

```bash
PYTHONPATH=src python -m crawler_ai.cli serve --db crawler.db --port 8000 --workers 4 --queue-limit 100 --rate 2.0
```

Open the browser UI at:

```text
http://127.0.0.1:8000/
```

### 2) Submit an indexing job from CLI

```bash
PYTHONPATH=src python -m crawler_ai.cli index https://example.com 1
```

### 3) Search while indexing is active

```bash
PYTHONPATH=src python -m crawler_ai.cli search "example domain"
```

### 4) Inspect status

```bash
PYTHONPATH=src python -m crawler_ai.cli status
```

## API endpoints

- `POST /index` with JSON body `{"origin": "https://example.com", "k": 1}`
- `GET /search?q=example`
- `GET /status`
- `GET /` simple browser UI

## Relevancy assumption

Relevancy is intentionally simple and explainable:

- tokenize query and document text
- count term frequency matches in body
- add a title boost if a matched term appears in the page title
- sort by score descending, then by smaller depth

For the assignment this is a reasonable baseline because it is easy to justify, deterministic, and uses native functionality rather than a search library.

## Back pressure design

Back pressure is handled in two places:

1. **Bounded in-memory queue**: the scheduler only loads frontier tasks when queue capacity is available.
2. **Rate limiting**: workers share a global maximum pages-per-second limit.

This prevents the crawler from generating or consuming work uncontrollably.

## How search works while indexing is active

Workers commit each page and its index entries immediately after processing. Since SQLite runs in WAL mode, search requests can read already committed results while new pages continue to be fetched and indexed. This is the simplest practical way to meet the requirement on a single machine.

## Resume after interruption

Crawl jobs, frontier items, page content, and the inverted index are stored in SQLite. If the service is restarted with the same DB file, completed work remains. Pending tasks that were still in the frontier remain available for processing.

## Limits and tradeoffs

- This is not a distributed crawler.
- It does not obey `robots.txt` yet.
- It uses a simple tokenizer and ranking model.
- Canonicalization is intentionally basic.
- HTML parsing is lightweight and standard-library based.

Those tradeoffs are acceptable for the assignment because the goal is architectural clarity, scale awareness, and demonstrating a multi-agent development process.
