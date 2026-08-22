"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";

import type { CompanyListItem, FindingItem, FindingSeverityValue, FindingStatusValue } from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import { formatDate, ruleLabel } from "@/lib/format";
import { FileSearch, SearchX } from "lucide-react";

import { Chip, FindingStatusBadge, SeverityBadge } from "@/components/ui/badge";
import { EmptyState, ErrorState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { TableSkeleton } from "@/components/ui/skeleton";
import { FilterSelect, Toolbar } from "@/components/ui/toolbar";
import { TableContainer, Td, Th, THead } from "@/components/ui/table";

const PAGE_SIZE = 20;

const RULE_CODES = ["RECON-001", "RECON-002", "RECON-003", "VAT-002", "CLASS-001", "DUP-001"];

const SEVERITY_OPTIONS: { value: FindingSeverityValue | ""; label: string }[] = [
  { value: "", label: "Σοβαρότητα: όλες" },
  { value: "critical", label: "Κρίσιμη" },
  { value: "high", label: "Υψηλή" },
  { value: "medium", label: "Μέτρια" },
  { value: "low", label: "Χαμηλή" },
];

const STATUS_OPTIONS: { value: FindingStatusValue | ""; label: string }[] = [
  { value: "", label: "Κατάσταση: όλα" },
  { value: "open", label: "Ανοιχτό" },
  { value: "reviewed", label: "Υπό έλεγχο" },
  { value: "resolved", label: "Επιλύθηκε" },
];

const SORT_OPTIONS: { value: string; label: string }[] = [
  { value: "detected_at", label: "Ημερομηνία ανίχνευσης" },
  { value: "severity", label: "Σοβαρότητα" },
  { value: "title", label: "Τίτλος" },
];

export default function FindingsWorkspace() {
  const client = useRef(new EncommClient(API_BASE_URL)).current;

  const [items, setItems] = useState<FindingItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [severity, setSeverity] = useState<FindingSeverityValue | "">("");
  const [status, setStatus] = useState<FindingStatusValue | "">("");
  const [ruleCode, setRuleCode] = useState("");
  const [sort, setSort] = useState("detected_at");
  const [order, setOrder] = useState<"asc" | "desc">("desc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);

  // Χάρτης ονομάτων επιχειρήσεων για το πλαίσιο στις γραμμές των ευρημάτων.
  const [companyNames, setCompanyNames] = useState<Map<string, string>>(new Map());

  const clientRef = useRef<EncommClient>(client);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await clientRef.current.listFindings({
        limit: PAGE_SIZE,
        offset: (page - 1) * PAGE_SIZE,
        severity: severity || undefined,
        status: status || undefined,
        rule_code: ruleCode || undefined,
        sort,
        order,
      });
      setItems(response.items);
      setTotal(response.total);
    } catch (err) {
      setItems([]);
      setTotal(0);
      setError(err instanceof Error ? err.message : "Άγνωστο σφάλμα επικοινωνίας");
    } finally {
      setLoading(false);
    }
  }, [page, severity, status, ruleCode, sort, order]);

  const loadCompanyNames = useCallback(async () => {
    try {
      const companies = await clientRef.current.listCompanies({ limit: 500, sort: "legal_name", order: "asc" });
      setCompanyNames(new Map((companies.items as CompanyListItem[]).map((c) => [c.id, c.legal_name])));
    } catch {
      // Το όνομα επιχείρησης είναι προαιρετική ενίσχυση — δεν αποτυγχάνει η σελίδα.
    }
  }, []);

  useEffect(() => {
    void load();
    if (companyNames.size === 0) void loadCompanyNames();
  }, [load, attempt, loadCompanyNames, companyNames.size]);

  const retry = () => {
    setPage(1);
    setAttempt((n) => n + 1);
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Ευρήματα"
        description={
          <>
            Ευρήματα του ελέγχου ERP ↔ myDATA με τεκμηρίωση (evidence).
            {!loading && !error && (
              <span className="font-medium text-ink-soft"> — {total} συνολικά</span>
            )}
          </>
        }
        badge={
          !loading && !error ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-danger-100 bg-danger-50 px-2.5 py-1 text-xs font-medium text-danger-700">
              <span className="h-1.5 w-1.5 rounded-full bg-danger-500" aria-hidden="true" />
              {total} ανοιχτά προς έλεγχο
            </span>
          ) : undefined
        }
      />

      <Toolbar>
        <FilterSelect
          value={severity}
          onChange={(event) => {
            setSeverity(event.target.value as FindingSeverityValue | "");
            setPage(1);
          }}
          label="Φίλτρο σοβαρότητας"
        >
          {SEVERITY_OPTIONS.map((option) => (
            <option key={option.value || "all"} value={option.value}>
              {option.label}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          value={status}
          onChange={(event) => {
            setStatus(event.target.value as FindingStatusValue | "");
            setPage(1);
          }}
          label="Φίλτρο κατάστασης"
        >
          {STATUS_OPTIONS.map((option) => (
            <option key={option.value || "all"} value={option.value}>
              {option.label}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          value={ruleCode}
          onChange={(event) => {
            setRuleCode(event.target.value);
            setPage(1);
          }}
          label="Φίλτρο κανόνα"
        >
          <option value="">Κανόνας: όλοι</option>
          {RULE_CODES.map((code) => (
            <option key={code} value={code}>
              {ruleLabel(code)}
            </option>
          ))}
        </FilterSelect>
        <FilterSelect
          value={sort}
          onChange={(event) => {
            setSort(event.target.value);
            setPage(1);
          }}
          label="Ταξινόμηση"
        >
          {SORT_OPTIONS.map((option) => (
            <option key={option.value} value={option.value}>
              Ταξινόμηση: {option.label}
            </option>
          ))}
        </FilterSelect>
        <button
          type="button"
          onClick={() => setOrder((o) => (o === "asc" ? "desc" : "asc"))}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm text-ink-soft transition hover:bg-slate-50"
          title={order === "desc" ? "Νεότερα πρώτα" : "Παλαιότερα πρώτα"}
        >
          {order === "desc" ? "Νέα → Παλιά" : "Παλιά → Νέα"}
        </button>
      </Toolbar>

      {loading && <div className="mt-2"><TableSkeleton rows={8} columns={5} /></div>}

      {!loading && error && <ErrorState message={error} onRetry={retry} className="mt-2" />}

      {!loading && !error && total === 0 && (
        <div className="mt-2">
          <EmptyState
            icon={FileSearch}
            title="Κανένα εύρημα"
            description="Δεν υπάρχουν ευρήματα με τα τρέχοντα φίλτρα. Εκτελέστε την αντιπαραβολή ERP ↔ myDATA για να δημιουργηθούν."
          />
        </div>
      )}

      {!loading && !error && total > 0 && (
        <>
          {items.length === 0 ? (
            <div className="mt-2 flex items-center gap-2 rounded-card border border-attention-100 bg-attention-50 px-4 py-3 text-sm text-attention-700">
              <SearchX className="h-4 w-4 shrink-0" aria-hidden="true" />
              Δεν βρέθηκαν αποτελέσματα για τα τρέχοντα φίλτρα. Δοκιμάστε άλλη επιλογή.
            </div>
          ) : (
            <>
              <TableContainer subtitle={`Σελίδα ${page} από ${totalPages} — εμφανίζονται τα ευρήματα ${items.length} από ${total}.`}>
                <THead>
                  <tr>
                    <Th>Σοβαρότητα</Th>
                    <Th>Κανόνας</Th>
                    <Th>Εύρημα</Th>
                    <Th>Επιχείρηση</Th>
                    <Th>Ανίχνευση</Th>
                    <Th>Κατάσταση</Th>
                    <Th>Τεκμηρίωση</Th>
                  </tr>
                </THead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((finding) => {
                    const hasEvidence =
                      finding.evidence !== null &&
                      (finding.evidence.invoice_id ||
                        finding.evidence.mydata_record_id ||
                        finding.evidence.duplicate_invoice_id);
                    return (
                      <tr key={finding.id} className="align-top hover:bg-slate-50">
                        <Td className="whitespace-nowrap">
                          <SeverityBadge severity={finding.severity} />
                        </Td>
                        <Td className="whitespace-nowrap">
                          <Chip>{finding.rule_code}</Chip>
                        </Td>
                        <Td className="max-w-md">
                          <p className="font-medium text-ink">{finding.title}</p>
                          <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-ink-muted">
                            {finding.description}
                          </p>
                        </Td>
                        <Td className="whitespace-nowrap">
                          {finding.company_id ? (
                            <Link
                              href={`/companies/${finding.company_id}`}
                              className="text-sm text-brand-700 transition hover:text-brand-800 hover:underline"
                            >
                              {companyNames.get(finding.company_id) ?? "Επιχείρηση"}
                            </Link>
                          ) : (
                            "—"
                          )}
                        </Td>
                        <Td className="whitespace-nowrap text-2xs text-ink-muted">
                          {formatDate(finding.detected_at)}
                        </Td>
                        <Td className="whitespace-nowrap">
                          <FindingStatusBadge status={finding.status} />
                        </Td>
                        <Td className="whitespace-nowrap text-2xs">
                          {hasEvidence ? (
                            <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                              <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" aria-hidden="true" />
                              Διαθέσιμη
                            </span>
                          ) : (
                            <span className="text-ink-faint">—</span>
                          )}
                        </Td>
                      </tr>
                    );
                  })}
                </tbody>
              </TableContainer>

              <Pagination
                page={page}
                totalPages={totalPages}
                totalItems={total}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
                label="ευρήματα"
              />
            </>
          )}
        </>
      )}
    </div>
  );
}