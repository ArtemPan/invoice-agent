# Invoice Agent

Reads supplier invoices with an LLM, checks the numbers with plain rules and stores the results in Postgres.

Work in progress. The design for the first phase is in [docs/specs](docs/specs/2026-11-28-phase-1-extraction-service.md).

## Development

Requirements: [uv](https://docs.astral.sh/uv/) and Docker.

```bash
make install
make check
```
