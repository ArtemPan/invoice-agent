"use client";

import { ArrowUp, FileText, Sparkles } from "lucide-react";
import Link from "next/link";
import { type FormEvent, type KeyboardEvent, useEffect, useRef, useState } from "react";

import type { ChatAnswer } from "@/api/types";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";
import { cn } from "@/lib/cn";

import { AnswerText } from "./answer-text";
import { useAsk } from "./queries";
import { stepLabel } from "./steps";

type Turn = { role: "user"; text: string } | ({ role: "assistant"; text: string } & Omit<ChatAnswer, "answer">);

const SUGGESTIONS = [
  "Which invoices need my attention?",
  "How much did we spend per supplier in November?",
  "What got more expensive?",
  "Show the invoices from Clark, Newman and Johnson",
];
const HISTORY_SENT = 12;

function AnswerExtras({ turn }: { turn: Extract<Turn, { role: "assistant" }> }) {
  const steps = [...new Set(turn.steps.map((step) => stepLabel(step.tool)))];
  return (
    <div className="mt-3 flex flex-col gap-2">
      {turn.documents.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {turn.documents.slice(0, 8).map((document) => (
            <Link
              key={document.id}
              href={`/documents/${document.id}`}
              className="inline-flex items-center gap-1 rounded-md bg-white px-2 py-1 text-xs font-medium text-brand ring-1 ring-line hover:ring-brand/40"
            >
              <FileText aria-hidden className="size-3.5" />
              {document.label}
            </Link>
          ))}
        </div>
      ) : null}
      {steps.length > 0 ? <p className="text-xs text-muted">{steps.join(" · ")}</p> : null}
    </div>
  );
}

function Bubble({ turn }: { turn: Turn }) {
  const mine = turn.role === "user";
  return (
    <div className={cn("flex", mine ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed",
          mine ? "bg-brand whitespace-pre-wrap text-white" : "bg-canvas text-ink ring-1 ring-line",
        )}
      >
        {turn.role === "assistant" ? (
          <>
            <AnswerText text={turn.text} />
            <AnswerExtras turn={turn} />
          </>
        ) : (
          turn.text
        )}
      </div>
    </div>
  );
}

export function ChatScreen() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [draft, setDraft] = useState("");
  const ask = useAsk();
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottom.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [turns, ask.isPending]);

  function send(question: string) {
    const text = question.trim();
    if (!text || ask.isPending) {
      return;
    }
    const asked: Turn[] = [...turns, { role: "user", text }];
    setTurns(asked);
    setDraft("");
    ask.mutate(
      asked.slice(-HISTORY_SENT).map((turn) => ({ role: turn.role, text: turn.text })),
      {
        onSuccess: (reply) =>
          setTurns((current) => [
            ...current,
            { role: "assistant", text: reply.answer, steps: reply.steps, documents: reply.documents },
          ]),
      },
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    send(draft);
  }

  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send(draft);
    }
  }

  return (
    <>
      <div className="flex flex-col gap-1">
        <h1 className="text-2xl font-semibold">Ask about your invoices</h1>
        <p className="text-muted">
          The assistant answers from your own invoices only. It looks them up and adds them up with exact code, so the
          numbers are never guessed.
        </p>
      </div>
      <Card className="flex min-h-[60vh] flex-col">
        <div className="flex flex-1 flex-col gap-3 p-5">
          {turns.length === 0 ? (
            <div className="m-auto flex max-w-lg flex-col items-center gap-4 py-10 text-center">
              <span className="grid size-10 place-items-center rounded-xl bg-brand/10 text-brand">
                <Sparkles aria-hidden className="size-5" />
              </span>
              <p className="text-muted">Try one of these, or ask your own question.</p>
              <div className="flex flex-wrap justify-center gap-2">
                {SUGGESTIONS.map((suggestion) => (
                  <Button key={suggestion} variant="secondary" onClick={() => send(suggestion)}>
                    {suggestion}
                  </Button>
                ))}
              </div>
            </div>
          ) : (
            turns.map((turn, index) => <Bubble key={index} turn={turn} />)
          )}
          {ask.isPending ? (
            <div className="flex items-center gap-2 text-sm text-muted" role="status">
              <Spinner /> Looking through your invoices…
            </div>
          ) : null}
          {ask.error ? <Alert tone="error">{ask.error.message}</Alert> : null}
          <div ref={bottom} />
        </div>
        <form onSubmit={submit} className="flex items-end gap-2 border-t border-line p-3">
          <label htmlFor="question" className="sr-only">
            Your question
          </label>
          <textarea
            id="question"
            rows={1}
            value={draft}
            maxLength={4000}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={keyDown}
            placeholder="Ask about suppliers, totals, prices or problems…"
            className="max-h-40 min-h-10 flex-1 resize-none rounded-lg border border-line px-3 py-2 text-sm outline-none focus:border-brand"
          />
          <Button type="submit" aria-label="Send" disabled={!draft.trim() || ask.isPending} className="h-10">
            <ArrowUp aria-hidden className="size-4" />
          </Button>
        </form>
      </Card>
    </>
  );
}
