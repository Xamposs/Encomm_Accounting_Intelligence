"use client";

import { useCallback, useEffect, useState } from "react";

import type { ApiHealthResponse } from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import { CheckCircle2, Loader2, ServerCrash, TriangleAlert } from "lucide-react";

/**
 * Συμπαγής ένδειξη κατάστασης API για την επάνω γραμμή:
 * πράσινη κουκκίδα «Εντάξει», κεχριμπαρένια για μερική διαθεσιμότητα,
 * κόκκινη όταν το API δεν είναι προσβάσιμο. Ανανέωση κάθε 30 δευτερόλεπτα.
 */
export default function ApiStatusChip() {
  const [state, setState] = useState<"checking" | "ok" | "degraded" | "down">("checking");
  const [detail, setDetail] = useState<string>("");

  const refresh = useCallback(async () => {
    setState("checking");
    const client = new EncommClient(API_BASE_URL);
    try {
      const health: ApiHealthResponse = await client.getApiHealth();
      const failing = Object.entries(health.checks).filter(
        ([, check]) => check.status !== "ok",
      );
      setDetail(
        failing
          .map(([name]) => name)
          .join(", "),
      );
      setState(health.status === "ok" ? "ok" : "degraded");
    } catch (error) {
      setDetail(error instanceof Error ? error.message : "μη προσβάσιμο");
      setState("down");
    }
  }, []);

  useEffect(() => {
    void refresh();
    const interval = window.setInterval(() => void refresh(), 30_000);
    return () => window.clearInterval(interval);
  }, [refresh]);

  const tones = {
    checking: "border-slate-200 bg-white text-ink-muted",
    ok: "border-emerald-200 bg-emerald-50 text-emerald-700",
    degraded: "border-attention-100 bg-attention-50 text-attention-700",
    down: "border-danger-100 bg-danger-50 text-danger-700",
  } as const;

  const labels = {
    checking: "API: έλεγχος…",
    ok: "API: εντάξει",
    degraded: "API: μερική διαθεσιμότητα",
    down: "API: εκτός σύνδεσης",
  } as const;

  const Icon =
    state === "ok" ? CheckCircle2 : state === "checking" ? Loader2 : state === "degraded" ? TriangleAlert : ServerCrash;

  return (
    <span
      title={detail ? `Πληροφορίες: ${detail}` : undefined}
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-2xs font-medium whitespace-nowrap ${tones[state]}`}
    >
      <Icon className={`h-3 w-3 ${state === "checking" ? "animate-spin" : ""}`} aria-hidden="true" />
      {labels[state]}
    </span>
  );
}