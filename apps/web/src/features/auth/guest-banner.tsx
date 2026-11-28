import Link from "next/link";

import type { Me } from "@/api/types";
import { daysUntil } from "@/lib/format";

export function GuestBanner({ me, now }: { me: Me; now?: Date }) {
  if (me.user.kind !== "guest") {
    return null;
  }
  const left = Math.max(0, (me.uploads.limit ?? 0) - me.uploads.used);
  const days = me.user.expires_at ? daysUntil(me.user.expires_at, now) : 0;

  return (
    <div className="border-b border-amber-200 bg-amber-50 text-amber-950">
      <p className="mx-auto max-w-6xl px-4 py-2.5 text-sm sm:px-6">
        You are trying Invoice Agent as a guest: {left} {left === 1 ? "upload" : "uploads"} left, and your documents are
        kept for {days} more {days === 1 ? "day" : "days"}.{" "}
        <Link href="/register" className="font-semibold underline underline-offset-2">
          Create an account
        </Link>{" "}
        to keep them.
      </p>
    </div>
  );
}
