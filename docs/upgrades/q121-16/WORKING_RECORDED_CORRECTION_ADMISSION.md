# Same-quantity recorded correction on a working native spot order /46

Use the audited Rust orders endpoint and explicit recorded execution source.
Preserve an original working-order refusal with actual prior ledger and
reservation. Retain a distinct accepted after-cancel correction comparator.
An initial comparator with an unbounded sell instrument remains retained as
an incomplete attempt. The complete comparator uses declared ticks 1–1,000.

Author a buy limit for three lots at 100 with a per-lot fee. The first
recorded fill spends 101 at 5 and leaves available 697 with reserve 202 for
two more lots. Price and fee correction at available time 8 revises the
first lot to 97 and fee 2, creating a cash credit of 2 while leaving reserve
202. A second buy at 98, fee 1, leaves available 701 and reserve 101. The
cancel at 23 returns the remaining 101. The final two-lot sale at 105,
fee 2, leaves cash 1,010, gross price PnL +15, fees 5 and net +10.

The exact correction must retain its first fill source and original audit,
publish price and fee in revised audit, and preserve the native live
reservation before commit. A same-shaped working quantity revision must
still refuse atomically. Original report receipt at 11 and corrected
receipt at 14 must present the original and new available cash,
respectively. A fresh process restores the exact 1 MiB caller and one
original inherited fill. Two suffix fills are the only new matcher work.

Use the explicit `order_recorded_working_spot_correction_v1` capability on
the exact local native wheel. One offline native build, core wheel/sdist
build and one serial test worker. Bound the retained result at 256 MiB
and disposable scratch at 640 MiB with an actual 5 GiB free-space
floor plus remaining budget. Preserve original returns and missing
boundaries, all archives, native source, installed current targets and
offline dependencies. The exact inactive
`working-recorded-correction-46/scratch` is the cleanup target.
CI, release and default promotion await approval.
