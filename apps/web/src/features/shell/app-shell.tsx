"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { type ReactNode, Suspense, useEffect } from "react";

import { isSignedOut } from "@/api/client";
import { cn } from "@/lib/cn";
import { Logo } from "@/components/logo";
import { GuestBanner } from "@/features/auth/guest-banner";
import { useMe } from "@/features/auth/queries";
import { UserMenu } from "@/features/auth/user-menu";

const SECTIONS = [
  { href: "/documents", label: "Documents" },
  { href: "/prices", label: "Prices" },
  { href: "/ask", label: "Ask" },
];

function CurrentSections() {
  return <Sections current={usePathname()} />;
}

function Sections({ current: pathname }: { current: string }) {
  return (
    <nav aria-label="Sections" className="flex gap-1">
      {SECTIONS.map((section) => {
        const current = pathname.startsWith(section.href);
        return (
          <Link
            key={section.href}
            href={section.href}
            aria-current={current ? "page" : undefined}
            className={cn(
              "rounded-lg px-3 py-1.5 text-sm font-medium text-muted hover:text-ink",
              current && "bg-canvas text-ink",
            )}
          >
            {section.label}
          </Link>
        );
      })}
    </nav>
  );
}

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
          <div className="flex items-center gap-6">
            <Logo href="/documents" />
            <Suspense fallback={<Sections current="" />}>
              <CurrentSections />
            </Suspense>
          </div>
          {me.data ? <UserMenu me={me.data} /> : null}
        </div>
      </header>
      {me.data ? <GuestBanner me={me.data} /> : null}
      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col gap-6 px-4 py-8 sm:px-6">{children}</main>
    </div>
  );
}
