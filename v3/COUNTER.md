# Offline counter v6.0

Existing catalog, shared/private workspaces, bilingual alphabet navigation, supplier costs, imports, exports, password-protected edits, and update foundation remain intact.

The counter stores a draft and completed receipt ledger in two new IndexedDB stores (version 2; existing snapshot store preserved). Closing a sale uses one read-write transaction to append the immutable receipt and clear the draft. Monetary calculations use integer LYD millimes (1/1000 LYD). Each line snapshots its item, unit, actual price, source and reference date; the operator must confirm unit and actual price, even when suggested from a catalog. Cash and change are records only. No patient or prescription data is needed. Receipts are device-local, do not modify inventory or shared prices, and can be exported as UTF-8 CSV/JSON or an individual text record. CSV repeats receipt totals per line: group by receipt_id before totaling. IDs support later idempotent reconciliation, but no computer POS integration or import/restore of receipts is implemented yet. Keep regular exports; uninstalling or clearing app storage destroys local records.

Release remains publish:false pending permanent signing, browser and Android checks. Test-only APKs must not be distributed as production.
