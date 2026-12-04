# Native V6 transfer fees across currencies and owners

The preceding core admitted fee-free native transfer claims. It rejected a
transfer with a recorded fee even though the native engine supported the
booking. The isolated control reproduced the refusal before execution.

The V6 reducer now joins the transfer principal postings to the native claim
and the separate fee postings to the sender and original fee currency.
Settlement credits only the delivered principal to the recipient. The
associated charges use the historical FX quote known when each fee posts.
The shared transfer receipt continues to gate both participating actions.

The control opens with 100 reporting units and 100 foreign units in each
account. The first owner initiates a foreign transfer of 30. The second owner
settles 10 and retains the outstanding 20. The third owner returns the 20,
then both accounts convert their remaining foreign cash through native fills.
The successor values the settled principal at the inherited FX quote of 3.
The initial and settlement fee fixings use 2 and 3 respectively. The return
fee is booked directly in the reporting currency.

| Audited fact | Isolated and pooled cross gross result |
|---|---:|
| Effective reporting-currency transfer fees | 2 + 6 + 3 = 11 |
| External action capital at settlement | −30 and +30 |
| Final reporting-currency cash, Alpha and Beta | 539 and 641 |
| Closed-action PnL, Alpha and Beta | 269 and 311 |
| Closed-action aggregate PnL, all fees and win rate | 580, 18 and 100% |
| Available cash at scope start 29, valued in reporting currency | 908 |

The durable control restores an imported owner while the return receipt is
still pending. It supplies two additional conversion fills and receives
reports at 36, 40 and 41. The restored account books zero new position
fills. The same native library and checkpoint format apply.

Source passed all 30 selected tests. The direct wheel and the wheel rebuilt
from sdist each passed both margin cases. The fresh-process checkpoints and
sealed prefixes are kept losslessly compressed with both stored and original
byte hashes. The build and test scratch paths are absent after host checks.

The verified contract uses disjoint physical action scopes, explicit
native transfer fees and original FX authority. General corrections to
transfers, shared strategy/package ownership, other imported obligations
and broad native margin, partial, async, FX and hedge remain open. The older
Rust boundary lacks evidence. Nautilus remains opt-in for owned stops.
OHLC and OLHC are declared simulation paths. CI and release await approval.
[Structured result](imported_transfer_fx_fees_result.json)
