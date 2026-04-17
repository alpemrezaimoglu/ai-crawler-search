# QA / Critic Agent

## Responsibility
Stress-test the design and call out weaknesses.

## Prompt
Review the crawler/search proposal for race conditions, persistence bugs, unclear assumptions, and evaluation risks.

## Findings
- the system needs durable frontier state, not only an in-memory queue
- search during indexing requires a reader/writer-friendly storage mode
- duplicate crawl prevention must be explicit and global
- ranking can be simple, but the scoring rule must be documented
- resume behavior should be described as best-effort and local

## Recommendations Adopted
- WAL mode enabled
- frontier stored in SQLite
- back pressure metrics visible via `/status`
- limitations documented in README and recommendation file
