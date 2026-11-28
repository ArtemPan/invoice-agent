import { AppShell } from "@/features/shell/app-shell";

export default function DocumentsLayout({ children }: LayoutProps<"/documents">) {
  return <AppShell>{children}</AppShell>;
}
