# 7. Free hosting, with files in Postgres

Date: 28 November 2026

## Context

The public demo has to cost nothing to run and protect the Gemini free quota. The free tiers that fit are Vercel for Next.js, Render for the API's Docker image and Neon for Postgres. Render's free service sleeps after fifteen minutes without traffic and loses its disk on every restart. Render's own free Postgres is deleted after thirty days, Neon's free database does not expire.

Uploaded PDFs need a home that survives restarts. Object storage such as Cloudflare R2 is the usual answer but adds a fourth service, credentials and a card on file.

## Decision

PDFs go into a `stored_files` table behind the existing `FileStore` interface, keyed by their SHA-256. One file uploaded by many people, and every copy of a showcase example, is stored once. An hourly job deletes files no document refers to.

Visitors are kept within the quota by limits counted from the `documents` table: three uploads per guest, twenty per member per day and three hundred for the whole app per day. Guests start with copies of seven examples processed once by `invoice-agent seed-showcase`, so the first thing they see costs no model call.

The landing page asks the API for `/health` as soon as it opens and tells the visitor the server is waking up while Render starts it.

## Consequences

- One database holds everything, so a backup or a fresh environment is one `pg_dump` or one migration away.
- Neon's 1 GB is enough for thousands of typical invoices at 50 to 300 KB each. Moving to object storage later means writing one more `FileStore` class.
- The first visitor after a quiet period waits about a minute. A paid Render instance at $7 a month removes the wait without code changes.

## Update, 30 November 2026: keeping the API awake

An outside monitor now calls `/live` every five minutes, so Render never puts the API to sleep. One always-on service fits inside Render's 750 free hours a month.

An awake API must not keep Neon awake too, because Neon's free compute hours would run out in about two weeks. Two things used to touch the database all the time: the worker asked for the next document every second, and Render's health check ran `SELECT 1`. Now the upload route and the mail reader wake the worker as soon as they queue a document, and its own check of the queue happens once an hour, for anything another process queued. Render checks `/live`, which answers without the database, while the web app still asks `/health`, so a visitor is told when the database is the part that is waking up. Left alone, the database now wakes only for the hourly jobs.
