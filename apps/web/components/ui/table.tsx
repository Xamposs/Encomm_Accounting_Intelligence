import type { ReactNode, TdHTMLAttributes, ThHTMLAttributes } from "react";

/**
 * Περιτύλιγμα πίνακα: οριζόντια κύλιση μέσα στο δικό του container,
 * κολλητή επικεφαλίδα με ζώνη φόντου, προαιρετική γραμμή τίτλου.
 * Στα στενά viewports ο πίνακας κυλάει εντός του πλαισίου — η σελίδα δεν
 * ξεχειλίζει ποτέ οριζόντια.
 */
export function TableContainer({
  children,
  title,
  subtitle,
  className = "",
}: {
  children: ReactNode;
  title?: ReactNode;
  subtitle?: ReactNode;
  className?: string;
}) {
  return (
    <div className={`card overflow-hidden ${className}`}>
      {(title || subtitle) && (
        <div className="border-b border-slate-100 px-4 py-3">
          {title && <p className="text-sm font-semibold text-ink">{title}</p>}
          {subtitle && <p className="mt-0.5 text-xs text-ink-muted">{subtitle}</p>}
        </div>
      )}
      <div className="scroll-thin overflow-x-auto">
        <table className="min-w-full divide-y divide-slate-200 text-sm">{children}</table>
      </div>
    </div>
  );
}

export function THead({ children }: { children: ReactNode }) {
  return (
    <thead className="sticky top-0 z-10 bg-slate-50">
      <tr>{children}</tr>
    </thead>
  );
}

export function Th({ children, className = "", ...rest }: ThHTMLAttributes<HTMLTableCellElement>) {
  return (
    <th
      scope="col"
      className={`whitespace-nowrap px-4 py-3 text-left text-2xs font-semibold uppercase tracking-wide text-ink-muted ${className}`}
      {...rest}
    >
      {children}
    </th>
  );
}

export function Td({ children, className = "", ...rest }: TdHTMLAttributes<HTMLTableCellElement>) {
  return (
    <td className={`px-4 py-3 align-middle ${className}`} {...rest}>
      {children}
    </td>
  );
}