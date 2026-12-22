"use client";

import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { api, forgetEverything, rememberUser, useApi } from "@/lib/api";
import type { User } from "@/lib/types";
import { Logo } from "../micro/marks";
import { CatalogueCard } from "../micro/catalogue-card";
import { Button } from "../ui/button";
import { Field, FormError, Input } from "../ui/field";
import { useAction } from "../ui/use-action";

/** Only paths inside this app, so a crafted link cannot send people elsewhere. */
export function safeNext(value: string | null): string {
  return value && /^\/(?![/\\])/.test(value) ? value : "/workspaces";
}

export function AuthForm({ mode }: { mode: "login" | "register" }) {
  const router = useRouter();
  const params = useSearchParams();
  const config = useApi<{ registration: boolean }>("/auth/config");
  const registering = mode === "register";
  const closed = registering && config.data?.registration === false;

  const submit = useAction(async (form: FormData) => {
    const user = await api.post<User>(`/auth/${mode}`, Object.fromEntries(form));
    await forgetEverything();
    rememberUser(user);
    router.replace(safeNext(params.get("next")));
  });

  return (
    <main className="grid min-h-dvh lg:grid-cols-2">
      <div className="flex flex-col px-6 py-8 sm:px-12">
        <Link href="/" className="flex items-center gap-2.5 self-start">
          <Logo className="size-7" />
          <span className="dot text-xl leading-none">Archive</span>
        </Link>
        <div className="my-auto w-full max-w-sm self-center py-12">
          <h1 className="display text-5xl">{registering ? "Create your account" : "Sign in"}</h1>
          <form
            className="mt-8 space-y-5"
            onSubmit={(event) => {
              event.preventDefault();
              void submit.run(new FormData(event.currentTarget));
            }}
          >
            <FormError
              message={closed ? "This server is not accepting new accounts." : submit.error}
            />
            {registering && (
              <Field label="Name">{(props) => <Input name="name" autoComplete="name" required maxLength={100} {...props} />}</Field>
            )}
            <Field label="Email">{(props) => <Input name="email" type="email" autoComplete="email" required {...props} />}</Field>
            <Field label="Password" hint={registering ? "At least 10 characters" : undefined}>
              {(props) => (
                <Input
                  name="password"
                  type="password"
                  autoComplete={registering ? "new-password" : "current-password"}
                  minLength={registering ? 10 : undefined}
                  required
                  {...props}
                />
              )}
            </Field>
            <Button type="submit" variant="primary" className="w-full" busy={submit.busy} disabled={closed}>
              {registering ? "Create account" : "Sign in"}
            </Button>
          </form>
          <p className="mt-6 text-muted">
            {registering ? "Already have an account? " : "New here? "}
            <Link href={`${registering ? "/login" : "/register"}${params.get("next") ? `?next=${encodeURIComponent(safeNext(params.get("next")))}` : ""}`} className="text-ink underline underline-offset-4">
              {registering ? "Sign in" : "Create an account"}
            </Link>
          </p>
        </div>
      </div>
      <div className="grain hidden place-items-center border-l lg:grid">
        <CatalogueCard className="w-4/5 max-w-lg" />
      </div>
    </main>
  );
}
