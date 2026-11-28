"use client";

import { ArrowRight } from "lucide-react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { ButtonLink } from "@/components/ui/button-link";
import { Spinner } from "@/components/ui/spinner";

import { useMe, useStartGuest } from "./queries";

export function StartButtons() {
  const me = useMe();
  const startGuest = useStartGuest();

  if (me.data) {
    return (
      <ButtonLink href="/documents" size="lg">
        Open your documents <ArrowRight aria-hidden className="size-4" />
      </ButtonLink>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      <div className="flex flex-wrap gap-3">
        <Button size="lg" onClick={() => startGuest.mutate()} disabled={startGuest.isPending}>
          {startGuest.isPending ? <Spinner /> : null}
          Try it without signing up
        </Button>
        <ButtonLink href="/login" variant="secondary" size="lg">
          Sign in
        </ButtonLink>
      </div>
      {startGuest.error ? <Alert tone="error">{startGuest.error.message}</Alert> : null}
    </div>
  );
}
