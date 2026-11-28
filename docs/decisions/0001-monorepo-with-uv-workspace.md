# 1. One repository, uv workspace

Date: 28 November 2026

## Context

The project has a Python API now and will get a Next.js dashboard in phase 3. A test set generator is needed from day one, and it must use the same invoice model as the API so the ground truth cannot drift from what the service extracts.

## Decision

Keep everything in one repository. Python packages live in a uv workspace with one lock file: `apps/api` is the service, `tools/invoice-factory` is the generator. The generator depends on the API package; the API never depends on the generator. The web app will join under `apps/web` with its own package manager.

## Consequences

- One `uv sync` sets up both packages with identical dependency versions.
- The Docker image installs only the API package, so the generator's Playwright and Pillow never reach production.
- Tools, CI and the Makefile sit at the root and cover both packages.
