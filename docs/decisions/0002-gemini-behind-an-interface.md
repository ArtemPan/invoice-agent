# 2. Gemini behind a small interface

Date: 28 November 2026

## Context

Gemini Flash-Lite reads PDFs directly, supports a JSON response schema and has a free tier, which makes it a good default for a project that should cost nothing to run. Model prices, limits and quality change every few months, and tests must not call a paid or rate-limited API.

## Decision

The pipeline depends on a `DocumentReader` protocol with one method, `read(document, feedback)`. `GeminiReader` is one implementation; `FakeReader` replays prepared answers in tests. Model names are pinned to exact versions in settings, not `-latest` aliases. Retries, throttling and caching are separate wrappers around any reader.

## Consequences

- Switching to another provider means writing one class.
- No test talks to the network; CI runs without an API key.
- Evaluation results stay comparable because a pinned model does not change underneath them.
