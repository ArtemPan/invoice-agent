# 5. One read per document, one repair at most

Date: 28 November 2026

## Context

Classifying a document and extracting its fields could be two model calls. On the free tier every call counts against a daily limit, and the model sees the whole document either way. Models also misread digits occasionally, and plain retries repeat the same mistake.

## Decision

The first call returns the document kind and, for invoices, all fields. Deterministic rules then check the arithmetic. If any rule reports an error, the pipeline makes one repair call that sends the document again with the previous answer and the list of problems. Whatever comes back is final: valid, or needs review.

## Consequences

- A clean invoice costs one call; a misread one costs two, never more.
- The repair is targeted, because the model is told which field failed and why.
- Invoices that are genuinely wrong on paper stay wrong after the repair, which is the correct outcome: they go to a person.
- The graph is built with LangGraph so phase 2 can pause it for human approval and resume it from a checkpoint.
