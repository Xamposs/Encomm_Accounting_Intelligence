import type { ReactNode, SelectHTMLAttributes } from "react";

import { Search } from "lucide-react";

/** Συνεπής είσοδος αναζήτησης για τα toolbars των σελίδων. */
export function SearchInput({
  value,
  onChange,
  placeholder,
  label,
  className = "",
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder: string;
  label: string;
  className?: string;
}) {
  return (
    <div className={`relative min-w-0 ${className}`}>
      <Search
        className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-faint"
        aria-hidden="true"
      />
      <input
        type="search"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        placeholder={placeholder}
        aria-label={label}
        autoComplete="off"
        className="w-full rounded-lg border border-slate-300 bg-white py-2 pl-9 pr-3 text-sm text-ink placeholder:text-ink-faint focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
      />
    </div>
  );
}

interface FilterSelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string;
  children: ReactNode;
}

/** Συνεπές select φίλτρου με ελληνική ετικέτα (aria-label). */
export function FilterSelect({ label, children, className = "", ...rest }: FilterSelectProps) {
  return (
    <select
      aria-label={label}
      className={`rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-ink-soft transition focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20 ${className ?? ""}`}
      {...rest}
    >
      {children}
    </select>
  );
}

/** Περιτύλιγμα toolbar φίλτρων: συμπαγές και responsive. */
export function Toolbar({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <div className={`flex flex-wrap items-center gap-2.5 ${className}`}>
      {children}
    </div>
  );
}