"""Explicit financial/history slice; never promote incomplete task traces."""
import numpy as np

from .frontiers import need
from .oracle import audit, audit_journal


def check(packet, request):
    financial = audit("G03", packet, request)
    journal = audit_journal(packet.result.native, request)
    h = packet.result.observation_history
    need(h.header["complete"] is True and not any(h.header["issues"]), "complete history")
    b = h.buffers
    clocks, kinds = b["clocks"], b["kinds"]
    need(clocks.shape[1] == 4 and len(kinds) == len(clocks)
         and tuple(clocks[0]) == (0,)*4 and kinds[0] == 0
         and tuple(clocks[-1]) == (100,)*4 and kinds[-1] == 5,
         "opening and full-horizon closing")
    for name, values in b.items():
        need(type(values) is np.ndarray and not values.flags.writeable, "immutable history " + name)
        native = getattr(packet.result.native.observation_history, name)
        need(native.dtype == values.dtype and np.array_equal(native, values.reshape(-1)),
             "native/public history parity " + name)
    opening = {c: tuple(v) for account, c, v in request.financial.opening_balances if account == 0}
    ops = list(journal["operations"])
    states = [opening] + [journal["operations"][op] for op in ops]
    atimes = [-1] + [journal["operation_clocks"][op][1] for op in ops]
    previous = 0
    for i, clock in enumerate(clocks):
        at = int(clock[0])
        need(tuple(clock) == (at,)*4 and (i == 0 or at >= int(clocks[i-1, 0])), "history clocks")
        begin, end = map(int, b["wallet_offsets"][i:i+2])
        need(end-begin == 2 and tuple(map(tuple, b["wallet_keys"][begin:end])) == ((0, 0), (0, 1)),
             "history wallet identities")
        wallet = {c: tuple(map(int, v)) for (_, c), v in zip(b["wallet_keys"][begin:end],
                   b["wallet_counts"][begin:end], strict=True)}
        possible = [j for j, state in enumerate(states) if j >= previous and state == wallet
                    and atimes[j] <= at and (j == len(ops) or atimes[j+1] >= at)]
        need(possible, "history matches available monotone journal prefix")
        previous = min(possible)
        nav = sum(wallet[0][:3]) + 100*sum(wallet[1][:3])
        need(b["valid"][i] and b["account_valid"][i] and b["flow_counts"][i] == 0
             and b["nav"][i] == b["account_nav"][i] == nav, "history NAV from explicit fixed FX")
    need(previous == len(ops) and packet.result.native.nav == 2002,
         "terminal mark and all later release postings")
    need(set(request.financial.observation_plan.grid_times) <= set(map(int, clocks[:, 0])),
         "all requested grid times retained")
    return dict(status="PASS_MATCHED_G03_FINANCIAL_FRONTIER_HISTORY_SLICE",
        financial=financial, samples=len(clocks), terminal_nav=2002,
        whole_packet_qualified=False, remaining="algorithm/command/trace full matching, all-event lineage and failure bounds")
