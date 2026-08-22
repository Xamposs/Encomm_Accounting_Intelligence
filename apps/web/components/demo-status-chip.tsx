import { SYNTHETIC_DATA_NOTICE } from "@/lib/constants";
import { FlaskConical } from "lucide-react";

/**
 * Συμπαγής ένδειξη «Λειτουργία επίδειξης» για την επάνω γραμμή:
 * σαφής, μικρή, με την πλήρη προειδοποίηση διαθέσιμη ως tooltip και
 * προσβάσιμη περιγραφή (sr-only).
 */
export function DemoStatusChip() {
  return (
    <span
      title={SYNTHETIC_DATA_NOTICE}
      aria-label={SYNTHETIC_DATA_NOTICE}
      className="inline-flex items-center gap-1.5 rounded-full border border-attention-100 bg-attention-50 px-2.5 py-1 text-2xs font-medium text-attention-700 whitespace-nowrap"
    >
      <FlaskConical className="h-3 w-3 shrink-0" aria-hidden="true" />
      Λειτουργία επίδειξης
    </span>
  );
}