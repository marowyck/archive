"use client";

import { Activity, ChartColumn, ChevronsUpDown, Compass, FolderTree, Gauge, LayoutGrid, LibraryBig, LogOut, Menu, MessagesSquare, NotebookPen, Search as SearchIcon, SlidersHorizontal, UserRound, Waypoints, X, type LucideIcon } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { DropdownMenu } from "radix-ui";
import { Suspense, useEffect, useState } from "react";
import { api, forgetEverything, useApi, useUser } from "@/lib/api";
import type { Workspace } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useWorkspace } from "@/lib/workspace";
import { Logo, WorkspaceMark } from "../micro/marks";
import { Button } from "../ui/button";
import { Failure, Loading } from "../ui/panel";

interface Item {
  href: string;
  text: string;
  icon: LucideIcon;
}

const WORKSPACE_ITEMS: Item[] = [
  { href: "", text: "Overview", icon: LayoutGrid },
  { href: "/search", text: "Search", icon: SearchIcon },
  { href: "/chat", text: "Chat", icon: MessagesSquare },
  { href: "/graph", text: "Graph", icon: Waypoints },
  { href: "/discover", text: "Discover", icon: Compass },
  { href: "/library", text: "Library", icon: LibraryBig },
  { href: "/collections", text: "Collections", icon: FolderTree },
  { href: "/notes", text: "Notes", icon: NotebookPen },
  { href: "/queue", text: "Processing", icon: Activity },
  { href: "/quality", text: "Quality", icon: Gauge },
  { href: "/analytics", text: "Analytics", icon: ChartColumn },
  { href: "/settings", text: "Settings", icon: SlidersHorizontal },
];

const GENERAL_ITEMS: Item[] = [
  { href: "/workspaces", text: "Workspaces", icon: LayoutGrid },
  { href: "/account", text: "Account", icon: UserRound },
];

export function Shell({ children }: { children: React.ReactNode }) {
  const user = useUser();
  const router = useRouter();
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const signedOut = user.error?.status === 401;

  useEffect(() => {
    if (signedOut) router.replace(`/login?next=${encodeURIComponent(pathname + location.search)}`);
  }, [signedOut, router, pathname]);

  if (user.error && !signedOut) {
    return (
      <main className="mx-auto max-w-md px-6 py-24">
        <Failure message={user.error.message} onRetry={() => user.mutate()} />
      </main>
    );
  }
  if (!user.data) return <Loading label="Opening Archive" />;

  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[15rem_minmax(0,1fr)]">
      <a href="#content" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:bg-ink focus:px-3 focus:py-2 focus:text-ground">
        Skip to content
      </a>
      <header className="sticky top-0 z-40 flex h-14 items-center justify-between border-b bg-ground px-4 lg:hidden">
        <Brand />
        <Button variant="quiet" size="icon" aria-expanded={open} aria-controls="navigation" aria-label={open ? "Close menu" : "Open menu"} onClick={() => setOpen(!open)}>
          {open ? <X /> : <Menu />}
        </Button>
      </header>
      <aside
        id="navigation"
        className={cn(
          "fixed inset-x-0 bottom-0 top-14 z-40 flex-col overflow-y-auto border-r bg-ground lg:sticky lg:top-0 lg:flex lg:h-dvh",
          open ? "flex" : "hidden",
        )}
      >
        <div className="hidden h-16 items-center px-5 lg:flex">
          <Brand />
        </div>
        <Navigation pathname={pathname} onNavigate={() => setOpen(false)} />
        <Account name={user.data.name} email={user.data.email} />
      </aside>
      <main id="content" className="min-w-0 px-4 pb-28 pt-6 sm:px-8 sm:pt-8">
        <div className="mx-auto max-w-[84rem]">
          <Suspense fallback={<Loading />}>{children}</Suspense>
        </div>
      </main>
    </div>
  );
}

function Brand() {
  return (
    <Link href="/workspaces" className="flex items-center gap-2.5">
      <Logo className="size-7" />
      <span className="dot text-xl leading-none">Archive</span>
    </Link>
  );
}

function Navigation({ pathname, onNavigate }: { pathname: string; onNavigate: () => void }) {
  const { workspace, id, page } = useWorkspace();
  const items = id ? WORKSPACE_ITEMS.map((item) => ({ ...item, href: page + item.href })) : GENERAL_ITEMS;

  return (
    <nav aria-label="Main" className="flex-1 px-3 py-2">
      {id && <Switcher current={workspace} onNavigate={onNavigate} />}
      <ul className="space-y-0.5">
        {items.map(({ href, text, icon: Icon }) => {
          const active = pathname === href || (href !== page && pathname.startsWith(`${href}/`));
          return (
            <li key={href}>
              <Link
                href={href}
                onClick={onNavigate}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative flex h-9 items-center gap-3 rounded-md px-3",
                  active ? "bg-raised text-ink before:absolute before:inset-y-2 before:left-0 before:w-0.5 before:bg-lavender" : "text-muted hover:text-ink",
                )}
              >
                <Icon className="size-4" aria-hidden />
                {text}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Moves to another workspace without going back to the list. */
function Switcher({ current, onNavigate }: { current?: Workspace; onNavigate: () => void }) {
  const { data } = useApi<Workspace[]>("/workspaces");
  const item = "flex items-center gap-2.5 rounded-sm px-2.5 py-2 outline-none data-highlighted:bg-raised";
  return (
    <DropdownMenu.Root>
      <DropdownMenu.Trigger aria-label="Switch workspace" className="mb-4 flex h-12 w-full items-center gap-2.5 rounded-md border bg-panel px-3 text-left hover:border-edge">
        {current ? <WorkspaceMark mark={current.mark} color={current.color} className="size-6" /> : <span className="size-6" />}
        <span className="min-w-0 flex-1 truncate">{current?.name}</span>
        <ChevronsUpDown className="size-3.5 text-muted" aria-hidden />
      </DropdownMenu.Trigger>
      <DropdownMenu.Portal>
        <DropdownMenu.Content align="start" sideOffset={4} className="z-50 max-h-80 w-[13.5rem] overflow-y-auto rounded-md border border-edge bg-panel p-1">
          {data?.map((w) => (
            <DropdownMenu.Item key={w.id} asChild>
              <Link href={`/w/${w.id}`} onClick={onNavigate} className={item}>
                <WorkspaceMark mark={w.mark} color={w.color} className="size-5" />
                <span className="truncate">{w.name}</span>
              </Link>
            </DropdownMenu.Item>
          ))}
          <DropdownMenu.Separator className="my-1 border-t" />
          <DropdownMenu.Item asChild>
            <Link href="/workspaces" onClick={onNavigate} className={cn(item, "text-muted")}>
              All workspaces
            </Link>
          </DropdownMenu.Item>
        </DropdownMenu.Content>
      </DropdownMenu.Portal>
    </DropdownMenu.Root>
  );
}

function Account({ name, email }: { name: string; email: string }) {
  const router = useRouter();

  async function signOut() {
    await api.post("/auth/logout").catch(() => undefined); // an expired session is already signed out
    router.replace("/login");
    await forgetEverything();
  }

  return (
    <div className="flex items-center justify-between gap-2 border-t px-5 py-3">
      <Link href="/account" className="min-w-0 hover:underline">
        <p className="truncate text-xs">{name}</p>
        <p className="truncate text-[11px] text-muted">{email}</p>
      </Link>
      <Button variant="quiet" size="icon" aria-label="Sign out" title="Sign out" onClick={signOut}>
        <LogOut />
      </Button>
    </div>
  );
}
