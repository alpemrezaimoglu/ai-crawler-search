# Interface Agent

## Responsibility
Design the user-facing control surface.

## Prompt
Define a small localhost interface for indexing, searching, and checking status with minimal dependencies.

## Recommendations
- expose `/index`, `/search`, `/status`
- provide CLI wrappers for evaluator convenience
- add a tiny HTML page served from the same process
- show queue depth, active jobs, and back pressure state

## Decisions Accepted
- yes: built-in web UI
- yes: CLI entrypoint with `serve`, `index`, `search`, `status`
