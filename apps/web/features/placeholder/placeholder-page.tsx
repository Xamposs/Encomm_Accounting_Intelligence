import type { ReactNode } from "react";
import Link from "next/link";

import type { LucideIcon } from "lucide-react";
import { ArrowRight, Building2, Hourglass } from "lucide-react";

interface PlaceholderPageProps {
  title: string;
  description: string;
  icon: LucideIcon;
  /** Τι θα κάνει η ενότητα σε μελλοντική φάση (ειλικρινής περιγραφή). */
  scope: string[];
}

/**
 * Στοχευμένη σελίδα για ενότητες που ΔΕΝ είναι ενεργές στην τρέχουσα έκδοση:
 * εξηγεί τι θα προσφέρει η ενότητα, δηλώνει ρητά ότι δεν είναι ενεργή,
 * αποφεύγει ψευδή χειριστήρια και συνδέει πίσω σε υλοποιημένο τομέα.
 */
export default function PlaceholderPage({
  title,
  description,
  icon: Icon,
  scope,
}: PlaceholderPageProps) {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-ink sm:text-2xl">{title}</h1>
        <p className="mt-1 text-sm leading-relaxed text-ink-muted">{description}</p>
      </div>

      <div className="card p-6">
        <div className="flex flex-col items-center py-4 text-center">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-slate-100">
            <Icon className="h-7 w-7 text-ink-faint" aria-hidden="true" />
          </div>
          <span className="mt-4 inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-ink-muted">
            <Hourglass className="h-3.5 w-3.5" aria-hidden="true" />
            Δεν είναι ενεργό σε αυτή την έκδοση
          </span>
          <p className="mt-3 max-w-md text-sm leading-relaxed text-ink-soft">
            Η ενότητα «{title}» δεν έχει ενεργοποιηθεί ακόμη. Δεν είναι διαθέσιμα
            εργαλεία ή δεδομένα της — η ενεργοποίησή της έρχεται σε επόμενη φάση
            ανάπτυξης της πλατφόρμας.
          </p>
        </div>

        {scope.length > 0 && (
          <div className="mt-2 border-t border-slate-100 pt-5">
            <h2 className="text-xs font-semibold uppercase tracking-wide text-ink-muted">
              Τι θα περιλαμβάνει η ενότητα
            </h2>
            <ul className="mt-3 space-y-2">
              {scope.map((point) => (
                <li key={point} className="flex items-start gap-2.5 text-sm text-ink-soft">
                  <span
                    className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-brand-500"
                    aria-hidden="true"
                  />
                  {point}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <Link
          href="/"
          className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white shadow-card transition hover:bg-brand-700"
        >
          <ArrowRight className="h-4 w-4" aria-hidden="true" />
          Επιστροφή στο Κέντρο Λογιστικής Νοημοσύνης
        </Link>
        <Link
          href="/companies"
          className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-ink-soft transition hover:bg-slate-50"
        >
          <Building2 className="h-4 w-4" aria-hidden="true" />
          Επιχειρήσεις
        </Link>
      </div>
    </div>
  );
}