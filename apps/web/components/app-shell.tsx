"use client";

import type { ReactNode } from "react";
import { useEffect, useState } from "react";

import { ALL_NAV_ITEMS, NAV_SECTIONS, SYNTHETIC_DATA_NOTICE } from "@/lib/constants";
import { formatTodayLong } from "@/lib/format";
import type { LucideIcon } from "lucide-react";
import { Database, Menu, X } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import ApiStatusChip from "@/components/api-status-chip";
import { DemoStatusChip } from "@/components/demo-status-chip";

/**
 * Εφαρμογή-κέλυφος (AppShell):
 * - Σταθερή σκούρα sidebar με πλοήγηση (260–280px) σε desktop.
 * - Συρτάρι πλοήγησης σε κινητό/tablet με προσβάσιμο κουμπί μενού.
 * - Επάνω γραμμή με τίτλο σελίδας, ένδειξη επίδειξης, κατάσταση API και
 *   σημερινή ημερομηνία.
 * - Ενεργή πλοήγηση με aria-current από την τρέχουσα διαδρομή.
 */
export default function AppShell({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const [drawerOpen, setDrawerOpen] = useState(false);

  // Κλείνει το συρτάρι όταν αλλάζει η διαδρομή (σελίδα πλοήγησης).
  useEffect(() => {
    setDrawerOpen(false);
  }, [pathname]);

  // Αποφυγή hydration mismatch για την ημερομηνία (υπολογίζεται στο client).
  const [today, setToday] = useState<string | null>(null);
  useEffect(() => {
    setToday(formatTodayLong());
  }, []);

  // Κλείδωμα κύλισης όσο ανοιχτό το συρτάρι.
  useEffect(() => {
    if (!drawerOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKey);
    };
  }, [drawerOpen]);

  const activeLabel =
    [...ALL_NAV_ITEMS]
      .sort((a, b) => b.href.length - a.href.length)
      .find((item) => pathname === item.href || pathname.startsWith(`${item.href}/`))?.label ??
    "Περιβάλλον εργασίας";

  return (
    <div className="min-h-screen bg-canvas">
      {/* ===================== Σταθερή sidebar (desktop) ===================== */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[268px] flex-col bg-nav-950 text-slate-300 lg:flex">
        <BrandHeader />
        <nav className="scroll-thin flex-1 space-y-6 overflow-y-auto px-3 py-5" aria-label="Κύρια πλοήγηση">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title}>
              <p className="px-3 pb-2 text-2xs font-semibold uppercase tracking-wider text-slate-500">
                {section.title}
              </p>
              <div className="space-y-0.5">
                {section.items.map((item) => (
                  <NavLink key={item.href} {...item} active={isActive(pathname, item.href)} />
                ))}
              </div>
            </div>
          ))}
        </nav>
        <SidebarFooter />
      </aside>

      {/* ===================== Κεντρική στήλη ===================== */}
      <div className="flex min-h-screen flex-col lg:pl-[268px]">
        {/* Κινητή κεφαλίδα με κουμπί μενού */}
        <header className="sticky top-0 z-20 flex items-center gap-3 border-b border-slate-200 bg-white/95 px-4 py-3 backdrop-blur-sm lg:hidden">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            aria-label="Άνοιγμα μενού πλοήγησης"
            aria-expanded={drawerOpen}
            className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-ink-soft transition hover:bg-slate-50"
          >
            <Menu className="h-5 w-5" aria-hidden="true" />
          </button>
          <div className="flex min-w-0 items-center gap-2">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-nav-900 text-white">
              <Database className="h-4 w-4" aria-hidden="true" />
            </div>
            <div className="min-w-0 leading-tight">
              <p className="truncate text-sm font-bold text-ink">ENCOMM</p>
              <p className="truncate text-2xs text-ink-muted">Λογιστική Νοημοσύνη</p>
            </div>
          </div>
          <div className="ml-auto">
            <DemoStatusChip />
          </div>
        </header>

        {/* Επάνω γραμμή (desktop) */}
        <div className="hidden border-b border-slate-200 bg-white lg:block">
          <div className="flex min-h-14 items-center justify-between gap-4 px-8">
            <div className="min-w-0">
              <p className="truncate text-sm font-semibold text-ink">{activeLabel}</p>
              <p className="truncate text-2xs text-ink-faint">
                {today ?? " "} · Ευρώπη/Αθήνα
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <DemoStatusChip />
              <ApiStatusChip />
            </div>
          </div>
        </div>

        <main className="page-gutters flex-1 py-6 pb-16 sm:py-8">{children}</main>

        <footer className="border-t border-slate-200 bg-white px-4 py-3 text-2xs text-ink-faint sm:px-8">
          <div className="mx-auto flex w-full max-w-content flex-wrap items-center justify-between gap-2">
            <span>ENCOMM Accounting Intelligence — Έκδοση 0.1.0 · Περιβάλλον επίδειξης</span>
            <span title={SYNTHETIC_DATA_NOTICE}>{SYNTHETIC_DATA_NOTICE}</span>
          </div>
        </footer>
      </div>

      {/* ===================== Συρτάρι πλοήγησης (κινητό) ===================== */}
      {drawerOpen && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button
            type="button"
            aria-label="Κλείσιμο μενού"
            onClick={() => setDrawerOpen(false)}
            className="absolute inset-0 h-full w-full bg-slate-950/50"
          />
          <div className="absolute inset-y-0 left-0 flex w-[280px] max-w-[85vw] flex-col bg-nav-950 text-slate-300 shadow-drawer">
            <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
              <BrandHeader compact />
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Κλείσιμο μενού"
                className="rounded-lg p-1.5 text-slate-400 transition hover:bg-white/10 hover:text-white"
              >
                <X className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <nav
              className="scroll-thin flex-1 space-y-6 overflow-y-auto px-3 py-4"
              aria-label="Πλοήγηση κινητού"
            >
              {NAV_SECTIONS.map((section) => (
                <div key={section.title}>
                  <p className="px-3 pb-2 text-2xs font-semibold uppercase tracking-wider text-slate-500">
                    {section.title}
                  </p>
                  <div className="space-y-0.5">
                    {section.items.map((item) => (
                      <NavLink key={item.href} {...item} active={isActive(pathname, item.href)} />
                    ))}
                  </div>
                </div>
              ))}
            </nav>
            <SidebarFooter />
          </div>
        </div>
      )}
    </div>
  );
}

function isActive(pathname: string, href: string): boolean {
  if (href === "/") return pathname === "/";
  return pathname === href || pathname.startsWith(`${href}/`);
}

function BrandHeader({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`flex items-center gap-3 ${compact ? "" : "border-b border-white/10 px-5 py-5"}`}>
      <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-lg bg-brand-600 text-white">
        <Database className="h-5 w-5" aria-hidden="true" />
      </div>
      <div className="min-w-0 leading-tight">
        <p className="truncate text-sm font-bold tracking-tight text-white">ENCOMM</p>
        <p className="truncate text-2xs text-slate-400">Λογιστική Νοημοσύνη</p>
      </div>
    </div>
  );
}

function NavLink({
  href,
  label,
  icon: Icon,
  future,
  active,
}: {
  href: string;
  label: string;
  icon: LucideIcon;
  future?: boolean;
  active: boolean;
}) {
  return (
    <Link
      href={href}
      aria-current={active ? "page" : undefined}
      className={`group flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition ${
        active
          ? "bg-brand-600/15 text-white ring-1 ring-inset ring-brand-500/30"
          : "text-slate-400 hover:bg-white/5 hover:text-slate-100"
      }`}
    >
      <Icon
        className={`h-4 w-4 shrink-0 ${active ? "text-brand-300" : "text-slate-500 group-hover:text-slate-300"}`}
        aria-hidden="true"
      />
      <span className="min-w-0 flex-1 truncate">{label}</span>
      {future && (
        <span className="rounded-full bg-white/10 px-1.5 py-0.5 text-2xs font-medium text-slate-400">
          Μελλοντικό
        </span>
      )}
    </Link>
  );
}

function SidebarFooter() {
  return (
    <div className="border-t border-white/10 px-5 py-4">
      <div className="flex items-center gap-2 text-2xs text-slate-400">
        <span className="h-1.5 w-1.5 rounded-full bg-attention-600" aria-hidden="true" />
        Συνθετικά δεδομένα επίδειξης
      </div>
      <p className="mt-1.5 text-2xs text-slate-500">Έκδοση 0.1.0 · Εργαστηριακό</p>
    </div>
  );
}