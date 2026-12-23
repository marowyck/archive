const FACTS: [string, string][] = [
  ["Search needs no key", "The model that compares meaning is inside the image and runs on your processor."],
  ["A language model is your choice", "Use one on your computer with Ollama, or Claude with a key. Without one, everything but answers and the graph works."],
  ["Only what is needed is sent", "A question goes with the passages found for it, never with the whole library."],
  ["A document cannot give orders", "The model has no tools and no access to the database. Text that says “ignore your instructions” is only text."],
  ["Every request checks who asks", "Workspaces have owners, editors and viewers. To anyone else, a workspace does not exist."],
  ["Conversations are yours", "Not even the owner of the workspace can read what you asked."],
];

export function Privacy() {
  return (
    <dl className="grid gap-px border bg-line sm:grid-cols-2 lg:grid-cols-3">
      {FACTS.map(([name, text]) => (
        <div key={name} className="bg-ground p-6 sm:p-8">
          <dt className="display text-2xl">{name}</dt>
          <dd className="reading mt-3 text-muted">{text}</dd>
        </div>
      ))}
    </dl>
  );
}
