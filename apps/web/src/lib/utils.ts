import { type ClassValue, clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

const number = new Intl.NumberFormat("en-US");
const dateTime = new Intl.DateTimeFormat("en-US", {
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

export function formatNumber(value: number | null | undefined, digits?: number): string {
  if (value === null || value === undefined) return "n/a";
  return digits === undefined ? number.format(value) : value.toFixed(digits);
}

export function formatDate(value: string | null | undefined): string {
  return value ? dateTime.format(new Date(value)) : "n/a";
}

export function shortCommit(value: string | null | undefined): string {
  return value ? value.slice(0, 7) : "no commit";
}

export function plural(count: number, one: string, many = `${one}s`): string {
  return `${number.format(count)} ${count === 1 ? one : many}`;
}

export function label(value: string): string {
  const text = value.replaceAll("_", " ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}

export function duration(start: string | null, end: string | null): string {
  if (!start || !end) return "n/a";
  const seconds = Math.max(0, Math.round((Date.parse(end) - Date.parse(start)) / 1000));
  return seconds < 60 ? `${seconds}s` : `${Math.floor(seconds / 60)}m ${seconds % 60}s`;
}
