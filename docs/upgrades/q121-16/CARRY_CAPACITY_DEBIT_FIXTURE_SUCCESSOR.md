# Capacity Inventory - Debit Fixture Isolation

15 November2026UTC. Content-verification source passes159nodes, including the
coarse-timestamp overwrite test; the debit unit then fails because it calls the
runner-injected cumulative `spent` function instead of the original five-second
fixture ledger. The115.083657845second historical debit is correctly retained,
not a runtime accounting bug. One final static-parametrize node is unrun.

Fix only that unit to call the original captured function explicitly. Preserve
its preimage and the third FAIL. Reuse159executed PASS nodes only after proving
unchanged production/helper source and AST equality of every other fixture
function/import. Run the corrected debit unit plus the one unrun node; then
architecture and the original one read-only inventory when all gates PASS.

New lane04, unchanged20:38UTC/600second/read/RSS/output/combined-retention caps.
Carry all three old command/cleanup and diagnostic costs. This is not a financial
or inventory retry: no actual inventory/account has run. Exact broken synthetic
pytest links may be unlinked with the same host/target checks before lane03
cleanup. No helper/production/expected amount/threshold/output-cap change,
historical mutation, native/account/optimizer/build/network/CI/release.
