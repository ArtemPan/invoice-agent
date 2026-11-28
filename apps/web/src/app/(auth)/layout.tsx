import { Logo } from "@/components/logo";

export default function AuthLayout({ children }: LayoutProps<"/">) {
  return (
    <div className="flex flex-1 flex-col items-center gap-10 px-4 py-12">
      <Logo />
      {children}
    </div>
  );
}
