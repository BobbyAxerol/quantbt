# Native chronological callback streams within prepared source windows

Extend the existing Rust callback owner and its bar input controller. Use
fresh-flat capital starting at source bar 2, with audit memory retention,
owned static protection and explicitly declared OHLC or OLHC. Preserve the
absolute source clock for callbacks, commands and reporting. Use local
committed indices, prices and fill work in the existing native engine.

Observe source bar 2 and submit at 3. A limit buy at 95 on source bar 4
becomes eligible after the high of 110 on the OHLC path. The owned TP fills
at the next open of 106 on bar 5. The OLHC path crosses the entry before the
high and its TP can fill at 104.5 on bar 4. Exercise both V4 and V5 where
the scheduled limit is already resting. Include hostile price and funding
inputs before the financial window and a loaded but unadmitted right tail.
Check exact entry and exit cash, fees, positions and completed outcomes.

Save a durable checkpoint both before entry and after an existing fill.
Restore the complete 1 MiB caller state in fresh processes. Preserve clocks,
pending orders and original fill work. The suffix contributes only the
newly executed fills. Reject changed source prefixes and unadmitted bar
processing without moving the original boundary.

Compare source, wheel and wheel rebuilt from sdist against the identical
retained native wheel. Cold readback must disable all native owners.
Keep the earlier opening-guard, checkpoint and fixture failures.
Use one serial worker with a 5 GiB free-space reserve, a 100 MiB scratch
budget and a 160 MiB retained budget. Remove exact inactive scratch and
verify the sealed originals, installed artefacts and offline dependencies.
CI, release and default promotion await approval.
