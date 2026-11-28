# Native chronological bar-stream trade outcomes /44

Use the existing Rust chronological V4/V5 callback controller, the committed
native event-outcome journal and the common memory-audit reporting path.
Require the complete original start-zero input scope with declared OHLC/OLHC
path, owned execution, explicit account currency and a retained fill ledger.
Keep order-ambiguity capture and explicit closeout policy reporting in
their existing contracts.

Establish the original refusal before any financial bar. Each current
lifetime saves a prefix and restores it in a separate process. Bind the
result to the final admitted market and all prior admission receipts. Use
the original caller packet digest and an exact 1 MiB caller. Retry each
input append idempotently. The audit read must withhold automatic outcomes
until the input is sealed. Validate input finalization, work counts, fill
population and the shape and identity of the admission chain.

Use three literal controls. The V4 partial limit fills 1 at 100 and 1 at 90
before an actual 2-lot exit at 120. Fee 4.30 and funding 1.10 give a closed
net of 44.60. A V4 OHLC entry at 95 cannot reuse the earlier 110 high.
The protected position exits at the next opening 105 with fee 2 and net 8.
A V5 OLHC close entry at 100 remains open at terminal close 120, with
equity 1,019 and no closed trade. Actual position episode and win-rate
evidence remain separate from action completion.

Use the exact Rust artifact from /42 and one offline core wheel/sdist
build. Use one worker under 256 MiB each for retained and reproducible
scratch with a 5 GiB free-space floor plus remaining budget. Read back
every original native and public report from each software target with
execution disabled. Preserve source, inputs, wheels, ledgers, retained
failures and checkpoints. Only this lane's inactive
`bar-stream-outcome-44/scratch` is admitted for removal. CI, release and
default promotion await approval.
