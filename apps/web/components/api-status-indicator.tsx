"use client";

import { useCallback, useEffect, useState } from "react";

import type { ApiHealthResponse } from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import { CheckCircle2, Loader2, Server, ServerOff, TriangleAlert } from "lucide-react";

const SERVICE_LABELS: Record<string, string> = {
  api: "API",
  postgresql: "PostgreSQL",
  redis: "Redis",
};

type IndicatorState =
  | { kind: "checking" }
  | { kind: "ok"; health: ApiHealthResponse }
  | { kind: "degraded"; health: ApiHealthResponse }
  | { kind: "unreachable"; reason: string };

function serviceStatusText(status: string): string {
  return status === "ok" ? "Εντάξει" : "Μη διαθέσιμο";
}

/**
 * Ένδειξη κατάστασης του backend: καλεί το /api/v1/health κάθε 30 δευτερόλεπτα.
 * Όλα τα ορατά κείμενα είναι ελληνικά.
 */
export default function ApiStatusIndicator() {
  const [state, setState] = useState<IndicatorState>({ kind: "checking" });

  const refresh = useCallback(async () => {
    setState({ kind: "checking" });
    const client = new EncommClient(API_BASE_URL);
    try {
      const health = await client.getApiHealth();
      setState({
        kind: health.status === "ok" ? "ok" : "degraded",
        health,
      });
    } catch (error) {
      setState({
        kind: "unreachable",
        reason: error instanceof Error ? error.message : "άγνωστο σφάλμα",
      });
    }
  }, []);

  useEffect(() => {
    void refresh();
    const interval = window.setInterval(() => void refresh(), 30_000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  if (state.kind === "checking") {
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs text-slate-600">
        <Loader2 className="h-3.5 w-3.5 animate-spin" aria-hidden="true" />
        Έλεγχος σύνδεσης με τον διακομιστή…
      </span>
    );
  }

  if (state.kind === "unreachable") {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-red-200 bg-red-50 px-3 py-1.5 text-xs text-red-700"
        title={state.reason}
      >
        <ServerOff className="h-3.5 w-3.5" aria-hidden="true" />
        Ο διακομιστής API δεν είναι προσβάσιμος
      </span>
    );
  }

  const { health } = state;
  const failing = Object.entries(health.checks).filter(
    ([, check]) => check.status !== "ok",
  );

  if (state.kind === "degraded") {
    return (
      <span
        className="inline-flex items-center gap-2 rounded-full border border-amber-200 bg-amber-50 px-3 py-1.5 text-xs text-amber-800"
        title={failing
          .map(([name, check]) => `${SERVICE_LABELS[name] ?? name}: ${serviceStatusText(check.status)}`)
          .join(" · ")}
      >
        <TriangleAlert className="h-3.5 w-3.5" aria-hidden="true" />
        Μερική διαθεσιμότητα υπηρεσιών
        <span className="hidden lg:inline text-amber-700">
          · {failing.map(([name, check]) => `${SERVICE_LABELS[name] ?? name}: ${serviceStatusText(check.status)}`).join(" · ")}
        </span>
      </span>
    );
  }

  return (
    <span className="inline-flex items-center gap-2 rounded-full border border-emerald-200 bg-emerald-50 px-3 py-1.5 text-xs text-emerald-700">
      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
      <Server className="h-3.5 w-3.5" aria-hidden="true" />
      Διακομιστής API: Εντάξει
      <span className="hidden lg:inline text-emerald-600">
        · PostgreSQL: Εντάξει · Redis: Εντάξει
      </span>
    </span>
  );
}