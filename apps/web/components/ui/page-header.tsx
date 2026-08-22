import type { ReactNode } from "react";

import { Card } from "@/components/ui/card";
import type { LucideIcon } from "lucide-react";

/**
 * Κεφαλίδα σελίδας: τίτλος + περιγραφή + προαιρετικές ενέργειες (δεξιά).
 * Χρησιμοποιείται σε κάθε βασική οθόνη για σταθερή ιεραρχία.
 */
export function PageHeader({
  title,
  description,
  actions,
  badge,
  className = "",
}: {
  title: string;
  description?: ReactNode;
  actions?: ReactNode;
  badge?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`flex flex-wrap items-start justify-between gap-4 ${className}`}>
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-xl font-bold tracking-tight text-ink sm:text-2xl">{title}</h1>
          {badge}
        </div>
        {description && (
          <p className="mt-1 max-w-2xl text-sm leading-relaxed text-ink-muted">{description}</p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

/** Κάρτα μετρικής (KPI) με εικονίδιο, τιμή και υποσημείωση. */
export function MetricCard({
  label,
  value,
  hint,
  icon: Icon,
  accent = "text-ink",
  iconTone = "bg-brand-50 text-brand-700",
}: {
  label: string;
  value: string;
  hint?: ReactNode;
  icon: LucideIcon;
  accent?: string;
  iconTone?: string;
}) {
  return (
    <Card className="p-4">
      <div className="flex items-center justify-between gap-3">
        <div className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-lg ${iconTone}`}>
          <Icon className="h-4 w-4" aria-hidden="true" />
        </div>
        <div className="min-w-0 text-right">
          <p className="truncate text-xs font-medium text-ink-muted">{label}</p>
          <p className={`text-xl font-bold tabular-nums tracking-tight ${accent}`}>{value}</p>
        </div>
      </div>
      {hint && <p className="mt-2 text-xs leading-relaxed text-ink-faint">{hint}</p>}
    </Card>
  );
}