import { FileCheck2 } from "lucide-react";
import Link from "next/link";

export function Logo({ href = "/" }: { href?: string }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2 font-semibold">
      <span className="grid size-7 place-items-center rounded-lg bg-brand text-white">
        <FileCheck2 aria-hidden className="size-4" />
      </span>
      Invoice Agent
    </Link>
  );
}
