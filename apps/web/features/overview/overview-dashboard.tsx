"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";

import type {
  CompanyListItem,
  FindingItem,
  FindingSeverityValue,
  RiskLevelValue,
} from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import {
  FINDING_SEVERITY_LABELS,
  FINDING_SEVERITY_TONES,
  RISK_LABELS,
  RISK_TONES,
  RISK_ORDER,
  RULE_LABELS,
  formatDate,
  ruleLabel,
} from "@/lib/format";
import {
  AlertTriangle,
  Building2,
  CheckCircle2,
  FileSearch,
  Inbox,
  Scale,
} from "lucide-react";

import { EmptyState, ErrorState } from "@/components/ui/empty-state";
import { MetricCard, PageHeader } from "@/components/ui/page-header";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Chip, SeverityBadge } from "@/components/ui/badge";
import { ListSkeleton, MetricGridSkeleton } from "@/components/ui/skeleton";

const SEVERITY_ORDER: FindingSeverityValue[] = ["critical", "high", "medium", "low"];
const RULE_CODES = ["RECON-001", "RECON-002", "RECON-003", "VAT-002", "CLASS-001", "DUP-001"];

interface OverviewData {
  companies: CompanyListItem[];
  openFindingsTotal: number;
  findingsBySeverity: Record<string, number>;
  findingsByRule: Record<string, number>;
  recentFindings: FindingItem[];
}

function countBy<T>(items: T[], key: (item: T) => string): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const item of items) {
    const k = key(item);
    counts[k] = (counts[k] ?? 0) + 1;
  }
  return counts;
}

export default function OverviewDashboard() {
  const client = useRef(new EncommClient(API_BASE_URL)).current;

  const [data, setData] = useState<OverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [companies, openFindings, recent] = await Promise.all([
        client.listCompanies({ limit: 500, sort: "legal_name", order: "asc" }),
        client.listFindings({ status: "open", limit: 1 }),
        client.listFindings({ limit: 6, sort: "detected_at", order: "desc" }),
      ]);

      const [bySeverity, byRule] = await Promise.all([
        Promise.all(
          SEVERITY_ORDER.map(async (severity) => {
            const res = await client.listFindings({ severity, limit: 1 });
            return [severity, res.total] as const;
          }),
        ),
        Promise.all(
          RULE_CODES.map(async (code) => {
            const res = await client.listFindings({ rule_code: code, limit: 1 });
            return [code, res.total] as const;
          }),
        ),
      ]);

      setData({
        companies: companies.items,
        openFindingsTotal: openFindings.total,
        findingsBySeverity: Object.fromEntries(bySeverity),
        findingsByRule: Object.fromEntries(byRule),
        recentFindings: recent.items,
      });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Άγνωστο σφάλμα επικοινωνίας");
    } finally {
      setLoading(false);
    }
  }, [client]);

  useEffect(() => {
    void load();
  }, [load, attempt]);

  const retry = () => setAttempt((n) => n + 1);

  // Πρέπει να δηλώνεται πριν από οποιοδήποτε conditional return (κανόνες hooks).
  const companyNameById = useMemo(
    () => new Map((data?.companies ?? []).map((c) => [c.id, c.legal_name])),
    [data],
  );

  if (loading) {
    return (
      <div className="space-y-6">
        <MetricGridSkeleton count={4} />
        <ListSkeleton count={3} />
      </div>
    );
  }

  if (error || data === null) {
    return (
      <ErrorState
        message={error ?? "Δεν υπάρχουν δεδομένα."}
        onRetry={retry}
        className="mt-6"
      />
    );
  }

  const riskCounts = countBy(data.companies, (c) => c.risk_level) as Record<RiskLevelValue, number>;
  const totalCompanies = data.companies.length;
  const riskyCount = data.companies.filter(
    (c) => c.risk_level === "high" || c.risk_level === "critical",
  ).length;
  const attentionCompanies = data.companies.filter((c) => c.risk_level === "attention").length;
  const activeCompanies = data.companies.filter((c) => c.status === "active").length;
  const inactiveCompanies = totalCompanies - activeCompanies;
  const severityTotal = Object.values(data.findingsBySeverity).reduce((a, b) => a + b, 0) || 1;
  const ruleTotal = Object.values(data.findingsByRule).reduce((a, b) => a + b, 0) || 1;
  const latestUpdate = data.companies.reduce(
    (max, c) => (c.updated_at > max ? c.updated_at : max),
    "",
  );

  return (
    <div className="space-y-6">
      <PageHeader
        title="Κέντρο Λογιστικής Νοημοσύνης"
        description={
          <>
            Επισκόπηση του χαρτοφυλακίου πελατών του λογιστικού γραφείου — ζωντανά
            δεδομένα από την αντιπαραβολή ERP ↔ myDATA.
            {latestUpdate && (
              <span className="mt-1 block text-xs text-ink-faint">
                Τελευταία ενημέρωση χαρτοφυλακίου: {formatDate(latestUpdate, false)}
              </span>
            )}
          </>
        }
        actions={
          <>
            <Link
              href="/companies"
              className="inline-flex items-center gap-2 rounded-lg border border-slate-300 bg-white px-3.5 py-2 text-sm font-medium text-ink-soft transition hover:bg-slate-50"
            >
              <Building2 className="h-4 w-4" aria-hidden="true" />
              Επιχειρήσεις
            </Link>
            <Link
              href="/findings"
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-3.5 py-2 text-sm font-medium text-white shadow-card transition hover:bg-brand-700"
            >
              <AlertTriangle className="h-4 w-4" aria-hidden="true" />
              Ευρήματα
            </Link>
          </>
        }
      />

      {/* KPI κάρτες */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Σύνολο επιχειρήσεων"
          value={String(totalCompanies)}
          hint={`ενεργές: ${activeCompanies} · ανενεργές: ${inactiveCompanies}`}
          icon={Building2}
        />
        <MetricCard
          label="Υψηλός & κρίσιμος κίνδυνος"
          value={String(riskyCount)}
          hint={`σε σύνολο ${totalCompanies} επιχειρήσεων`}
          icon={AlertTriangle}
          accent="text-danger-600"
          iconTone="bg-danger-50 text-danger-600"
        />
        <MetricCard
          label="Ανοιχτά ευρήματα"
          value={data.openFindingsTotal.toLocaleString("el-GR")}
          hint={`${attentionCompanies} επιχειρήσεις με προσοχή`}
          icon={Inbox}
          accent="text-attention-600"
          iconTone="bg-attention-50 text-attention-600"
        />
        <MetricCard
          label="Ευρήματα υψηλής σοβαρότητας"
          value={(data.findingsBySeverity.high ?? 0).toLocaleString("el-GR")}
          hint="από το σύνολο των ανοιχτών"
          icon={FileSearch}
          accent="text-brand-600"
          iconTone="bg-brand-50 text-brand-600"
        />
      </div>

      {/* Κατανομές */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Κατανομή δείκτη προσοχής</CardTitle>
              <CardDescription>
                Επίπεδο προσοχής ανά επιχείρηση — βάσει των τρεχόντων ευρημάτων.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="flex h-3 w-full overflow-hidden rounded-full bg-slate-100">
              {RISK_ORDER.map((level) => {
                const count = riskCounts[level] ?? 0;
                if (count === 0) return null;
                return (
                  <div
                    key={level}
                    className={`h-full ${RISK_TONES[level].split(" ")[0]}`}
                    style={{ width: `${(count / Math.max(1, data.companies.length)) * 100}%` }}
                    title={`${RISK_LABELS[level]}: ${count}`}
                  />
                );
              })}
            </div>
            <ul className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
              {RISK_ORDER.map((level) => {
                const count = riskCounts[level] ?? 0;
                return (
                  <li
                    key={level}
                    className="flex items-center gap-2 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2"
                  >
                    <span className={`h-2.5 w-2.5 rounded-full ${RISK_TONES[level].split(" ")[0]}`} aria-hidden="true" />
                    <span className="flex-1 text-xs text-ink-muted">{RISK_LABELS[level]}</span>
                    <span className="text-sm font-semibold tabular-nums text-ink">{count}</span>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Ευρήματα ανά σοβαρότητα</CardTitle>
              <CardDescription>Ανοιχτά ευρήματα του χαρτοφυλακίου.</CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <ul className="space-y-3">
              {SEVERITY_ORDER.map((severity) => {
                const count = data.findingsBySeverity[severity] ?? 0;
                return (
                  <li key={severity}>
                    <div className="flex items-center justify-between gap-2 text-sm">
                      <span className="flex items-center gap-2 text-ink-soft">
                        <SeverityBadge severity={severity} />
                      </span>
                      <span className="font-semibold tabular-nums text-ink">{count}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full ${FINDING_SEVERITY_TONES[severity].split(" ")[0]}`}
                        style={{ width: `${(count / severityTotal) * 100}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>
      </div>

      {/* Πρόσφατα ευρήματα + κανόνες */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <div>
              <CardTitle>Πρόσφατα ευρήματα με τεκμηρίωση</CardTitle>
              <CardDescription>
                Τα πιο πρόσφατα ευρήματα που εντοπίστηκαν στην τελευταία αντιπαραβολή.
              </CardDescription>
            </div>
            <Link
              href="/findings"
              className="inline-flex items-center gap-1 text-xs font-medium text-brand-700 transition hover:text-brand-800"
            >
              Όλα τα ευρήματα <span aria-hidden="true">→</span>
            </Link>
          </CardHeader>
          <CardContent>
            {data.recentFindings.length === 0 ? (
              <EmptyState
                icon={CheckCircle2}
                title="Κανένα εύρημα"
                description="Δεν υπάρχουν ακόμα ευρήματα — εκτελέστε αντιπαραβολή ERP ↔ myDATA."
              />
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.recentFindings.map((finding) => (
                  <li key={finding.id} className="flex items-start gap-3 py-3 first:pt-0 last:pb-0">
                    <SeverityBadge severity={finding.severity} className="mt-0.5 shrink-0" />
                    <div className="min-w-0 flex-1">
                      <p className="text-sm font-medium text-ink">{finding.title}</p>
                      <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-ink-muted">
                        {finding.description}
                      </p>
                      <div className="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 text-2xs text-ink-faint">
                        <span>{ruleLabel(finding.rule_code)} · v{finding.rule_version}</span>
                        <span>
                          {companyNameById.get(finding.company_id) ?? "Επιχείρηση"}{" "}
                          · {formatDate(finding.detected_at, false)}
                        </span>
                        {finding.evidence &&
                          Boolean(
                            finding.evidence.invoice_id || finding.evidence.mydata_record_id,
                          ) && (
                            <span className="inline-flex items-center gap-1 text-emerald-600">
                              <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
                              Με τεκμηρίωση
                            </span>
                          )}
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div>
              <CardTitle>Ευρήματα ανά κανόνα</CardTitle>
              <CardDescription>
                Κατανομή των ευρημάτων αντιπαραβολής ERP ↔ myDATA.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <ul className="space-y-3">
              {RULE_CODES.map((code) => {
                const count = data.findingsByRule[code] ?? 0;
                return (
                  <li key={code}>
                    <div className="flex items-center justify-between gap-2 text-sm">
                      <span className="text-ink-soft">{RULE_LABELS[code] ?? code}</span>
                      <span className="font-semibold tabular-nums text-ink">{count}</span>
                    </div>
                    <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full bg-brand-500"
                        style={{ width: `${(count / ruleTotal) * 100}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
            <p className="mt-4 flex items-start gap-1.5 text-xs leading-relaxed text-ink-faint">
              <Scale className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              Τα πλήθη προκύπτουν από τα ανοιχτά ευρήματα των κανόνων της
              αντιπαραβολής — όχι από νέες υπολογιζόμενες μετρικές.
            </p>
          </CardContent>
        </Card>
      </div>
    </div>
  );
}