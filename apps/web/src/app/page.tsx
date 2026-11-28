import { Calculator, FileSearch, RotateCcw } from "lucide-react";

import { Logo } from "@/components/logo";
import { StartButtons } from "@/features/auth/start-buttons";
import { ServerStatus } from "@/features/server/server-status";

const RESULTS = [
  { value: "99.7%", label: "fields read correctly" },
  { value: "35 of 37", label: "invoices without a single mistake" },
  { value: "3 of 4", label: "deliberate arithmetic errors caught" },
  { value: "$0.18", label: "per 100 documents at list prices" },
];

const STEPS = [
  {
    Icon: FileSearch,
    title: "Read",
    text: "Gemini reads the PDF as it is, scans included, and returns typed fields: parties, dates, tax IDs, lines and totals.",
  },
  {
    Icon: Calculator,
    title: "Check",
    text: "Plain code, not the model, checks quantity times price, the sum of lines, tax per rate and the total.",
  },
  {
    Icon: RotateCcw,
    title: "Repair or flag",
    text: "When a check fails, the model looks again with the exact problem. Whatever still does not add up goes to review.",
  },
];

const GITHUB = "https://github.com/ArtemPan/invoice-agent";

export default function HomePage() {
  return (
    <div className="flex flex-1 flex-col">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-5 sm:px-6">
        <Logo />
        <a href={GITHUB} className="text-sm font-medium text-muted hover:text-ink">
          Source on GitHub
        </a>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-16 px-4 pb-16 pt-10 sm:px-6 sm:pt-16">
        <section className="flex max-w-3xl flex-col gap-6">
          <h1 className="text-4xl font-semibold tracking-tight text-balance sm:text-5xl">
            Supplier invoices in, checked data out.
          </h1>
          <p className="text-lg text-muted text-pretty">
            Upload an invoice as a PDF. A language model reads it, plain rules check every number, and anything that
            does not add up is flagged for a person to review instead of being stored wrong.
          </p>
          <StartButtons />
          <ServerStatus />
        </section>

        <section aria-labelledby="results" className="flex flex-col gap-4">
          <h2 id="results" className="text-sm font-semibold uppercase tracking-wide text-muted">
            Measured on 40 test documents
          </h2>
          <dl className="grid grid-cols-2 gap-px overflow-hidden rounded-xl border border-line bg-line lg:grid-cols-4">
            {RESULTS.map((result) => (
              <div key={result.label} className="bg-white p-5">
                <dt className="text-sm text-muted">{result.label}</dt>
                <dd className="mt-1 text-2xl font-semibold tabular-nums">{result.value}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-labelledby="how" className="flex flex-col gap-4">
          <h2 id="how" className="text-sm font-semibold uppercase tracking-wide text-muted">
            How it works
          </h2>
          <ol className="grid gap-4 md:grid-cols-3">
            {STEPS.map(({ Icon, title, text }, index) => (
              <li key={title} className="rounded-xl border border-line bg-white p-5 shadow-sm">
                <div className="flex items-center gap-3">
                  <span className="grid size-9 place-items-center rounded-lg bg-brand/10 text-brand">
                    <Icon aria-hidden className="size-5" />
                  </span>
                  <h3 className="font-semibold">
                    {index + 1}. {title}
                  </h3>
                </div>
                <p className="mt-3 text-sm text-muted">{text}</p>
              </li>
            ))}
          </ol>
        </section>
      </main>

      <footer className="border-t border-line">
        <p className="mx-auto max-w-6xl px-4 py-6 text-sm text-muted sm:px-6">
          FastAPI, LangGraph, Gemini, Postgres and Next.js. All companies in the examples are fictional.
        </p>
      </footer>
    </div>
  );
}
