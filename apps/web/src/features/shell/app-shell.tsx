"use client";

import { useRouter } from "next/navigation";
import { type ReactNode, useEffect } from "react";

import { isSignedOut } from "@/api/client";
import { Logo } from "@/components/logo";
import { GuestBanner } from "@/features/auth/guest-banner";
import { useMe } from "@/features/auth/queries";
import { UserMenu } from "@/features/auth/user-menu";

export function AppShell({ children }: { children: ReactNode }) {
  const me = useMe();
  const router = useRouter();
  const signedOut = isSignedOut(me.error);

  useEffect(() => {
    if (signedOut) {
      router.replace("/");
    }
  }, [signedOut, router]);

  return (
    <div className="flex flex-1 flex-col">
      <header className="border-b border-line bg-white">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4 sm:px-6">
          <Logo href="/documents" />
          {me.data ? <UserMenu me={me.data} /> : null}
        </div>
      </header>
      {me.data ? <GuestBanner me={me.data} /> : null}
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-4 py-8 sm:px-6">{children}</main>
    </div>
  );
}
