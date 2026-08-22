import type {
  CompanyStatusValue,
  FindingSeverityValue,
  FindingStatusValue,
  ReconciliationStatusValue,
  RiskLevelValue,
} from "@encomm/sdk";

/* ---------------------------------------------------------------------------
 * Ελληνικές ετικέτες και μορφοποίηση εμφάνισης.
 * Οι αγγλικές τιμές του API δεν εμφανίζονται ποτέ ως έχουν.
 * ------------------------------------------------------------------------- */

export const RISK_LABELS: Record<RiskLevelValue, string> = {
  healthy: "Υγιής",
  attention: "Προσοχή",
  high: "Υψηλός",
  critical: "Κρίσιμος",
};

export const RISK_TONES: Record<RiskLevelValue, string> = {
  healthy: "bg-emerald-50 text-emerald-700 border-emerald-200",
  attention: "bg-attention-50 text-attention-700 border-attention-100",
  high: "bg-orange-50 text-orange-700 border-orange-200",
  critical: "bg-danger-50 text-danger-700 border-danger-100",
};

/** Σειρά εμφάνισης/σύγκρισης επιπέδων κινδύνου. */
export const RISK_ORDER: RiskLevelValue[] = ["healthy", "attention", "high", "critical"];

export const COMPANY_STATUS_LABELS: Record<CompanyStatusValue, string> = {
  active: "Ενεργή",
  inactive: "Ανενεργή",
};

export const COMPANY_STATUS_TONES: Record<CompanyStatusValue, string> = {
  active: "bg-emerald-50 text-emerald-700 border-emerald-200",
  inactive: "bg-slate-100 text-slate-500 border-slate-300",
};

export const FINDING_SEVERITY_LABELS: Record<FindingSeverityValue, string> = {
  critical: "Κρίσιμη",
  high: "Υψηλή",
  medium: "Μέτρια",
  low: "Χαμηλή",
};

export const FINDING_SEVERITY_TONES: Record<FindingSeverityValue, string> = {
  critical: "bg-danger-50 text-danger-700 border-danger-100",
  high: "bg-orange-50 text-orange-700 border-orange-200",
  medium: "bg-attention-50 text-attention-700 border-attention-100",
  low: "bg-slate-100 text-slate-600 border-slate-300",
};

export const FINDING_STATUS_LABELS: Record<FindingStatusValue, string> = {
  open: "Ανοιχτό",
  reviewed: "Υπό έλεγχο",
  resolved: "Επιλύθηκε",
};

export const FINDING_STATUS_TONES: Record<FindingStatusValue, string> = {
  open: "bg-danger-50 text-danger-700 border-danger-100",
  reviewed: "bg-attention-50 text-attention-700 border-attention-100",
  resolved: "bg-emerald-50 text-emerald-700 border-emerald-200",
};

export const RECON_STATUS_LABELS: Record<ReconciliationStatusValue, string> = {
  matched: "Αντιστοιχία",
  missing_in_mydata: "Λείπει από το myDATA",
  missing_in_erp: "Λείπει από το ERP",
  amount_mismatch: "Απόκλιση ποσού",
  vat_mismatch: "Απόκλιση ΦΠΑ",
  classification_mismatch: "Απόκλιση ταξινόμησης",
  duplicate_suspected: "Υποψία διπλοεγγραφής",
  manual_review: "Χειροκίνητος έλεγχος",
};

export const RECON_STATUS_TONES: Record<ReconciliationStatusValue, string> = {
  matched: "bg-emerald-50 text-emerald-700 border-emerald-200",
  missing_in_mydata: "bg-attention-50 text-attention-700 border-attention-100",
  missing_in_erp: "bg-attention-50 text-attention-700 border-attention-100",
  amount_mismatch: "bg-danger-50 text-danger-700 border-danger-100",
  vat_mismatch: "bg-danger-50 text-danger-700 border-danger-100",
  classification_mismatch: "bg-orange-50 text-orange-700 border-orange-200",
  duplicate_suspected: "bg-violet-50 text-violet-700 border-violet-200",
  manual_review: "bg-slate-100 text-slate-600 border-slate-300",
};

export const RUN_STATUS_LABELS: Record<string, string> = {
  running: "Σε εξέλιξη",
  completed: "Ολοκληρώθηκε",
  failed: "Απέτυχε",
};

export const RUN_STATUS_TONES: Record<string, string> = {
  running: "bg-sky-50 text-sky-700 border-sky-200",
  completed: "bg-emerald-50 text-emerald-700 border-emerald-200",
  failed: "bg-danger-50 text-danger-700 border-danger-100",
};

/** Ονόματα κανόνων αντιπαραβολής σε ελληνικά, για χρήση στα ευρήματα. */
export const RULE_LABELS: Record<string, string> = {
  "RECON-001": "Αντιπαραβολή παραστατικών",
  "RECON-002": "Έλλειψη εγγραφής",
  "RECON-003": "Απόκλιση ποσού",
  "VAT-002": "Απόκλιση ΦΠΑ",
  "CLASS-001": "Απόκλιση ταξινόμησης",
  "DUP-001": "Υποψία διπλοεγγραφής",
};

/** Απλή ετικέτα τύπου κανόνα χωρίς να εμφανίζεται raw enum. */
export function ruleLabel(ruleCode: string): string {
  return RULE_LABELS[ruleCode] ?? `Κανόνας ${ruleCode}`;
}

/* ---------------------------------------------------------------------------
 * Μορφοποίηση (el-GR, Europe/Athens, EUR).
 * ------------------------------------------------------------------------- */

const eurFormatter = new Intl.NumberFormat("el-GR", {
  style: "currency",
  currency: "EUR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

const intFormatter = new Intl.NumberFormat("el-GR", { maximumFractionDigits: 0 });

const dateTimeFormatter = new Intl.DateTimeFormat("el-GR", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  hour: "2-digit",
  minute: "2-digit",
  timeZone: "Europe/Athens",
});

const dateFormatter = new Intl.DateTimeFormat("el-GR", {
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
  timeZone: "Europe/Athens",
});

const longDateFormatter = new Intl.DateTimeFormat("el-GR", {
  weekday: "long",
  day: "numeric",
  month: "long",
  year: "numeric",
  timeZone: "Europe/Athens",
});

export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "—";
  const numeric = typeof value === "number" ? value : Number(value);
  if (Number.isNaN(numeric)) return "—";
  return eurFormatter.format(numeric);
}

export function formatInt(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return intFormatter.format(value);
}

export function formatDate(
  isoUtc: string | null | undefined,
  withTime = true,
): string {
  if (!isoUtc) return "—";
  const date = new Date(isoUtc);
  if (Number.isNaN(date.getTime())) return "—";
  return (withTime ? dateTimeFormatter : dateFormatter).format(date);
}

/** Σημερινή ημερομηνία σε μορφή π.χ. «Σάββατο 22 Αυγούστου 2026» (Αθήνα). */
export function formatTodayLong(): string {
  return longDateFormatter.format(new Date());
}

/** Συντομευμένο UUID για εμφάνιση: 8 πρώτα + 4 τελευταία. */
export function shortId(id: string | null | undefined): string {
  if (!id) return "—";
  return `${id.slice(0, 8)}…${id.slice(-4)}`;
}

/** Ποσοστό από δεκαδικό 0..1 (βεβαιότητα). */
export function formatPercent(value: number | null | undefined): string {
  if (value === null || value === undefined) return "—";
  return `${Math.round(Number(value) * 100)}%`;
}