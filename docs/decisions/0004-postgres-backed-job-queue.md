# 4. A job queue in Postgres

Date: 28 November 2026

## Context

Reading an invoice takes from a few seconds to a minute when the model is busy, so uploads must not wait for it. The service already needs Postgres; adding Redis and a separate worker process only for a queue would double the moving parts.

## Decision

An upload stores the file and inserts a `queued` document. A worker inside the API process claims documents with `SELECT ... FOR UPDATE SKIP LOCKED`, marks them `processing`, runs the pipeline outside any transaction and saves the result in a second short transaction. On start-up it returns documents left in `processing` by a crash to the queue. Concurrency is a number of consumer loops, two by default, to stay within free-tier rate limits.

## Consequences

- No extra infrastructure; queued work survives restarts because it lives in the database.
- Several API instances can share the queue safely, as `SKIP LOCKED` never hands the same document to two workers.
- Throughput is bounded by the model rate limit rather than by the queue, so a dedicated broker would add nothing yet. If processing moves to its own service, the worker class can run there unchanged.
