"use client";
import { ClipboardList, FileDown, FolderKanban, GitCompareArrows, History, LayoutDashboard, LogOut, Menu, MessageSquareText, MessagesSquare, Network, Plus, Settings, ShieldAlert, X } from "lucide-react";
import Link from "next/link";
import { useParams, usePathname, useRouter } from "next/navigation";
import { useEffect, useState, type ReactNode } from "react";
import { api, clearCache, useApi } from "@/lib/api";
import type { Project, User } from "@/lib/types";
import { Logo } from "./logo";
import { Notice, Sample, ToastProvider } from "./ui";

export const useProjectId = () => useParams<{ id: string }>().id;

function NavLink({ href, icon: Icon, children, count, exact }: { href: string; icon: typeof Plus; children: ReactNode; count?: number; exact?: boolean }) {
  const path = usePathname();
  const active = exact ? path === href : path === href || path.startsWith(`${href}/`);
  return (
    <Link href={href} aria-current={active ? "page" : undefined}
      className={`flex min-h-9 items-center gap-2.5 rounded-lg px-2.5 text-sm font-medium transition-colors ${active ? "bg-ink text-white" : "text-muted hover:bg-ink/5 hover:text-ink"}`}>
      <Icon size={16} aria-hidden /><span className="flex-1">{children}</span>
      {!!count && <span className={`rounded px-1.5 text-xs tabular-nums ${active ? "bg-white/20" : "bg-ink/[0.07]"}`}>{count}</span>}
    </Link>
  );
}

function ProjectNav({ id }: { id: string }) {
  const { data: p } = useApi<Project>(`/projects/${id}`);
  const base = `/projects/${id}`;
  return (
    <div className="mt-6">
      <div className="mb-2 px-2.5"><p className="line-clamp-2 text-sm font-semibold leading-snug">{p?.name ?? "Project"}</p>{p?.is_sample && <div className="mt-1"><Sample /></div>}</div>
      <nav aria-label="Project" className="space-y-0.5">
        <NavLink href={base} exact icon={FolderKanban}>Overview</NavLink>
        <NavLink href={`${base}/requirements`} icon={ClipboardList} count={p?.counts.pending}>Requirements</NavLink>
        <NavLink href={`${base}/simulator`} icon={MessagesSquare}>Client simulator</NavLink>
        <NavLink href={`${base}/answers`} icon={MessageSquareText}>Client answers</NavLink>
        <NavLink href={`${base}/map`} icon={Network}>Project map</NavLink>
        <NavLink href={`${base}/changes`} icon={GitCompareArrows} count={p?.draft_changes}>Change impact</NavLink>
        <NavLink href={`${base}/risks`} icon={ShieldAlert} count={p?.counts.open_risks}>Risks</NavLink>
        <NavLink href={`${base}/history`} icon={History}>History</NavLink>
        <NavLink href={`${base}/export`} icon={FileDown}>Export</NavLink>
      </nav>
    </div>
  );
}

export function Shell({ children }: { children: ReactNode }) {
  const router = useRouter();
  const path = usePathname();
  const { id } = useParams<{ id?: string }>();
  const { data: user, error, mutate } = useApi<User>("/auth/me");
  const [menu, setMenu] = useState<string | null>(null);
  const open = menu === path; // navigating closes the menu
  useEffect(() => { if (error?.status === 401) router.replace("/login"); }, [error, router]);

  const signOut = async () => { try { await api("POST", "/auth/logout"); } finally { await clearCache(); router.push("/"); } };
  if (!user) return (
    <div className="mx-auto max-w-md px-6 py-24">
      {error && error.status !== 401 ? <Notice tone="error" action={<button className="font-medium underline" onClick={() => mutate()}>Try again</button>}>{error.message}</Notice> : <p role="status" className="text-muted">Opening your workspace</p>}
    </div>
  );
  return (
    <ToastProvider>
      <div className="lg:grid lg:grid-cols-[15.5rem_minmax(0,1fr)]">
        <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-3 focus:top-3 focus:z-50 focus:rounded-lg focus:bg-ink focus:px-3 focus:py-2 focus:text-white">Skip to content</a>
        <div className="sticky top-0 z-30 flex items-center justify-between border-b border-line bg-paper px-4 py-3 lg:hidden">
          <Link href="/dashboard" aria-label="Dashboard"><Logo /></Link>
          <button aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setMenu(open ? null : path)} className="rounded-lg p-2 hover:bg-ink/5">{open ? <X size={20} /> : <Menu size={20} />}</button>
        </div>
        <aside className={`${open ? "fixed inset-x-0 bottom-0 top-[57px] z-20 flex" : "hidden"} flex-col overflow-y-auto border-r border-line bg-paper px-3 pb-4 pt-5 lg:sticky lg:top-0 lg:flex lg:h-dvh`}>
          <Link href="/dashboard" className="mb-5 hidden px-2.5 lg:block" aria-label="Dashboard"><Logo /></Link>
          <nav aria-label="Main" className="space-y-0.5"><NavLink href="/dashboard" icon={LayoutDashboard}>Dashboard</NavLink><NavLink href="/projects/new" icon={Plus}>New project</NavLink></nav>
          {id && <ProjectNav id={id} />}
          <div className="mt-auto space-y-0.5 border-t border-line pt-3">
            <p className="truncate px-2.5 pb-1 text-sm"><span className="font-medium">{user.name}</span>{user.is_demo && <span className="block text-xs text-muted">Deleted after 24 hours</span>}</p>
            <NavLink href="/settings" icon={Settings}>Settings</NavLink>
            <button onClick={signOut} className="flex min-h-9 w-full items-center gap-2.5 rounded-lg px-2.5 text-sm font-medium text-muted hover:bg-ink/5 hover:text-ink"><LogOut size={16} aria-hidden />{user.is_demo ? "Leave demo" : "Sign out"}</button>
          </div>
        </aside>
        <main id="main" className="mx-auto w-full max-w-6xl px-4 py-7 sm:px-8">{children}</main>
      </div>
    </ToastProvider>
  );
}
