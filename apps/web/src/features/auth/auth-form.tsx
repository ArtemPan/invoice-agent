"use client";

import Link from "next/link";
import { type FormEvent, useId } from "react";

import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Spinner } from "@/components/ui/spinner";

import { type Credentials, useMe, useRegister, useSignIn } from "./queries";

type Mode = "sign-in" | "register";

const COPY: Record<
  Mode,
  { title: string; submit: string; switchText: string; switchLink: string; switchHref: string }
> = {
  "sign-in": {
    title: "Sign in",
    submit: "Sign in",
    switchText: "No account yet?",
    switchLink: "Create one",
    switchHref: "/register",
  },
  register: {
    title: "Create an account",
    submit: "Create account",
    switchText: "Already registered?",
    switchLink: "Sign in",
    switchHref: "/login",
  },
};

export function AuthForm({ mode }: { mode: Mode }) {
  const signIn = useSignIn();
  const register = useRegister();
  const me = useMe();
  const action = mode === "sign-in" ? signIn : register;
  const copy = COPY[mode];
  const emailId = useId();
  const passwordId = useId();
  const isGuest = me.data?.user.kind === "guest";

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const credentials: Credentials = {
      email: String(form.get("email") ?? ""),
      password: String(form.get("password") ?? ""),
    };
    action.mutate(credentials);
  }

  return (
    <Card className="w-full max-w-sm p-6">
      <h1 className="text-xl font-semibold">{copy.title}</h1>
      {mode === "register" && isGuest ? (
        <p className="mt-2 text-sm text-muted">Your guest documents move to the new account.</p>
      ) : null}
      <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={emailId} className="text-sm font-medium">
            Email
          </label>
          <input
            id={emailId}
            name="email"
            type="email"
            required
            autoComplete="email"
            className="h-10 rounded-lg border border-line px-3 outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor={passwordId} className="text-sm font-medium">
            Password
          </label>
          <input
            id={passwordId}
            name="password"
            type="password"
            required
            minLength={mode === "register" ? 8 : 1}
            maxLength={128}
            autoComplete={mode === "register" ? "new-password" : "current-password"}
            className="h-10 rounded-lg border border-line px-3 outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          {mode === "register" ? <p className="text-xs text-muted">At least 8 characters.</p> : null}
        </div>
        {action.error ? <Alert tone="error">{action.error.message}</Alert> : null}
        <Button type="submit" disabled={action.isPending} className="mt-2">
          {action.isPending ? <Spinner /> : null}
          {copy.submit}
        </Button>
      </form>
      <p className="mt-6 text-sm text-muted">
        {copy.switchText}{" "}
        <Link href={copy.switchHref} className="font-medium text-brand hover:underline">
          {copy.switchLink}
        </Link>
      </p>
    </Card>
  );
}
