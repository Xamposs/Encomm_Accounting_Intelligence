/** Απλά σκελετικά (skeleton) φορτικές καταστάσεις αντί για κενές σελίδες. */

export function Skeleton({ className = "" }: { className?: string }) {
  return (
    <div
      aria-hidden="true"
      className={`animate-pulse rounded-md bg-slate-200/70 ${className}`}
    />
  );
}

/** Σκελετός πίνακα: επικεφαλίδες + γραμμές. */
export function TableSkeleton({
  rows = 5,
  columns = 5,
  className = "",
}: {
  rows?: number;
  columns?: number;
  className?: string;
}) {
  return (
    <div
      className={`card overflow-hidden ${className}`}
      role="status"
      aria-label="Φόρτωση δεδομένων"
    >
      <div className="space-y-3 p-5">
        <Skeleton className="h-4 w-40" />
        <div className="space-y-2">
          {Array.from({ length: rows }).map((_, row) => (
            <div key={row} className="flex gap-4">
              {Array.from({ length: columns }).map((_, col) => (
                <Skeleton
                  key={col}
                  className={`h-4 ${col === 0 ? "w-1/4" : "flex-1"}`}
                />
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

/** Σκελετός grid μετρικών καρτών. */
export function MetricGridSkeleton({ count = 4 }: { count?: number }) {
  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="card p-4">
          <div className="flex items-center justify-between gap-3">
            <Skeleton className="h-9 w-9 rounded-lg" />
            <div className="flex-1 text-right">
              <Skeleton className="ml-auto h-3 w-24" />
              <Skeleton className="ml-auto mt-2 h-6 w-16" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}

/** Σκελετός λίστας καρτών (ευρήματα κ.λπ.). */
export function ListSkeleton({ count = 4, className = "" }: { count?: number; className?: string }) {
  return (
    <div className={`space-y-4 ${className}`} role="status" aria-label="Φόρτωση δεδομένων">
      {Array.from({ length: count }).map((_, index) => (
        <div key={index} className="card p-5">
          <div className="flex flex-wrap items-center gap-2">
            <Skeleton className="h-5 w-20 rounded-full" />
            <Skeleton className="h-5 w-16 rounded-full" />
            <Skeleton className="h-3 w-32" />
          </div>
          <Skeleton className="mt-4 h-4 w-3/4" />
          <Skeleton className="mt-2 h-4 w-full" />
          <div className="mt-4 flex gap-2">
            <Skeleton className="h-7 w-28 rounded-lg" />
            <Skeleton className="h-7 w-24 rounded-lg" />
          </div>
        </div>
      ))}
    </div>
  );
}