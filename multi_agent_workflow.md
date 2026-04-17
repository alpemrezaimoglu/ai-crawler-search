# Multi-Agent Workflow

## Overview

The final codebase is a standard local application, but the **development process** follows a multi-agent workflow. The agents were not implemented as runtime processes inside the crawler. Instead, they were used as specialized design roles during planning, implementation, and review.

## Agent Set

### 1. System Architect Agent
**Goal:** define the end-to-end architecture and data model.

**Responsibilities:**
- decide service shape (long-lived local server vs one-shot script)
- define crawl lifecycle
- define persistence model
- design around large single-machine scale
- decide how search works during active indexing

**Output:**
- component diagram in prose
- schema proposal
- concurrency and back pressure strategy

### 2. Crawler Agent
**Goal:** design URL normalization, crawling rules, and HTML extraction.

**Responsibilities:**
- define how depth is tracked
- ensure "never crawl the same page twice"
- propose link extraction with native HTML parsing
- recommend how to ignore unsupported links and non-HTML pages

**Output:**
- crawl semantics
- URL normalization policy
- fetch + parse flow

### 3. Indexing/Search Agent
**Goal:** design indexing and retrieval.

**Responsibilities:**
- choose a native indexing approach
- define a minimal relevancy scoring system
- map search output to `(relevant_url, origin_url, depth)`
- ensure incremental visibility of new results during indexing

**Output:**
- inverted index schema
- tokenization and ranking design
- search query logic

### 4. Interface Agent
**Goal:** make the system easy to operate locally.

**Responsibilities:**
- decide between CLI and UI
- define API endpoints
- define status fields evaluators can inspect

**Output:**
- CLI commands
- browser UI requirements
- `/index`, `/search`, `/status` contract

### 5. QA / Critic Agent
**Goal:** challenge assumptions and identify risks.

**Responsibilities:**
- look for duplicate crawl edge cases
- inspect concurrency hazards
- test restart/resume logic
- point out production gaps

**Output:**
- risk list
- simplification notes
- recommendations section

## Example Prompts Used for Each Agent

### System Architect Agent Prompt
> Design a single-machine crawler/search architecture that supports active crawling and concurrent search. Prefer native Python libraries, bounded memory, durable local state, and clear status visibility.

### Crawler Agent Prompt
> Define crawl rules for `index(origin, k)`. Prevent duplicate fetches, normalize URLs, parse HTML with standard tools, and capture link discovery depth.

### Indexing/Search Agent Prompt
> Propose a lightweight inverted index and a simple relevancy model using standard library techniques only. Search must return `(relevant_url, origin_url, depth)` while indexing is in progress.

### Interface Agent Prompt
> Define the minimum local interface needed for evaluators to submit jobs, search results, and view progress/back pressure. Keep dependencies minimal.

### QA / Critic Agent Prompt
> Review the design for race conditions, persistence issues, scalability bottlenecks, and gaps between assignment requirements and implementation. Recommend fixes or clearly documented tradeoffs.

## Agent Interaction Pattern

The workflow was sequential with review loops:

1. **Architect Agent** proposed the service model, SQLite persistence, worker pool, and back pressure.
2. **Crawler Agent** refined crawl semantics, duplicate prevention, and HTML parsing rules.
3. **Indexing/Search Agent** defined tokenization, inverted index storage, and scoring.
4. **Interface Agent** added HTTP endpoints, CLI commands, and a browser UI.
5. **QA/Critic Agent** reviewed the design and pushed for WAL mode, durable frontier state, and explicit documentation of limitations.
6. **Human decision-maker** accepted, modified, or rejected agent suggestions and finalized implementation choices.

## Important Design Decisions Produced by Agent Collaboration

### Decision 1: Long-lived service instead of one-shot scripts
Reason: search must work while indexing is active. A resident local server is the simplest way to satisfy that requirement.

### Decision 2: SQLite in WAL mode
Reason: enables concurrent readers and writers on one machine and gives durability without external infrastructure.

### Decision 3: Global `seen_urls`
Reason: the assignment says never crawl the same page twice. The chosen interpretation applies deduplication globally across jobs.

### Decision 4: Simple native indexing instead of a search library
Reason: the prompt explicitly prefers language-native functionality rather than libraries that solve the exercise out of the box.

### Decision 5: Bounded frontier queue + fetch-rate limit
Reason: queue depth alone limits memory growth, while a shared rate limit prevents uncontrolled fetch pressure.

## How Outputs Were Evaluated

Each agent output was judged on four criteria:
- does it satisfy the assignment requirement?
- is it implementable with standard library tools?
- does it remain understandable to an evaluator?
- does it preserve correctness under concurrency?

Suggestions that added too much dependency weight or hid the core logic inside external packages were rejected.

## Why this satisfies the multi-agent requirement

The project was not built by asking one undifferentiated AI prompt to generate everything at once. Instead, it was scoped through specialized agent roles with separate responsibilities, outputs, prompts, review criteria, and handoffs. That demonstrates **clear multi-agent collaboration during development**, which is what the assignment requires.
