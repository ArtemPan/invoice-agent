# 6. Cookie sessions behind a same-site proxy

Date: 28 November 2026

## Context

The demo needs accounts: guests who start in one click and members who sign in with email and password. The web app runs on Vercel and the API on Render, so they live on different domains. Browsers now block cookies that a page sends to another site, which rules out the simplest setup of the browser calling the API directly with a cookie. Tokens in `localStorage` would work across domains but can be read by any script that ends up on the page.

## Decision

The browser talks only to the web app. Next.js rewrites `/api/*` to the API, so the session cookie belongs to the web app's domain and is sent with every request, including the `<canvas>` preview's PDF download.

Sessions are server-side: a random 256-bit token in an `HttpOnly`, `SameSite=Lax`, `Secure` cookie, with only its SHA-256 stored in the `sessions` table. Signing out deletes the row. Passwords are hashed with Argon2id in a worker thread. A sign-in for an unknown email still verifies against a decoy hash, and ten failures for one email within fifteen minutes lock that email for the rest of the window. Requests that change state are refused when their `Origin` is not the web app.

A guest is an ordinary user row without an email and with an expiry date. Registering turns it into a member in place and issues a new token, so documents stay and the old token stops working.

## Consequences

- No CORS configuration and no tokens in JavaScript; the API does not need to know which frontend calls it beyond the `Origin` list.
- Revoking a session is a single `DELETE`, which signed tokens such as JWTs cannot do without a deny list.
- Every authenticated request costs one indexed lookup. At demo scale that is nothing; a cache in front of `sessions` is the step if it ever matters.
- Uploads pass through Vercel's proxy, which limits request bodies to 4.5 MB, so the demo caps files at 4 MB.
