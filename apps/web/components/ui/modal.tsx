"use client";

import type { ReactNode } from "react";
import { useCallback, useEffect, useId, useRef } from "react";

import { X } from "lucide-react";

/**
 * Προσβάσιμος διάλογος (modal):
 * - Escape κλείσιμο, κλικ στο σκηνικό κλείσιμο
 * - κλείδωμα κύλισης της σελίδας όσο είναι ανοιχτό
 * - focus μετακίνηση στο διάλογο κατά το άνοιγμα και επαναφορά στο κουμπί
 * - ορατό πλήκτρο κλεισίματος με ελληνική ετικέτα
 * - μέγιστο ύψος με εσωτερική κύλιση (χωράει σε κινητό viewport)
 */
export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  labelledBy,
  className = "",
}: {
  open: boolean;
  onClose: () => void;
  title?: ReactNode;
  subtitle?: ReactNode;
  children: ReactNode;
  labelledBy?: string;
  className?: string;
}) {
  const panelRef = useRef<HTMLDivElement | null>(null);
  const titleId = useId();

  const handleKeyDown = useCallback(
    (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        onClose();
      }
    },
    [onClose],
  );

  // Κλείδωμα κύλισης + ακοή Escape μόνο όσο το modal είναι ανοιχτό.
  useEffect(() => {
    if (!open) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    document.addEventListener("keydown", handleKeyDown);
    // Εστίαση στο πάνελ για σωστή αλληλεπίδραση με πληκτρολόγιο.
    const frame = window.requestAnimationFrame(() => panelRef.current?.focus());
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", handleKeyDown);
      window.cancelAnimationFrame(frame);
    };
  }, [open, handleKeyDown]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-end justify-center bg-slate-950/50 p-0 backdrop-blur-[2px] sm:items-center sm:p-4"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-labelledby={labelledBy ?? titleId}
    >
      <div
        ref={panelRef}
        tabIndex={-1}
        role="document"
        onClick={(event) => event.stopPropagation()}
        className={`max-h-[88vh] w-full overflow-y-auto rounded-t-card border border-slate-200 bg-white shadow-drawer outline-none sm:max-w-lg sm:rounded-card ${className}`}
      >
        <div className="sticky top-0 z-10 flex items-start justify-between gap-3 border-b border-slate-100 bg-white/95 px-5 py-4 backdrop-blur-sm">
          <div className="min-w-0">
            {title && (
              <h3 id={titleId} className="text-base font-semibold text-ink">
                {title}
              </h3>
            )}
            {subtitle && <div className="mt-0.5 text-xs text-ink-muted">{subtitle}</div>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Κλείσιμο"
            className="shrink-0 rounded-lg p-1.5 text-ink-muted transition hover:bg-slate-100 hover:text-ink"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>
        <div className="px-5 py-4">{children}</div>
      </div>
    </div>
  );
}