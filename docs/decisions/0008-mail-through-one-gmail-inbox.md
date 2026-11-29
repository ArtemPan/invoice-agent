# 8. Mail through one Gmail inbox with plus addresses

Date: 29 November 2026

## Context

Accounts payable teams receive invoices by email, so the demo should take them that way too. A forwarding address on our own domain is the usual design, but the project has no domain. Connecting each visitor's own mailbox over IMAP or OAuth would need their password or a verified Google app, and no prospective client would hand either to a demo.

## Decision

One Gmail account receives everything. Gmail delivers `local+tag@gmail.com` to `local@gmail.com` and keeps the tag in the recipient headers, so every user gets an address with a random ten-character tag, stored with the user. The API reads the inbox over IMAP with an app password every minute and when someone presses "Check mail now", at most every fifteen seconds. It reads the spam folder too, because mail from a new sender with a PDF often lands there.

For each message it finds the owner by the tag in `To`, `Cc`, `Delivered-To` or `X-Original-To`, queues every PDF attachment, forwarded messages included, through the same service as uploads, and writes a one-line outcome the user can see. Every message, including mail for unknown tags, is then moved to the Gmail trash, found by its `\Trash` flag because folder names follow the account language.

## Consequences

- No domain, mail provider or webhook is needed, and the feature switches off cleanly when the IMAP settings are absent.
- Mail counts against the same upload limits and duplicate checks as uploads.
- Polling runs only while the free API is awake. Someone forwarding an invoice usually has the page open, which keeps it awake; a paid instance or a push notification from Gmail would remove the delay.
- Tags are secrets in practice: anyone who knows one can send documents into that account. They are long enough not to be guessed and can be rotated by clearing the column.
