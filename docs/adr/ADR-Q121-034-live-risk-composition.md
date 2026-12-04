# ADR-Q121-034: Compose committed native risk prices with modeled execution

Status: scoped source/installed tests passed; terminal custody pending. No general acceptance or default change.

Extend the existing financial order risk source with an explicit V2contract.
It consumes only actual committed carry mark/FX observations and retains their
economic/available clocks, revisions and both source/risk age limits. Profiles,
collateral rules and due obligations remain explicit native policies. Existing
native accounts, matcher, reservations, financial ledger and reporting own all
execution and money; no second account, matcher or Python valuation is added.

V1remains frozen to its ordinary modeled envelope. V2supports the existing
ordinary, depth liquidity, package and algorithm routes under gross profiles,
with obligations/absolute liquidity horizons. It does not convert recorded
facts into matching, infer managed-product/scenario/factor marks, execute planner
intentions as fills or synthesize missing FX. Unsupported contracts still fail.

Use a distinct V2setup ID and a directed initialization graph: order config,
price-source config, liquidity/algorithm config, package config, then dependent
commands/events. Setup identity/dependency composition is part of causality;
removing input refusals alone is insufficient. Preserve existing valid V1paths.

Physical account identities retain their economics. A cross netting account
pools actual capital and positions; isolated strategy accounts do not borrow
one another's cash. Separate same-instrument hedge inventory under general shared
margin remains a required capability beyond this source composition change.

Qualification requires actual native money/matcher boundaries, independent
literal expectations, source/installed artifact joins and passive cold readback.
General outcome/restore/native margin/partial/async/FX/hedge and inherited
external custody gaps stay OPEN. No CI/release/push/default promotion.
