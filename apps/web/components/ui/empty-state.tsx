import type { ReactNode } from "react";

import type { LucideIcon } from "lucide-react";

/**
 * Στοχευμένη σύνθεση κενής κατάστασης (empty state).
 * Χρησιμοποιείται όταν ένας πόρος δεν έχει ακόμη δεδομένα —
 * ποτέ ψευδή χειριστήρια, μόνο εξήγηση + προαιρετική ενέργεια.
 */
export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
  className = "",
}: {
  icon: LucideIcon;
  title: string;
  description: ReactNode;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center rounded-card border border-dashed border-slate-300 bg-white px-6 py-12 text-center ${className}`}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-xl bg-slate-100">
        <Icon className="h-6 w-6 text-ink-faint" aria-hidden="true" />
      </div>
      <h3 className="mt-4 text-sm font-semibold text-ink">{title}</h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-ink-muted">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

/**
 * Σανή σφάλματος με επανάληψη προσπάθειας.
 */
export function ErrorState({
  title = "Δεν ήταν δυνατή η φόρτωση των δεδομένων.",
  message,
  onRetry,
  className = "",
}: {
  title?: string;
  message?: ReactNode;
  onRetry?: () => void;
  className?: string;
}) {
  return (
    <div
      role="alert"
      className={`flex flex-col items-center justify-center rounded-card border border-danger-100 bg-danger-50 px-6 py-12 text-center ${className}`}
    >
      <h3 className="text-sm font-semibold text-danger-700">{title}</h3>
      {message && (
        <p className="mt-1 max-w-md break-words text-xs leading-relaxed text-danger-700/80">
          {message}
        </p>
      )}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-4 inline-flex items-center gap-2 rounded-lg border border-danger-200 bg-white px-4 py-2 text-sm font-medium text-danger-700 transition hover:bg-danger-50"
        >
          Επανάληψη προσπάθειας
        </button>
      )}
    </div>
  );
}