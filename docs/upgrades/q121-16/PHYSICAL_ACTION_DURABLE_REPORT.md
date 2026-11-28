# Durable native V6 physical action receipts

The original stream registry refused V6 before execution. The same original
native owner, without V6 membership, recorded an exact working reduction
correction and restored pending receipts in both margin laws. The new
routing binds V6 in the existing native root before the first event and
checks each admitted request. The existing restore witness checks root
membership. A modified action ID cannot restore the checkpoint.

Both independent controls use disjoint physical accounts and one settlement
currency. Alpha's corrected cash is 92. Beta's cash is 105. Receipt 31
closes Beta and the delayed correction receipt 32 closes Alpha. An actual
finalized result at 24 has both actions open. Finalization at 35 gives
two closed actions, net −3, effective fees 6, and win rate 50%. Selecting
the inclusive interval [32, 35] gives Alpha alone, net −8 and fee 3.

| Stream observation | Actual new fills | Inherited fills at restore | Receipt facts |
| --- | ---: | ---: | --- |
| 5 | 3 | 0 | Two original raw opening fills and one original order fill |
| 8 | 0 | 3 | Correction commits and the original client feedback starts |
| 24 | 3 | 3 | Both accounts flat. Alpha correction and Beta exit feedback remain pending |
| 35 | 0 | 6 | Actual client feedback dispatches at 31 and 32 |

At every fresh restore, the opaque caller state matches the full 1 MiB
original. A later append must preserve the committed input roster. A
request that drops the roster is refused and leaves the stream state
unchanged. The proper 35 request extends the knowledge horizon only.
Action statistics stay unavailable on an unfinalized result. A finalized
empty root can retain action membership before the first order and report
zero closed actions.

This qualifies the named static recorded-order stream, physical V6 action
membership, and corrected single-currency accounting under both margin
laws. General imported ownership, package and venue-owned async,
multi-currency FX/product combinations, arbitrary native execution and
hedge liquidation remain OPEN.

## Local qualification and custody

Source, installed wheel and wheel rebuilt from sdist each pass 3,319 strict
regressions and 37 maintained native cases. The unchanged native wheel
has 1,035 verified Rust tests and 12 ignored. Cold readback checks 30
candidate and eight original books, with 24 fresh restores, 90 inherited
fill observations and zero restarted owners or replayed fills. Original
physical executions include 54 fills, including the deliberately separate
early-finalized branch. Two smoke stops and a disk admission stop remain
recorded. The successful checks send the complete original input roster.

Exact cleanup removed 37,380,464 logical bytes of scratch
and 16,971,034 logical bytes from inactive previous core
extractions. Original wheels, admitted books and the current installed
consumers remain available. The inherited custody gaps retain OPEN status.
