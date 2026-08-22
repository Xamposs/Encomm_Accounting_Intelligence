"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";

import type {
  CompanyListItem,
  DigitalTwinResponse,
  FindingItem,
  InvoiceDetail,
  MyDataRecordDetail,
  ReconciliationListResponse,
  ReconciliationResultItem,
} from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import {
  FINDING_SEVERITY_LABELS,
  RUN_STATUS_LABELS,
  formatDate,
  formatInt,
  formatMoney,
  shortId,
} from "@/lib/format";
import {
  ArrowLeft,
  Building2,
  CheckCircle2,
  FileText,
  Info,
  Landmark,
  Loader2,
  Play,
  ReceiptText,
  RefreshCw,
  Scale,
  ShieldAlert,
  Wallet,
} from "lucide-react";

import { Chip, CompanyStatusBadge, FindingStatusBadge, ReconStatusBadge, RiskBadge, SeverityBadge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState } from "@/components/ui/empty-state";
import { Modal } from "@/components/ui/modal";
import { Pagination } from "@/components/ui/pagination";
import { ListSkeleton } from "@/components/ui/skeleton";
import { TableContainer, Td, Th, THead } from "@/components/ui/table";

type TabId = "overview" | "financials" | "invoices" | "reconciliation" | "findings";

const TAB_DEFS: { id: TabId; label: string }[] = [
  { id: "overview", label: "Επισκόπηση" },
  { id: "financials", label: "Οικονομικά στοιχεία" },
  { id: "invoices", label: "Παραστατικά" },
  { id: "reconciliation", label: "Αντιπαραβολή" },
  { id: "findings", label: "Ευρήματα" },
];

const RECON_COUNTER_LABELS: Record<string, string> = {
  matched: "Αντιστοιχίες",
  missing_in_mydata: "Λείπουν στο myDATA",
  missing_in_erp: "Λείπουν στο ERP",
  amount_mismatch: "Αποκλίσεις ποσού",
  vat_mismatch: "Αποκλίσεις ΦΠΑ",
  classification_mismatch: "Αποκλίσεις ταξινόμησης",
  duplicate_suspected: "Υποψίες διπλοεγγραφής",
  manual_review: "Χειροκίνητος έλεγχος",
};

const SEVERITY_ORDER = ["critical", "high", "medium", "low"] as const;

interface EvidenceRef {
  kind: "invoice" | "mydata";
  id: string;
  label: string;
}

function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-slate-100 bg-slate-50 px-3.5 py-2.5">
      <p className="text-2xs font-medium text-ink-muted">{label}</p>
      <p className="mt-0.5 text-base font-bold tabular-nums text-ink">{value}</p>
    </div>
  );
}

export default function CompanyDetail({ companyId }: { companyId: string }) {
  const client = useRef(new EncommClient(API_BASE_URL)).current;

  const [company, setCompany] = useState<CompanyListItem | null>(null);
  const [twin, setTwin] = useState<DigitalTwinResponse | null>(null);
  const [findings, setFindings] = useState<FindingItem[]>([]);
  const [recon, setRecon] = useState<ReconciliationListResponse | null>(null);
  const [tab, setTab] = useState<TabId>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  // Τοπική σελιδοποίηση εντός των καρτελών (ο server-side paging μένει ίδιος).
  const [invoicePage, setInvoicePage] = useState(1);
  const [findingPage, setFindingPage] = useState(1);
  const INVOICES_PER_PAGE = 20;
  const FINDINGS_PER_PAGE = 10;

  const [running, setRunning] = useState(false);
  const [runMessage, setRunMessage] = useState<string | null>(null);
  const [runResult, setRunResult] = useState<string | null>(null);

  const [evidence, setEvidence] = useState<EvidenceRef | null>(null);
  const [evidenceDetail, setEvidenceDetail] = useState<
    | { kind: "invoice"; data: InvoiceDetail }
    | { kind: "mydata"; data: MyDataRecordDetail }
    | null
  >(null);
  const [evidenceLoading, setEvidenceLoading] = useState(false);
  const [evidenceError, setEvidenceError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [companyData, twinData, findingsData, reconData] = await Promise.all([
        client.getCompany(companyId),
        client.getDigitalTwin(companyId),
        client.listFindings({ company_id: companyId, limit: 200 }),
        client.listReconciliation(companyId, { limit: 200 }),
      ]);
      setCompany(companyData);
      setTwin(twinData);
      setFindings(findingsData.items);
      setRecon(reconData);
    } catch (err) {
      setCompany(null);
      setTwin(null);
      setFindings([]);
      setRecon(null);
      setError(err instanceof Error ? err.message : "Άγνωστο σφάλμα επικοινωνίας");
    } finally {
      setLoading(false);
    }
  }, [client, companyId]);

  useEffect(() => {
    void loadAll();
  }, [loadAll, attempt]);

  const retry = () => {
    setRunResult(null);
    setAttempt((n) => n + 1);
  };

  const runReconciliation = async () => {
    if (running) return;
    setRunning(true);
    setRunResult(null);
    setRunMessage("Εκτελείται η αντιπαραβολή ERP ↔ myDATA…");
    try {
      const outcome = await client.reconcileCompany(companyId);
      setRunMessage("Η αντιπαραβολή ολοκληρώθηκε. Ενημέρωση δεδομένων…");
      await Promise.all([
        client
          .getDigitalTwin(companyId)
          .then((t) => setTwin(t))
          .catch(() => undefined),
        client
          .listReconciliation(companyId, { limit: 200 })
          .then((r) => setRecon(r))
          .catch(() => undefined),
        client
          .listFindings({ company_id: companyId, limit: 200 })
          .then((f) => setFindings(f.items))
          .catch(() => undefined),
      ]);
      setRunMessage("Η αντιπαραβολή ολοκληρώθηκε.");
      setRunResult(
        `Νέα ευρήματα: ${outcome.findings_created} · Ενημερωμένα: ${outcome.findings_updated} · Δείκτης Προσοχής: ${outcome.risk_score}/100.`,
      );
    } catch (err) {
      setRunMessage(null);
      setRunResult(null);
      setError(
        err instanceof Error
          ? `Η αντιπαραβολή απέτυχε: ${err.message}`
          : "Η αντιπαραβολή απέτυχε. Δοκιμάστε ξανά αργότερα.",
      );
    } finally {
      setRunning(false);
    }
  };

  const openEvidence = async (kind: "invoice" | "mydata", id: string, label: string) => {
    setEvidence({ kind, id, label });
    setEvidenceDetail(null);
    setEvidenceError(null);
    setEvidenceLoading(true);
    try {
      if (kind === "invoice") {
        const data = (await client.getInvoice(id)) as InvoiceDetail;
        setEvidenceDetail({ kind: "invoice", data });
      } else {
        const data = (await client.getMyDataRecord(id)) as MyDataRecordDetail;
        setEvidenceDetail({ kind: "mydata", data });
      }
    } catch (err) {
      setEvidenceError(err instanceof Error ? err.message : "Αδυναμία φόρτωσης της τεκμηρίωσης");
    } finally {
      setEvidenceLoading(false);
    }
  };

  const counters = twin?.reconciliation.counters ?? {};
  const risk = twin?.risk;
  const components = risk?.components ?? null;
  const reconItems: ReconciliationResultItem[] = recon?.items ?? [];

  const invoicePageCount = Math.max(1, Math.ceil(reconItems.length / INVOICES_PER_PAGE));
  const findingPageCount = Math.max(1, Math.ceil(findings.length / FINDINGS_PER_PAGE));
  const visibleInvoices = useMemo(
    () => reconItems.slice((invoicePage - 1) * INVOICES_PER_PAGE, invoicePage * INVOICES_PER_PAGE),
    [reconItems, invoicePage],
  );
  const visibleFindings = useMemo(
    () => findings.slice((findingPage - 1) * FINDINGS_PER_PAGE, findingPage * FINDINGS_PER_PAGE),
    [findings, findingPage],
  );

  useEffect(() => {
    setInvoicePage(1);
    setFindingPage(1);
  }, [tab]);

  if (loading) {
    return (
      <div className="space-y-6">
        <Link
          href="/companies"
          className="inline-flex items-center gap-1.5 text-sm text-ink-muted transition hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Επιστροφή στις επιχειρήσεις
        </Link>
        <ListSkeleton count={3} />
      </div>
    );
  }

  if (error || twin === null) {
    return (
      <div className="space-y-6">
        <Link
          href="/companies"
          className="inline-flex items-center gap-1.5 text-sm text-ink-muted transition hover:text-ink"
        >
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Επιστροφή στις επιχειρήσεις
        </Link>
        <div className="mt-6">
          <ErrorState
            title="Δεν ήταν δυνατή η φόρτωση των δεδομένων της επιχείρησης."
            message={error ?? "Η επιχείρηση δεν βρέθηκε."}
            onRetry={retry}
          />
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <Link
        href="/companies"
        className="inline-flex items-center gap-1.5 text-sm text-ink-muted transition hover:text-ink"
      >
        <ArrowLeft className="h-4 w-4" aria-hidden="true" />
        Επιστροφή στις επιχειρήσεις
      </Link>

      {/* ============================= Κεφαλίδα ============================= */}
      <Card className="p-5 sm:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="min-w-64 flex-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-xl font-bold tracking-tight text-ink sm:text-2xl">
                {twin.company.legal_name || company?.legal_name || "Επιχείρηση"}
              </h1>
              <CompanyStatusBadge status={twin.company.status} />
              {twin.company.external_id && <Chip>{twin.company.external_id}</Chip>}
            </div>
            <dl className="mt-3 grid grid-cols-1 gap-x-8 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
              <div>
                <dt className="text-2xs text-ink-muted">ΑΦΜ</dt>
                <dd className="mt-0.5 font-medium text-ink-soft">{twin.company.tax_id || "—"}</dd>
              </div>
              <div>
                <dt className="text-2xs text-ink-muted">Νομική μορφή</dt>
                <dd className="mt-0.5 font-medium text-ink-soft">
                  {twin.company.legal_form || "—"}
                </dd>
              </div>
              <div>
                <dt className="text-2xs text-ink-muted">Διακριτικός τίτλος</dt>
                <dd className="mt-0.5 font-medium text-ink-soft">
                  {twin.company.trade_name || "—"}
                </dd>
              </div>
            </dl>
          </div>

          <div className="flex flex-col items-end gap-3">
            <RiskBadge level={risk?.level ?? "healthy"} score={risk?.score ?? 0} />
            <div className="flex items-center gap-1.5 text-xs text-ink-muted">
              <Scale className="h-3.5 w-3.5" aria-hidden="true" />
              Τελευταία αντιπαραβολή: {formatDate(twin.last_reconciliation_at)}
            </div>
            <button
              type="button"
              onClick={runReconciliation}
              disabled={running}
              className="inline-flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2.5 text-sm font-medium text-white shadow-card transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {running ? (
                <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
              ) : (
                <Play className="h-4 w-4" aria-hidden="true" />
              )}
              Εκτέλεση Αντιπαραβολής
            </button>
            {runMessage && <p className="max-w-xs text-right text-xs text-ink-muted">{runMessage}</p>}
            {runResult && (
              <p className="flex max-w-sm items-start gap-1.5 text-right text-xs text-emerald-700">
                <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                {runResult}
              </p>
            )}
          </div>
        </div>
      </Card>

      {/* ============================= Καρτέλες ============================= */}
      <div
        role="tablist"
        aria-label="Καρτέλες επιχείρησης"
        className="flex flex-wrap gap-1 rounded-xl border border-slate-200 bg-white p-1 shadow-card"
      >
        {TAB_DEFS.map((item) => (
          <button
            key={item.id}
            role="tab"
            id={`company-tab-${item.id}`}
            aria-selected={tab === item.id}
            aria-controls={`company-panel-${item.id}`}
            type="button"
            onClick={() => setTab(item.id)}
            className={`rounded-lg px-3.5 py-2 text-sm font-medium transition ${
              tab === item.id
                ? "bg-nav-900 text-white shadow-sm"
                : "text-ink-soft hover:bg-slate-100 hover:text-ink"
            }`}
          >
            {item.label}
          </button>
        ))}
      </div>

      {/* ============================= Επισκόπηση ============================= */}
      {tab === "overview" && (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <CardHeader>
              <div>
                <CardTitle>
                  <Wallet className="h-4 w-4 text-brand-600" aria-hidden="true" />
                  Οικονομική επισκόπηση
                </CardTitle>
                <CardDescription>Σύνολα σε EUR — αναλυτικά, όχι φορολογικά συμπεράσματα.</CardDescription>
              </div>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
                <Metric label="Έσοδα" value={formatMoney(twin.financial_summary.revenue)} />
                <Metric label="Έξοδα" value={formatMoney(twin.financial_summary.expenses)} />
                <Metric label="ΦΠΑ εκροών" value={formatMoney(twin.financial_summary.vat_output)} />
                <Metric label="ΦΠΑ εισροών" value={formatMoney(twin.financial_summary.vat_input)} />
                <Metric label="Επιστροφές" value={formatMoney(twin.financial_summary.returns)} />
                <Metric label="Ανοιχτά ευρήματα" value={formatInt(risk?.open_findings_total ?? 0)} />
              </div>

              <div className="mt-5 rounded-lg border border-slate-100 bg-slate-50 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-sm font-semibold text-ink">Τελευταία αντιπαραβολή</h3>
                  <span className="text-xs text-ink-muted">
                    {formatDate(twin.last_reconciliation_at)}
                  </span>
                </div>
                <div className="mt-3 flex flex-wrap gap-2">
                  {Object.entries(RECON_COUNTER_LABELS).map(([key, label]) => (
                    <span
                      key={key}
                      className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-2.5 py-1 text-xs text-ink-muted"
                    >
                      <span className="font-semibold tabular-nums text-ink">{counters[key] ?? 0}</span>
                      {label}
                    </span>
                  ))}
                </div>
              </div>

              {twin.data_limitations.length > 0 && (
                <ul className="mt-4 space-y-1.5">
                  {twin.data_limitations.map((limitation) => (
                    <li key={limitation} className="flex items-start gap-2 text-xs text-ink-muted">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-ink-faint" aria-hidden="true" />
                      {limitation}
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader>
                <div>
                  <CardTitle>Ανάλυση δείκτη προσοχής</CardTitle>
                  <CardDescription>
                    Η βαθμολογία αντικατοπτρίζει την ανθρώπινη προσοχή που χρειάζεται
                    ο φάκελος — δεν δηλώνει παράβαση.
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <RiskBadge level={risk?.level ?? "healthy"} score={risk?.score ?? 0} />
                {components ? (
                  <dl className="mt-4 space-y-2 text-sm">
                    <div className="flex justify-between gap-2">
                      <dt className="text-ink-muted">Ανοιχτά ευρήματα</dt>
                      <dd className="font-semibold tabular-nums text-ink">{components.open_findings}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-ink-muted">Πόντοι σοβαρότητας</dt>
                      <dd className="font-semibold tabular-nums text-ink">{formatInt(components.severity_points)}</dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-ink-muted">Κατηγορίες ευρημάτων</dt>
                      <dd className="max-w-[55%] text-right font-medium text-ink-soft">
                        {components.distinct_categories.length > 0
                          ? components.distinct_categories.join(", ")
                          : "—"}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-ink-muted">Μπόνους πολλαπλών κατηγοριών</dt>
                      <dd className="font-semibold text-ink">+{components.category_bonus}</dd>
                    </div>
                    <div className="flex justify-between gap-2 border-t border-slate-100 pt-2">
                      <dt className="text-ink-muted">Ανά σοβαρότητα</dt>
                      <dd className="text-right text-xs text-ink-soft">
                        {SEVERITY_ORDER.filter((s) => (components.by_severity[s] ?? 0) > 0)
                          .map(
                            (s) =>
                              `${FINDING_SEVERITY_LABELS[s]} ${components.by_severity[s] ?? 0}`,
                          )
                          .join(" · ") || "—"}
                      </dd>
                    </div>
                  </dl>
                ) : (
                  <p className="mt-3 text-sm text-ink-muted">
                    Η ανάλυση του δείκτη δεν έχει υπολογιστεί ακόμη — εκτελέστε την
                    αντιπαραβολή.
                  </p>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <div>
                  <CardTitle>
                    <ShieldAlert className="h-4 w-4 text-ink-faint" aria-hidden="true" />
                    Ετοιμότητα Ελέγχου
                  </CardTitle>
                  <CardDescription>
                    Η βαθμολογία ετοιμότητας υπολογίζεται από τον Προέλεγχο.
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <div className="flex items-start gap-2 rounded-lg border border-dashed border-slate-300 bg-slate-50 px-3.5 py-3">
                  <Info className="mt-0.5 h-4 w-4 shrink-0 text-ink-faint" aria-hidden="true" />
                  <div>
                    <p className="text-sm font-medium text-ink-soft">Δεν έχει υπολογιστεί ακόμη</p>
                    <p className="mt-0.5 text-xs text-ink-muted">
                      {twin.audit_readiness.message ??
                        "Ο Προέλεγχος δεν έχει εκτελεστεί για αυτή την επιχείρηση."}
                    </p>
                  </div>
                </div>
              </CardContent>
            </Card>
          </div>
        </div>
      )}

      {/* ======================== Οικονομικά στοιχεία ======================== */}
      {tab === "financials" && (
        <Card>
          <CardHeader>
            <div>
              <CardTitle>
                <ReceiptText className="h-4 w-4 text-brand-600" aria-hidden="true" />
                Οικονομικά στοιχεία
              </CardTitle>
              <CardDescription>
                Σύνολα σε EUR
                {twin.period.label !== "all" ? ` · περίοδος ${twin.period.label}` : ""}.
                Αναλυτικά σύνολα — όχι φορολογικά συμπεράσματα.
              </CardDescription>
            </div>
          </CardHeader>
          <CardContent>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <Metric label="Έσοδα" value={formatMoney(twin.financial_summary.revenue)} />
              <Metric label="Έξοδα" value={formatMoney(twin.financial_summary.expenses)} />
              <Metric label="Επιστροφές" value={formatMoney(twin.financial_summary.returns)} />
              <Metric label="ΦΠΑ εκροών" value={formatMoney(twin.financial_summary.vat_output)} />
              <Metric label="ΦΠΑ εισροών" value={formatMoney(twin.financial_summary.vat_input)} />
              <Metric label="Παραστατικά" value={formatInt(twin.financial_summary.invoice_count)} />
              <Metric label="Συναλλαγές" value={formatInt(twin.financial_summary.transaction_count)} />
            </div>
          </CardContent>
        </Card>
      )}

      {/* =========================== Παραστατικά =========================== */}
      {tab === "invoices" && (
        <ReconciliationTable
          items={visibleInvoices}
          total={reconItems.length}
          page={invoicePage}
          totalPages={invoicePageCount}
          pageSize={INVOICES_PER_PAGE}
          onPageChange={setInvoicePage}
          onOpenEvidence={openEvidence}
          emptyText="Δεν υπάρχουν εγγραφές. Εκτελέστε την αντιπαραβολή."
          subtitle="Αποτελέσματα της τελευταίας αντιπαραβολής — κάθε γραμμή παραπέμπει στην πραγματική τεκμηρίωση."
        />
      )}

      {/* ========================= Αντιπαραβολή ========================= */}
      {tab === "reconciliation" && (
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <div>
                <CardTitle>
                  <Scale className="h-4 w-4 text-brand-600" aria-hidden="true" />
                  Στατιστικά αντιπαραβολής
                </CardTitle>
              </div>
            </CardHeader>
            <CardContent>
              {recon?.latest_run ? (
                <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
                  <Metric
                    label="Κατάσταση"
                    value={RUN_STATUS_LABELS[recon.latest_run.status] ?? recon.latest_run.status}
                  />
                  <Metric label="Εγγραφές ERP" value={formatInt(recon.latest_run.total_erp_records)} />
                  <Metric label="Εγγραφές myDATA" value={formatInt(recon.latest_run.total_mydata_records)} />
                  <Metric label="Έκδοση κανόνων" value={`v${recon.latest_run.rule_pack_version ?? "—"}`} />
                  <Metric label="Τελευταία εκτέλεση" value={formatDate(recon.latest_run.completed_at)} />
                </div>
              ) : (
                <p className="text-sm text-ink-muted">Δεν έχει εκτελεστεί αντιπαραβολή ακόμη.</p>
              )}
              <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
                {Object.entries(RECON_COUNTER_LABELS).map(([key, label]) => (
                  <div key={key} className="rounded-lg border border-slate-200 bg-slate-50 px-3.5 py-2">
                    <span className="block text-lg font-bold tabular-nums text-ink">
                      {counters[key] ?? 0}
                    </span>
                    <span className="text-xs text-ink-muted">{label}</span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <ReconciliationTable
            items={visibleInvoices}
            total={reconItems.length}
            page={invoicePage}
            totalPages={invoicePageCount}
            pageSize={INVOICES_PER_PAGE}
            onPageChange={setInvoicePage}
            onOpenEvidence={openEvidence}
            emptyText="Δεν υπάρχουν αποτελέσματα. Εκτελέστε την αντιπαραβολή."
            subtitle="Λεπτομέρειες αποτελεσμάτων της τελευταίας εκτέλεσης."
          />
        </div>
      )}

      {/* ============================= Ευρήματα ============================= */}
      {tab === "findings" && (
        <div className="space-y-6">
          {findings.length === 0 ? (
            <EmptyState
              icon={Building2}
              title="Δεν υπάρχουν ευρήματα για αυτή την επιχείρηση"
              description="Εκτελέστε την αντιπαραβολή για να δημιουργηθούν αυτόματα τα ευρήματα από τις αποκλίσεις ERP ↔ myDATA."
            />
          ) : (
            <>
              <div className="space-y-4">
                {visibleFindings.map((finding) => (
                  <FindingCard key={finding.id} finding={finding} onOpenEvidence={openEvidence} />
                ))}
              </div>
              {findings.length > FINDINGS_PER_PAGE && (
                <Pagination
                  page={findingPage}
                  totalPages={findingPageCount}
                  totalItems={findings.length}
                  pageSize={FINDINGS_PER_PAGE}
                  onPageChange={setFindingPage}
                  label="ευρήματα"
                />
              )}
            </>
          )}
        </div>
      )}

      {/* ========================= Παράθυρο τεκμηρίωσης ========================= */}
      <EvidenceModal
        evidence={evidence}
        loading={evidenceLoading}
        error={evidenceError}
        detail={evidenceDetail}
        onClose={() => setEvidence(null)}
      />
    </div>
  );
}

/* ===========================================================================
 * Βοηθητικά υποσυστατικά
 * ========================================================================= */

function ReconciliationTable({
  items,
  total,
  page,
  totalPages,
  pageSize,
  onPageChange,
  emptyText,
  subtitle,
  onOpenEvidence,
}: {
  items: ReconciliationResultItem[];
  total: number;
  page: number;
  totalPages: number;
  pageSize: number;
  onPageChange: (page: number) => void;
  emptyText: string;
  subtitle: string;
  onOpenEvidence: (kind: "invoice" | "mydata", id: string, label: string) => void;
}) {
  if (items.length === 0) {
    return (
      <EmptyState
        icon={ReceiptText}
        title={emptyText}
        description="Η αντιπαραβολή ERP ↔ myDATA δημιουργεί αυτές τις εγγραφές."
      />
    );
  }
  return (
    <div className="space-y-4">
      <TableContainer title="Παραστατικά &amp; εγγραφές myDATA" subtitle={subtitle}>
        <THead>
          <tr>
            <Th>Κατάσταση</Th>
            <Th>Παραστατικό ERP</Th>
            <Th>Εγγραφή myDATA</Th>
            <Th>Διαφορά</Th>
            <Th className="text-right">Βεβαιότητα</Th>
          </tr>
        </THead>
        <tbody className="divide-y divide-slate-100">
          {items.map((item) => (
            <tr key={item.id} className="hover:bg-slate-50">
              <Td className="whitespace-nowrap">
                <ReconStatusBadge status={item.status} />
              </Td>
              <Td className="max-w-40">
                {item.invoice_id ? (
                  <button
                    type="button"
                    title={item.invoice_id}
                    className="inline-flex max-w-full items-center gap-1 truncate text-xs text-emerald-700 underline decoration-emerald-300 hover:decoration-emerald-600"
                    onClick={() => onOpenEvidence("invoice", item.invoice_id!, "Παραστατικό ERP")}
                  >
                    <FileText className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    {shortId(item.invoice_id)}
                  </button>
                ) : (
                  "—"
                )}
              </Td>
              <Td className="max-w-40">
                {item.mydata_record_id ? (
                  <button
                    type="button"
                    title={item.mydata_record_id}
                    className="inline-flex max-w-full items-center gap-1 truncate text-xs text-mydata-700 underline decoration-mydata-300 hover:decoration-mydata-600"
                    onClick={() => onOpenEvidence("mydata", item.mydata_record_id!, "Εγγραφή myDATA")}
                  >
                    <Landmark className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                    {shortId(item.mydata_record_id)}
                  </button>
                ) : (
                  "—"
                )}
              </Td>
              <Td className="whitespace-nowrap text-xs tabular-nums text-ink-soft">
                {item.amount_difference !== null
                  ? formatMoney(item.amount_difference)
                  : item.vat_difference !== null
                    ? formatMoney(item.vat_difference)
                    : "—"}
              </Td>
              <Td className="whitespace-nowrap text-right text-xs tabular-nums text-ink-muted">
                {item.confidence !== null ? `${Math.round(item.confidence * 100)}%` : "—"}
              </Td>
            </tr>
          ))}
        </tbody>
      </TableContainer>
      {total > pageSize && (
        <Pagination
          page={page}
          totalPages={totalPages}
          totalItems={total}
          pageSize={pageSize}
          onPageChange={onPageChange}
          label="εγγραφές"
        />
      )}
    </div>
  );
}

function FindingCard({
  finding,
  onOpenEvidence,
}: {
  finding: FindingItem;
  onOpenEvidence: (kind: "invoice" | "mydata", id: string, label: string) => void;
}) {
  const evidence = finding.evidence ?? {};
  const invoiceId = evidence.invoice_id
    ? String(evidence.invoice_id)
    : evidence.canonical_invoice_id
      ? String(evidence.canonical_invoice_id)
      : "";
  const mydataId = evidence.mydata_record_id ? String(evidence.mydata_record_id) : "";
  const duplicateId = evidence.duplicate_invoice_id ? String(evidence.duplicate_invoice_id) : "";

  return (
    <Card className="p-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <SeverityBadge severity={finding.severity} />
          <Chip>
            {finding.rule_code} · v{finding.rule_version}
          </Chip>
          <span className="text-xs text-ink-muted">Ανιχνεύθηκε: {formatDate(finding.detected_at)}</span>
        </div>
        <FindingStatusBadge status={finding.status} />
      </div>

      <h3 className="mt-3 font-semibold text-ink">{finding.title}</h3>
      <p className="mt-1 text-sm leading-relaxed text-ink-soft">{finding.description}</p>

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {invoiceId && (
          <button
            type="button"
            onClick={() => onOpenEvidence("invoice", invoiceId, "Παραστατικό ERP")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-ink-soft transition hover:border-emerald-300 hover:text-emerald-700"
          >
            <FileText className="h-3.5 w-3.5" aria-hidden="true" />
            Παραστατικό {shortId(invoiceId)}
          </button>
        )}
        {mydataId && (
          <button
            type="button"
            onClick={() => onOpenEvidence("mydata", mydataId, "Εγγραφή myDATA")}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-medium text-ink-soft transition hover:border-mydata-300 hover:text-mydata-700"
          >
            <Landmark className="h-3.5 w-3.5" aria-hidden="true" />
            myDATA {shortId(mydataId)}
          </button>
        )}
        {duplicateId && (
          <span className="inline-flex items-center gap-1.5 rounded-lg border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs text-violet-700">
            <Info className="h-3.5 w-3.5" aria-hidden="true" />
            Διπλότυπο: {shortId(duplicateId)}
          </span>
        )}
      </div>

      {finding.confidence !== null && (
        <p className="mt-3 text-xs text-ink-muted">
          Βεβαιότητα: {Math.round(Number(finding.confidence) * 100)}%
        </p>
      )}
    </Card>
  );
}

function EvidenceModal({
  evidence,
  detail,
  loading,
  error,
  onClose,
}: {
  evidence: EvidenceRef | null;
  detail: { kind: "invoice"; data: InvoiceDetail } | { kind: "mydata"; data: MyDataRecordDetail } | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
}) {
  return (
    <Modal
      open={evidence !== null}
      onClose={onClose}
      title={evidence?.label}
      subtitle={
        evidence ? (
          <>
            <span className="font-mono">{shortId(evidence.id)}</span>
            <span className="sr-only"> — πλήρες αναγνωριστικό: {evidence.id}</span>
          </>
        ) : undefined
      }
    >
      {loading && (
        <div className="flex items-center gap-2 text-sm text-ink-muted">
          <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />
          Φόρτωση τεκμηρίωσης…
        </div>
      )}
      {error && (
        <div className="flex items-start gap-2 rounded-lg border border-danger-100 bg-danger-50 p-4 text-sm text-danger-700">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {error}
        </div>
      )}
      {detail &&
        (detail.kind === "invoice" ? (
          <InvoiceEvidence data={detail.data} />
        ) : (
          <MyDataEvidence data={detail.data} />
        ))}
    </Modal>
  );
}

function EvidenceRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b border-slate-100 py-2 text-sm last:border-0">
      <dt className="text-ink-muted">{label}</dt>
      <dd className="max-w-[60%] break-all text-right font-medium text-ink">{value}</dd>
    </div>
  );
}

function InvoiceEvidence({ data }: { data: InvoiceDetail }) {
  return (
    <dl className="mt-2">
      <EvidenceRow label="Τύπος" value={data.invoice_type} />
      <EvidenceRow label="ΑΦΜ εκδότη" value={data.issuer_tax_id} />
      <EvidenceRow label="ΑΦΜ λήπτη" value={data.receiver_tax_id} />
      <EvidenceRow label="MARK" value={data.mark ?? "—"} />
      <EvidenceRow label="UID" value={data.uid ?? "—"} />
      <EvidenceRow label="Ημερομηνία έκδοσης" value={data.issue_date} />
      <EvidenceRow label="Καθαρή αξία" value={formatMoney(data.net_amount)} />
      <EvidenceRow label="ΦΠΑ" value={formatMoney(data.vat_amount)} />
      <EvidenceRow label="Μικτή αξία" value={formatMoney(data.gross_amount)} />
      <EvidenceRow label="Ταξινόμηση" value={data.classification_code ?? "—"} />
      <EvidenceRow label="Νόμισμα" value={data.currency} />
    </dl>
  );
}

function MyDataEvidence({ data }: { data: MyDataRecordDetail }) {
  return (
    <dl className="mt-2">
      <EvidenceRow label="Τύπος εγγραφής" value={data.record_type} />
      <EvidenceRow label="ΑΦΜ εκδότη" value={data.issuer_tax_id} />
      <EvidenceRow label="ΑΦΜ λήπτη" value={data.receiver_tax_id} />
      <EvidenceRow label="MARK" value={data.mark} />
      <EvidenceRow label="UID" value={data.uid ?? "—"} />
      <EvidenceRow label="Ημερομηνία έκδοσης" value={data.issue_date} />
      <EvidenceRow label="Καθαρή αξία" value={formatMoney(data.net_amount)} />
      <EvidenceRow label="ΦΠΑ" value={formatMoney(data.vat_amount)} />
      <EvidenceRow label="Μικτή αξία" value={formatMoney(data.gross_amount)} />
      <EvidenceRow label="Ταξινόμηση" value={data.classification ?? "—"} />
      <EvidenceRow label="Λήψη από ΑΑΔΕ" value={formatDate(data.fetched_at)} />
    </dl>
  );
}