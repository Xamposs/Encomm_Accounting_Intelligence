import type { ReactNode } from "react";

import type {
  CompanyStatusValue,
  FindingSeverityValue,
  FindingStatusValue,
  ReconciliationStatusValue,
  RiskLevelValue,
} from "@encomm/sdk";
import {
  COMPANY_STATUS_LABELS,
  COMPANY_STATUS_TONES,
  FINDING_SEVERITY_LABELS,
  FINDING_SEVERITY_TONES,
  FINDING_STATUS_LABELS,
  FINDING_STATUS_TONES,
  RECON_STATUS_LABELS,
  RECON_STATUS_TONES,
  RISK_LABELS,
  RISK_TONES,
  RUN_STATUS_LABELS,
  RUN_STATUS_TONES,
} from "@/lib/format";

/** Γενικό σήμα κατάστασης: πάντα με ελληνική ετικέτα και χρώμα + κείμενο. */
export function Badge({
  tone,
  children,
  className = "",
}: {
  tone: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium ${tone} ${className}`}
    >
      {children}
    </span>
  );
}

export function RiskBadge({
  level,
  score,
  className = "",
}: {
  level: RiskLevelValue;
  score?: number | null;
  className?: string;
}) {
  return (
    <Badge tone={RISK_TONES[level]} className={className}>
      {RISK_LABELS[level]}
      {score !== undefined && score !== null && (
        <span className="font-semibold tabular-nums opacity-80">{score}/100</span>
      )}
    </Badge>
  );
}

export function CompanyStatusBadge({
  status,
  className = "",
}: {
  status: CompanyStatusValue;
  className?: string;
}) {
  return <Badge tone={COMPANY_STATUS_TONES[status]} className={className}>{COMPANY_STATUS_LABELS[status]}</Badge>;
}

export function SeverityBadge({
  severity,
  className = "",
}: {
  severity: FindingSeverityValue;
  className?: string;
}) {
  return <Badge tone={FINDING_SEVERITY_TONES[severity]} className={className}>{FINDING_SEVERITY_LABELS[severity]}</Badge>;
}

export function FindingStatusBadge({
  status,
  className = "",
}: {
  status: FindingStatusValue;
  className?: string;
}) {
  return <Badge tone={FINDING_STATUS_TONES[status]} className={className}>{FINDING_STATUS_LABELS[status]}</Badge>;
}

export function ReconStatusBadge({
  status,
  className = "",
}: {
  status: ReconciliationStatusValue;
  className?: string;
}) {
  return <Badge tone={RECON_STATUS_TONES[status]} className={className}>{RECON_STATUS_LABELS[status]}</Badge>;
}

export function RunStatusBadge({
  status,
  className = "",
}: {
  status: string;
  className?: string;
}) {
  return <Badge tone={RUN_STATUS_TONES[status] ?? "bg-slate-100 text-slate-600 border-slate-300"} className={className}>{RUN_STATUS_LABELS[status] ?? status}</Badge>;
}

/** Μικρή ανοιχτόχρωμη «σφραγίδα» (π.χ. κωδικός κανόνα, ERP id). */
export function Chip({ children, className = "" }: { children: ReactNode; className?: string }) {
  return (
    <span
      className={`inline-flex items-center rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 font-mono text-2xs text-ink-muted ${className}`}
    >
      {children}
    </span>
  );
}