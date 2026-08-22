# Sample data — ΣΥΝΘΕΤΙΚΆ (synthetic) demonstration data
#
> WARNING: All values in this directory are FAKE. Tax IDs look structurally
> plausible but do not correspond to real legal entities. No real customer,
> personal, or AADE data is ever committed to this repository.

Files define the draft import contracts (Phase 2 importers will consume them):

| File                | Content                                    | Draft columns                                                            |
|---------------------|--------------------------------------------|--------------------------------------------------------------------------|
| companies.csv       | πελάτες-επιχειρήσεις του γραφείου          | external_id, tax_id, legal_name, trade_name, legal_form, activity_codes, vat_regime, tax_office, status |
| invoices.csv        | παραστατικά από το (mock) ERP              | external_id, company_external_id, mark, uid, issuer_tax_id, receiver_tax_id, invoice_type, issue_date, net_amount, vat_amount, gross_amount, currency, classification_code, status |
| mydata_records.csv  | εγγραφές myDATA (mock ΑΑΔΕ)               | mark, uid, company_external_id, record_type, issue_date, issuer_tax_id, receiver_tax_id, net_amount, vat_amount, gross_amount, classification |
| transactions.csv    | λογιστικές συναλλαγές από το (mock) ERP    | external_id, company_external_id, transaction_type, date, amount, vat_amount, counterparty_tax_id, category, reference |

Uses: loader unit tests, import pipeline development, demo scenario
(`DEMO ΒΙΟΜΗΧΑΝΙΚΗ Α.Ε.` in companies.csv). Amounts are EUR. Dates are
yyyy-mm-dd. Greek text is UTF-8. EMPTY = null.