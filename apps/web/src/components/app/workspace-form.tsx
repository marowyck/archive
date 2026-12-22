"use client";

import { useState } from "react";
import type { Color, MarkName, Workspace } from "@/lib/types";
import { cn, label } from "@/lib/utils";
import { MARK_NAMES, TEXT_COLOR, WorkspaceMark } from "../micro/marks";
import { Button } from "../ui/button";
import { Field, FormError, Input, Textarea } from "../ui/field";
import { useAction } from "../ui/use-action";

const COLORS = Object.keys(TEXT_COLOR) as Color[];

export type WorkspaceFields = Pick<Workspace, "name" | "description" | "color" | "mark">;

/** Name, description and visual identity. Used to create and to edit. */
export function WorkspaceForm({ initial, action, onSave }: { initial?: WorkspaceFields; action: string; onSave: (fields: WorkspaceFields) => Promise<unknown> }) {
  const [color, setColor] = useState<Color>(initial?.color ?? "lavender");
  const [mark, setMark] = useState<MarkName>(initial?.mark ?? "orbit");
  const save = useAction(onSave);

  return (
    <form
      className="space-y-5"
      onSubmit={(event) => {
        event.preventDefault();
        const form = new FormData(event.currentTarget);
        void save.run({ name: String(form.get("name")), description: String(form.get("description")), color, mark });
      }}
    >
      <FormError message={save.error} />
      <Field label="Name">{(props) => <Input name="name" required maxLength={100} defaultValue={initial?.name} {...props} />}</Field>
      <Field label="Description">{(props) => <Textarea name="description" maxLength={500} defaultValue={initial?.description} {...props} />}</Field>
      <Choices legend="Colour">
        {COLORS.map((name) => (
          <Choice key={name} name="color" text={label(name)} checked={color === name} onChange={() => setColor(name)}>
            <span className={cn("size-5 rounded-full bg-current", TEXT_COLOR[name])} />
          </Choice>
        ))}
      </Choices>
      <Choices legend="Mark">
        {MARK_NAMES.map((name) => (
          <Choice key={name} name="mark" text={label(name)} checked={mark === name} onChange={() => setMark(name)}>
            <WorkspaceMark mark={name} color={color} className="size-7" />
          </Choice>
        ))}
      </Choices>
      <Button type="submit" variant="primary" busy={save.busy}>
        {action}
      </Button>
    </form>
  );
}

function Choices({ legend, children }: { legend: string; children: React.ReactNode }) {
  return (
    <fieldset>
      <legend className="mb-1.5 text-xs">{legend}</legend>
      <div className="flex flex-wrap gap-2">{children}</div>
    </fieldset>
  );
}

function Choice({ name, text, checked, onChange, children }: { name: string; text: string; checked: boolean; onChange: () => void; children: React.ReactNode }) {
  return (
    <label title={text} className="grid size-11 cursor-pointer place-items-center rounded-md border hover:border-edge has-checked:border-ink has-checked:bg-raised has-focus-visible:outline-2">
      <input type="radio" name={name} aria-label={text} checked={checked} onChange={onChange} className="sr-only" />
      {children}
    </label>
  );
}
