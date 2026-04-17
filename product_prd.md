# Product PRD: Local Multi-Agent Web Crawler & Search System

## 1. Objective

Build a localhost crawler and search system that can:

- start from an `origin` URL
- crawl pages up to depth `k`
- never crawl the same page twice
- index content as pages are discovered
- answer search queries while indexing is still active
- expose system state such as queue depth, crawl progress, and back pressure
- rely mostly on language-native functionality

The implementation target is a **single machine at large scale**, not a distributed cluster.

## 2. Users

Primary user: the student, TA, or evaluator running the system locally.

## 3. Functional Requirements

### 3.1 Index
Input:
- `origin: string`
- `k: integer`

Behavior:
- Create a crawl job.
- Crawl all reachable HTML pages up to depth `k`.
- Depth 0 is the origin page.
- Do not fetch the same URL more than once globally.
- Store `(relevant_url, origin_url, depth)` relationship for each job.
- Persist job state to survive interruption.

### 3.2 Search
Input:
- `query: string`

Behavior:
- Search indexed pages.
- Return a list of triples `(relevant_url, origin_url, depth)`.
- Search must be available while crawling is in progress.
- Relevancy may be based on token overlap and title/body weighting.

### 3.3 System State
The user must be able to view:
- active jobs
- completed jobs
- frontier queue depth
- worker activity
- indexed pages count
- failed pages count
- whether back pressure is active

### 3.4 UI / CLI
Provide at least one easy local interface. This project includes both:
- CLI commands for automation
- a tiny browser UI served by the localhost service

## 4. Non-Functional Requirements

- Single-machine design
- Durable local storage
- Controlled memory usage
- Incremental commits so search sees fresh data
- Minimal dependency footprint
- Clear code organization

## 5. Proposed Architecture

### 5.1 Components

1. **HTTP/CLI Interface**
   - receives `/index`, `/search`, `/status`
   - also serves a simple HTML UI

2. **Scheduler**
   - reads queued frontier rows from SQLite
   - moves them into a bounded in-memory work queue
   - enforces back pressure indirectly through queue capacity

3. **Worker Pool**
   - fetch pages
   - parse HTML
   - extract title/body/links
   - update page store and inverted index
   - discover new frontier tasks

4. **SQLite Storage**
   - jobs
   - frontier
   - seen URLs
   - pages
   - links
   - job-page discovery relationships
   - inverted index

5. **Search Engine**
   - tokenizes query
   - matches terms against the inverted index
   - ranks by simple score
   - joins back to job metadata for required output triples

## 6. Data Model Summary

- `crawl_jobs(id, origin, max_depth, status, created_at)`
- `seen_urls(url, fetched, fetched_at, last_error)`
- `frontier(id, job_id, url, depth, status, last_error, timestamps...)`
- `pages(url, title, body, fetched_at, status_code, content_type, fetch_error)`
- `job_pages(job_id, url, depth, discovered_from)`
- `links(from_url, to_url, job_id, depth)`
- `inverted_index(term, url, tf, in_title)`

## 7. Relevancy Definition

Reasonable assumption for this exercise:

- query and page text are tokenized into lowercase alphanumeric terms
- score = body term frequency + title boost
- results ordered by score descending, then shallower depth first

This is intentionally simple, transparent, and sufficient for the assignment.

## 8. Back Pressure Strategy

The system uses two load-control mechanisms:

- **bounded work queue**: prevents the scheduler from overwhelming memory or workers
- **global fetch-rate limit**: caps outbound fetch throughput

Possible future additions:
- per-host rate limiting
- adaptive throttling when failure rates spike
- prioritization by depth or domain

## 9. Search While Indexing

Search reads committed index rows while workers continue inserting new rows. SQLite WAL mode enables concurrent readers and writers on one machine. Each page is committed as a unit so results appear incrementally rather than only after a crawl finishes.

## 10. Error Handling

- failed fetches recorded in DB
- non-HTML pages marked but not text-indexed
- duplicate URLs ignored by `seen_urls`
- malformed links skipped

## 11. Out of Scope

- distributed crawling
- advanced ranking like BM25/PageRank
- JavaScript rendering
- robots.txt politeness support
- cross-machine coordination

## 12. Acceptance Criteria

The project is successful if:
- `index(origin, k)` starts a crawl and respects depth
- duplicate fetches are prevented
- `search(query)` returns relevant triples
- search returns fresh data during an active crawl
- status shows progress and back pressure info
- system runs locally with clear instructions
- multi-agent workflow is documented with prompts, outputs, and decisions
