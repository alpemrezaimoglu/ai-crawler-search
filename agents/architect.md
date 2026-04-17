# Architect Agent

## Responsibility
Define the system shape, concurrency model, storage model, and scale assumptions.

## Prompt
Design a large single-machine crawler/search service using mostly native Python functionality. Search must work during active indexing. Include back pressure, persistence, and a status model.

## Recommendations
- use a long-lived local service
- use SQLite WAL for persistence and concurrent reads/writes
- split responsibilities into scheduler, worker pool, search, and interface
- persist frontier state instead of relying only on memory
- use bounded queue plus rate limiting for back pressure

## Decisions Accepted
- yes: local HTTP service
- yes: SQLite schema for jobs/frontier/pages/index
- yes: worker threads and persistent frontier
