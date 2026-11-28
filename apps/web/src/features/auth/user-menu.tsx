"use client";

import { LogOut } from "lucide-react";

import type { Me } from "@/api/types";
import { Button } from "@/components/ui/button";

import { useSignOut } from "./queries";

export function UserMenu({ me }: { me: Me }) {
  const signOut = useSignOut();
  return (
    <div className="flex items-center gap-2">
      <span className="hidden text-sm text-muted sm:inline">{me.user.email ?? "Guest"}</span>
      <Button variant="ghost" onClick={() => signOut.mutate()} disabled={signOut.isPending}>
        <LogOut aria-hidden className="size-4" />
        Sign out
      </Button>
    </div>
  );
}
