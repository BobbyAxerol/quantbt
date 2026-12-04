# Raw correction and order-fill authority reproduction

Source audit during product-fill-revision-16 finds a possible bypass: the
recorded-order path requires correction authorization and reconciles lifecycle,
while a raw financial Correction may target an order-owned committed fill.
Before declaring this a defect, freeze and run a new native integration control
using the existing real recorded fill/order/session and literal cash/quantity
observations. Three retention variants share the same financial contract.
No public accounts/strategy data/optimizer/producer is admitted by this baseline.

Expected invariant: raw Correction of an order-owned execution refuses before
financial mutation; authorized ObservedReport retains its existing reconciliation
path. Do not repair only cash or only filled counters, silently reopen a working
order, or invent an execution report. Preserve any original successful-but-
inconsistent return as failed evidence. If reproduced, add a focused guard on
the existing raw financial dispatcher and an explicit native capability so older
public readers cannot silently accept this combination. Ordinary independent
financial corrections with order callbacks remain possible through that guard.

This is within the owner's accounting/matcher/endpoint completion authority and
the current lane's raw-versus-recorded scope. Its existing one-worker/resource/
cleanup/retention/custody limits remain, no expansion or public replay. Freeze
actual public positive/negative controls separately before dispatch. NoCI/release.
