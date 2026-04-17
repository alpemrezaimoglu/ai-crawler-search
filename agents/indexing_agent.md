# Indexing/Search Agent

## Responsibility
Design the inverted index and the retrieval model.

## Prompt
Propose a native search design that supports live incremental results and returns `(relevant_url, origin_url, depth)` for matching pages.

## Recommendations
- tokenize with regex-based lowercase terms
- store `(term, url, tf, in_title)` in an inverted index table
- compute a simple score from term frequency plus title boost
- join search results to job discovery data
- commit per processed page so search can see new results immediately

## Decisions Accepted
- yes: SQLite inverted index
- yes: simple score instead of a full IR library
- yes: page-level commits for freshness
