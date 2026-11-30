# 9. Chat through fixed tools, not generated SQL

Date: 30 November 2026

## Context

People want to ask questions such as "how much did we spend with this supplier in November" or "what got more expensive" instead of filtering tables. Letting the model write SQL would answer almost anything, but it could read other users' rows if a query is wrong, and its arithmetic in prose is not reliable. Accounts payable answers have to be exact.

## Decision

The model gets five tools, each a small function over the asking user's invoices: search invoices, spending by supplier, price changes, one invoice in detail and what needs attention. The functions filter and add up with `Decimal` in code and return JSON; the model chooses the tool and its arguments, turns relative periods such as "last month" into dates, and phrases the answer. The system prompt forbids adding up or converting amounts itself and keeps currencies apart.

A plain loop runs it: ask the model, run the tool calls it returns, send the results back, and stop when it answers in text or after five rounds. Gemini 3 needs its own previous turns, including their thought signatures, sent back unchanged, so the Gemini session keeps them for the length of one answer; between questions only the text of the conversation travels. Each answer returns the tools it used and the invoices they returned, which the page shows as links.

Questions count against their own daily limits: 20 for a guest, 50 for a member and 500 for the whole demo.

## Consequences

- A wrong tool call can return the wrong invoices but never another user's, and every amount in an answer comes from code.
- The model can only answer what the tools cover. A new kind of question means a new tool, which is a small, tested function.
- The loop is a dozen lines rather than a LangGraph graph: there is no branching or human pause yet. If approval steps arrive in the chat, it can move into the graph the extraction already uses.
