# Imported direct expiry claim corrections

The `/128` native financial route accepted an explicit raw correction
of a modeled linear expiry. The V6 action plan refused the same request.
In the checked account books, an original expiry of 16 revised to 8.
A prior payment of 5 left a receivable of 3. A prior payment of 16
left a payable of 8.

The V6 recorded route now binds the raw correction, original native
fill, actual product authorization, generated claim restatement and
signed bucket postings. The successor carries the complete account
report at its original receive time, including both the correcting
and derived operations. The sealed state retains the original money
already paid. The inherited claim and pending client projection are
reconciled independently at the new owner.

| Control | Literal result |
| --- | --- |
| Part-paid receivable | Original payment 5, revised total 8, remaining receivable 3, final payment 3. |
| Paid claim becomes a payable | Original payment 16, revised total 8, remaining payable 8, repayment 8. |
| Correction or receipt pending at the cut | Both margin profiles finish with account cash 106 and 92, fees 3, funding cost 2 and net PnL −2. The original correction reaches the client at 28. |
| Payment received first | Payment report arrives at 27 and correction at 28 through two sealed owner changes. The carried client view matches the uninterrupted stream at each callback. |
| Missing authorization or altered receipt | Native admission refuses the unauthorized repricing. The sealed import refuses a receipt whose derived claim operation is absent. |

The foreign-currency control changes the FX quote from 2 to 3 after
funding. The book retains the funding cost of 2 foreign units at the
original fixing, which reports as 4. After the signed claim correction
and actual conversion, the two accounts hold 418 and 382 in reporting
currency. Both margin profiles report net PnL 200 and fees 3.

## Local qualification

Thirteen focused source cases and all 230 direct wheel regression cases
passed, including mixed claim, funding and FX in both margin profiles.
The direct and rebuilt sdist wheels have identical bytes. The rebuilt
wheel's separate offline installation, RECORD checks and isolated import
took 6.32 seconds. The regression
used one sealed installation with two workers. Separate processes
restored three current checkpoints and a saved `/128` checkpoint. The adapter
and native factory rejected the new receipt authority with the older
native wheel. Rust passed 1,095 tests with 12 ignored. The module
ownership check passed.

Cleanup confirmed 11 temporary roots absent
and verified 1,931 retained hashes.
The native compiler scratch used 301,342,720 bytes.
The two identical wheel paths share one copy and recovered
2,387,968 bytes of duplicate allocation.

## Scope

The qualified contract is the audited Rust V6 recorded profile for
direct modeled linear expiry corrections with the necessary native
journal and actual product authorization. General outcome lineage,
durable restore, arbitrary partial liquidity and wider margin, async,
FX and hedge composition remain open. Historical Rust still lacks the
original boundary evidence. Nautilus is opt-in for owned stops. OHLC
and OLHC are declared simulation paths. Q121-16.7 and 16.8 remain open.
CI and release await approval.
[Structured result](imported_direct_claim_corrections_result.json).
