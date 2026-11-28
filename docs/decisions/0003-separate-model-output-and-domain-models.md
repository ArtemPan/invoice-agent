# 3. Separate models for model output and for the domain

Date: 28 November 2026

## Context

A language model returns text. Amounts may come back as `"£1,240.00"`, dates in unexpected formats, fields may be missing. Money must never pass through a binary float.

## Decision

`ExtractedInvoice` describes what the model is asked for: every field optional, every number and date a string. `Invoice` is the strict domain model with `Decimal`, `date` and a currency enum, frozen after creation. One function, `normalise`, turns the first into the second and reports anything it cannot parse as issues with a field path instead of raising.

## Consequences

- Everything after `normalise` can trust its data.
- Parsing problems become feedback for the repair step, with the exact field named.
- The JSON schema sent to the model contains no numeric types, which a test enforces.
