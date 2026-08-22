# Rules — ENCOMM Accounting Intelligence

## Status: Phase 1 declares the approach; no rules are implemented yet.

Accounting and tax checks are **deterministic, versioned rules** — never LLM
prompt logic (blueprint §12). The LLM may explain, summarize, and propose,
but it never invents rules or evidence.

## Planned rule catalogue (from the blueprint, for later phases)

| Code      | Name                                  | Condition (summary)                           | Severity |
|-----------|---------------------------------------|-----------------------------------------------|----------|
| RECON-001 | ERP invoice missing from myDATA       | ERP invoice exists, no myDATA match after grace period | HIGH |
| VAT-002   | VAT mismatch                          | `abs(erp.vat - mydata.vat) > tolerance`       | HIGH |
| DOC-001   | Missing supporting document           | Transaction requires a document, none linked  | MEDIUM |
| ANOM-001  | Monthly expense anomaly               | current month expenses > baseline + threshold·std | MEDIUM/HIGH |

Every rule will carry: `code`, `name`, `description`, `category`, `severity`,
`enabled`, `version`, `effective_from/to`, `config` — and every finding
produced by a rule must include **evidence** (concrete ids, amounts, dates).

## Risk engine (blueprint §13)

Deterministic and composable: critical +20, high +10, medium +4, low +1;
unresolved age >7d +3, >30d +8; 3+ independent anomaly categories +10;
cap 100. Bands live in `packages/domain/encomm_domain/risk.py`
(0–29 healthy, 30–49 attention, 50–74 high, 75–100 critical). A score means
"how much human attention the file needs", never "tax violation".

## Guardrails

- No invented AADE rules/regulatory facts (never hardcode into LLM prompts).
- No production tax rule without accountant validation.
- Rule activation from regulatory input requires human approval.
- Every pre-audit run persists its scoring breakdown (which rule, how many
  points, with which evidence, when).