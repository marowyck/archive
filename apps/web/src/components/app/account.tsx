"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { api, forgetEverything, useUser } from "@/lib/api";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { Field, FormError, Input } from "../ui/field";
import { Loading, PageHeader, Panel } from "../ui/panel";
import { useAction } from "../ui/use-action";

export function AccountSettings() {
  const user = useUser();
  const router = useRouter();
  const [deleting, setDeleting] = useState(false);
  const rename = useAction(async (form: FormData) => {
    await user.mutate(api.patch("/auth/me", { name: form.get("name") }), { revalidate: false });
    toast("Name saved");
  });
  const password = useAction(async (form: FormData) => {
    await api.post("/auth/password", Object.fromEntries(form));
    toast("Password changed. Other devices were signed out.");
  });
  const remove = useAction(async (form: FormData) => {
    await api.post("/auth/delete-account", { email: form.get("email") });
    router.replace("/");
    await forgetEverything();
  });
  if (!user.data) return <Loading />;

  return (
    <>
      <PageHeader title="Account" description={user.data.email} />
      <div className="grid max-w-4xl gap-6 lg:grid-cols-2">
        <Panel title="Name">
          <form
            className="space-y-4"
            onSubmit={(event) => {
              event.preventDefault();
              void rename.run(new FormData(event.currentTarget));
            }}
          >
            <FormError message={rename.error} />
            <Field label="Name">{(props) => <Input name="name" defaultValue={user.data?.name} required maxLength={100} {...props} />}</Field>
            <Button type="submit" busy={rename.busy}>
              Save name
            </Button>
          </form>
        </Panel>
        <Panel title="Password">
          <form
            className="space-y-4"
            onSubmit={async (event) => {
              event.preventDefault();
              const form = event.currentTarget;
              if (await password.run(new FormData(form))) form.reset();
            }}
          >
            <FormError message={password.error} />
            <Field label="Current password">{(props) => <Input name="current" type="password" autoComplete="current-password" required {...props} />}</Field>
            <Field label="New password" hint="At least 10 characters">
              {(props) => <Input name="new" type="password" autoComplete="new-password" minLength={10} required {...props} />}
            </Field>
            <Button type="submit" busy={password.busy}>
              Change password
            </Button>
          </form>
        </Panel>
        <Panel title="Delete account">
          <p className="mb-4 text-muted">Also deletes every workspace where you are the only owner.</p>
          <Button variant="danger" onClick={() => setDeleting(true)}>
            Delete account
          </Button>
        </Panel>
      </div>
      <Dialog open={deleting} onOpenChange={setDeleting} title="Delete your account?" description="This cannot be undone. Type your email to confirm.">
        <form
          className="space-y-4"
          onSubmit={(event) => {
            event.preventDefault();
            void remove.run(new FormData(event.currentTarget));
          }}
        >
          <FormError message={remove.error} />
          <Field label="Email">{(props) => <Input name="email" type="email" required autoComplete="off" {...props} />}</Field>
          <Button type="submit" variant="danger" busy={remove.busy}>
            Delete account
          </Button>
        </form>
      </Dialog>
    </>
  );
}
