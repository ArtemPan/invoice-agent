"use client";

import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Spinner } from "@/components/ui/spinner";

const SLOW_AFTER_MS = 1_500;

async function checkHealth(): Promise<true> {
  const response = await fetch("/api/health", { cache: "no-store" });
  if (!response.ok) {
    throw new Error(`the server answered ${response.status}`);
  }
  return true;
}

export function useServerReady() {
  return useQuery({
    queryKey: ["health"],
    queryFn: checkHealth,
    retry: 40,
    retryDelay: 3_000,
    staleTime: 60_000,
  });
}

export function ServerStatus() {
  const health = useServerReady();
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => setSlow(true), SLOW_AFTER_MS);
    return () => clearTimeout(timer);
  }, []);

  if (health.isSuccess) {
    return (
      <p className="inline-flex items-center gap-2 text-sm text-muted">
        <span aria-hidden className="size-2 rounded-full bg-emerald-500" /> Server is up
      </p>
    );
  }
  if (health.isError) {
    return <p className="text-sm text-red-700">The server is not answering. Please try again in a few minutes.</p>;
  }
  if (!slow) {
    return null;
  }
  return (
    <p role="status" className="inline-flex items-center gap-2 text-sm text-muted">
      <Spinner /> Waking the server up. The free hosting sleeps when nobody uses it, so this can take up to a minute.
    </p>
  );
}
