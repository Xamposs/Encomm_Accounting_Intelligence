"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import type {
  CompanyListItem,
  CompanyListParams,
  CompanyStatusValue,
  RiskLevelValue,
} from "@encomm/sdk";
import { EncommClient } from "@encomm/sdk";
import { API_BASE_URL } from "@/lib/constants";
import { formatDate } from "@/lib/format";
import { Inbox, SearchX } from "lucide-react";

import { CompanyStatusBadge, RiskBadge } from "@/components/ui/badge";
import { EmptyState, ErrorState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { Pagination } from "@/components/ui/pagination";
import { TableSkeleton } from "@/components/ui/skeleton";
import { FilterSelect, SearchInput, Toolbar } from "@/components/ui/toolbar";
import { TableContainer, Td, Th, THead } from "@/components/ui/table";

const PAGE_SIZE = 20;

const SORT_OPTIONS: { value: string; label: string }[] = [
  { value: "legal_name", label: "Επωνυμία" },
  { value: "tax_id", label: "ΑΦΜ" },
  { value: "risk_score", label: "Δείκτης Προσοχής" },
  { value: "updated_at", label: "Τελευταία ενημέρωση" },
];

export default function CompanyPortfolio() {
  const router = useRouter();
  const [items, setItems] = useState<CompanyListItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState<CompanyStatusValue | "">("");
  const [riskFilter, setRiskFilter] = useState<RiskLevelValue | "">("");
  const [sort, setSort] = useState("legal_name");
  const [order, setOrder] = useState<"asc" | "desc">("asc");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const client = useRef(new EncommClient(API_BASE_URL)).current;
  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    const params: CompanyListParams = {
      limit: PAGE_SIZE,
      offset: (page - 1) * PAGE_SIZE,
      sort,
      order,
    };
    if (search.trim()) params.search = search.trim();
    if (statusFilter) params.status = statusFilter;
    if (riskFilter) params.risk_level = riskFilter;
    try {
      const response = await client.listCompanies(params);
      setItems(response.items);
      setTotal(response.total);
    } catch (err) {
      setItems([]);
      setTotal(0);
      setError(err instanceof Error ? err.message : "Άγνωστο σφάλμα επικοινωνίας");
    } finally {
      setLoading(false);
    }
  }, [client, page, search, statusFilter, riskFilter, sort, order]);

  useEffect(() => {
    void load();
  }, [load, attempt]);

  // Debounced search: reset to the first page while typing.
  const onSearchChange = (value: string) => {
    setSearch(value);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => setPage(1), 400);
  };

  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  const retry = () => {
    setPage(1);
    setAttempt((n) => n + 1);
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Επιχειρήσεις"
        description={
          <>
            Χαρτοφυλάκιο πελατών του λογιστικού γραφείου
            {!loading && !error && (
              <span className="font-medium text-ink-soft"> — {total} επιχειρήσεις</span>
            )}
          </>
        }
      />

      {/* Φίλτρα */}
      <Toolbar>
        <SearchInput
          value={search}
          onChange={onSearchChange}
          placeholder="Αναζήτηση με επωνυμία, διακριτικό ή ΑΦΜ…"
          label="Αναζήτηση επιχειρήσεων"
          className="min-w-56 flex-1 sm:max-w-xs"
        />
        <FilterSelect
          value={statusFilter}
          onChange={(event) => {
            setStatusFilter(event.target.value as CompanyStatusValue | "");
            setPage(1);
          }}
          label="Φίλτρο κατάστασης"
        >
          <option value="">Κατάσταση: όλες</option>
          <option value="active">Ενεργή</option>
          <option value="inactive">Ανενεργή</option>
        </FilterSelect>
        <FilterSelect
          value={riskFilter}
          onChange={(event) => {
            setRiskFilter(event.target.value as RiskLevelValue | "");
            setPage(1);
          }}
          label="Φίλτρο δείκτη προσοχής"
        >
          <option value="">Δείκτης Προσοχής: όλα</option>
          <option value="healthy">Υγιής</option>
          <option value="attention">Προσοχή</option>
          <option value="high">Υψηλός</option>
          <option value="critical">Κρίσιμος</option>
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
          title={order === "asc" ? "Αύξουσα σειρά" : "Φθίνουσα σειρά"}
        >
          {order === "asc" ? "Α → Ω" : "Ω → Α"}
        </button>
      </Toolbar>
      {/* Κατάσταση φόρτωσης */}
      {loading && <div className="mt-2"><TableSkeleton rows={8} columns={6} /></div>}

      {/* Σφάλμα */}
      {!loading && error && (
        <ErrorState
          message={error}
          onRetry={retry}
          className="mt-2"
        />
      )}

      {/* Κενή κατάσταση βιβλίου */}
      {!loading && !error && total === 0 && (
        <div className="mt-2">
          <EmptyState
            icon={Inbox}
            title="Κενό χαρτοφυλάκιο"
            description="Δεν υπάρχουν ακόμη επιχειρήσεις στο χαρτοφυλάκιο. Η φόρτωση συνθετικών δεδομένων επίδειξης γίνεται από τη γραμμή εντολών του λογιστικού γραφείου."
          />
        </div>
      )}

      {/* Πίνακας */}
      {!loading && !error && total > 0 && (
        <>
          {items.length === 0 ? (
            <div className="mt-2 flex items-center gap-2 rounded-card border border-attention-100 bg-attention-50 px-4 py-3 text-sm text-attention-700">
                          <SearchX className="h-4 w-4 shrink-0" aria-hidden="true" />
                          Δεν βρέθηκαν αποτελέσματα για τα τρέχοντα φίλτρα. Δοκιμάστε άλλη
                          αναζήτηση ή αφαιρέστε κάποιο φίλτρο.
                        </div>
          ) : (
            <>
              <TableContainer subtitle={`Σελίδα ${page} από ${totalPages} — εμφανίζονται οι εγγραφές ${items.length} από ${total}.`}>
                              <THead>
                                <tr>
                                  <Th>Επωνυμία</Th>
                                  <Th>ΑΦΜ</Th>
                                  <Th>Νομική μορφή</Th>
                                  <Th>Κατάσταση</Th>
                                  <Th>Δείκτης Προσοχής</Th>
                                  <Th>Ετοιμότητα Ελέγχου</Th>
                                  <Th>Τελευταία ενημέρωση</Th>
                                </tr>
                              </THead>
                <tbody className="divide-y divide-slate-100">
                  {items.map((company) => (
                    <tr
                      key={company.id}
                      onClick={() => router.push(`/companies/${company.id}`)}
                      className="group cursor-pointer transition hover:bg-slate-50"
                    >
                      <Td className="max-w-56">
                        <Link
                          href={`/companies/${company.id}`}
                          className="block truncate font-medium text-ink transition group-hover:text-brand-700 group-focus-within:text-brand-700"
                        >
                          {company.legal_name}
                        </Link>
                        {company.trade_name && (
                          <p className="truncate text-2xs text-ink-muted">{company.trade_name}</p>
                        )}
                      </Td>
                      <Td className="whitespace-nowrap text-ink-soft">{company.tax_id}</Td>
                      <Td className="max-w-48 text-ink-soft">
                        <span className="line-clamp-2">{company.legal_form ?? "—"}</span>
                      </Td>
                      <Td className="whitespace-nowrap">
                        <CompanyStatusBadge status={company.status} />
                      </Td>
                      <Td className="whitespace-nowrap">
                        <div className="flex items-center gap-2">
                          <RiskBadge level={company.risk_level} score={company.risk_score} />
                        </div>
                      </Td>
                      <Td className="whitespace-nowrap text-ink-soft">
                        {company.audit_readiness_score !== null
                          ? `${company.audit_readiness_score}/100`
                          : "—"}
                      </Td>
                      <Td className="whitespace-nowrap text-2xs text-ink-muted">
                        {formatDate(company.updated_at)}
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </TableContainer>

              <Pagination
                page={page}
                totalPages={totalPages}
                totalItems={total}
                pageSize={PAGE_SIZE}
                onPageChange={setPage}
                label="επιχειρήσεις"
              />
            </>
          )}
        </>
      )}
    </div>
  );
}