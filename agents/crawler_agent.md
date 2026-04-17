# Crawler Agent

## Responsibility
Define fetch, parse, normalization, depth handling, and duplicate prevention.

## Prompt
Create crawl semantics for `index(origin, k)` that never fetch the same page twice, handle depth correctly, and use standard-library tools for HTML parsing.

## Recommendations
- normalize URLs with `urljoin`, `urldefrag`, and `urlparse`
- treat depth 0 as origin
- ignore non-http(s) links
- use `html.parser.HTMLParser` for title/body/link extraction
- keep a global seen URL table to prevent duplicate crawling

## Decisions Accepted
- yes: simple canonicalization using standard library
- yes: global deduplication
- yes: non-HTML pages stored but not text-indexed
