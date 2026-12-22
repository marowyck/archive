"use client";

import { useState } from "react";

/** Runs one request at a time and keeps its error for the form to show. */
export function useAction<A extends unknown[]>(action: (...args: A) => Promise<unknown>) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function run(...args: A) {
    setBusy(true);
    setError("");
    try {
      await action(...args);
      return true;
    } catch (problem) {
      setError((problem as Error).message);
      return false;
    } finally {
      setBusy(false);
    }
  }

  return { run, busy, error };
}
