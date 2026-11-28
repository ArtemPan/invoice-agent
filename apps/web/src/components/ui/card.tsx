import type { ComponentProps } from "react";

import { cn } from "@/lib/cn";

export function Card({ className, ...props }: ComponentProps<"section">) {
  return <section className={cn("rounded-xl border border-line bg-white shadow-sm", className)} {...props} />;
}

export function CardHeader({ title, aside }: { title: string; aside?: React.ReactNode }) {
  return (
    <header className="flex items-center justify-between gap-3 border-b border-line px-5 py-3">
      <h2 className="text-sm font-semibold">{title}</h2>
      {aside}
    </header>
  );
}
