"""Reconstruct signed inventory, fee wallet and FX transfer outcomes from inputs."""

from reconcile_536_542 import _leaves, _mutate


def gtc(p):
    refresh = 31 if p["fx_refreshed"] else 45
    amended = p["amend_at"] >= refresh
    matched = refresh <= 35
    terminal = "Filled" if matched else "Canceled"
    trades = [("a", 10, 2), ("b", 20, -3)]
    if matched:
        trades.extend([("c", 30, -2 + int(amended)), ("d", 40, -2)])
    net = sum(q for _, _, q in trades[1:])
    return dict(
        raw_row_count=len(trades),
        raw_total_abs_lots=2 - net,
        r30_kinds=["Accepted", "Amended" if amended else "Rejected", terminal],
        r40_kinds=["Accepted", terminal],
        sym1_filled_lots=-net - 3,
        wallet_0_0_avail=p["credit"] + 1 - 2 * (len(trades) - 2),
        wallet_0_0_res=0,
        wallet_0_1_avail=70 - 3,
        fills=[dict(owner=a, order_id=o, signed_lots=q) for a, o, q in trades],
    )


def wallet(p):
    # Economic availability uses the bill and its delta, independent of delivery.
    spendable = p["tokens"] + 1 - (2 - 1)
    take = spendable >= 3
    trades = [(10, 3, 1, -1)]
    if take:
        trades.append((11, 99, 1, 3))
    trades.append((10, 3, 2, -2))
    return dict(
        raw_row_count=len(trades),
        raw_total_lots=3 + int(take),
        ioc_filled=take,
        final_c3_avail=p["tokens"] - 1 - sum(f for _, _, _, f in trades),
        final_c3_res=0,
        fills=[dict(order_id=i, px=px, lots=q, fee_c3=f) for i, px, q, f in trades],
    )


def transfer(p):
    fee = 3 + p["fee_shift"]
    # Currency 1 claims returned to owner 0, then sold at the execution price.
    cash = [108 - fee, 92]
    units = [67 + 20, 110]
    final = [c + q * 5 - 1 for c, q in zip(cash, units, strict=True)]
    basis = 100 + 100 * 2
    flows = [-10, 10]
    nets = [v - basis - c * 3 for v, c in zip(final, flows, strict=True)]
    fees = [3 + fee, 4]
    return dict(
        pre_restore_bals=[[v, 0] for v in (cash[0], units[0], cash[1], units[1])],
        action_nets=nets,
        action_cap=[{"0": 0, "1": c} for c in flows],
        action_fees=[{"0": fees[0], "1": 3}, {"0": fees[1], "1": 0}],
        group_values=[2.0, float(sum(nets)), float(sum(fees) + 1 * 2 + 2 * 3), 1.0],
        fee701_fix_at=15,
        fee701_rep=2,
        fee702_fix_at=22,
        fee702_rep=6,
        fee702_qid=790,
        term_bals=[[v, 0] for v in (final[0], 0, final[1], 0)],
        eligible_units=final,
        pool_eligible=sum(final) if p["cross"] else -1,
    )


def validate(expected, got):
    observed = dict(_leaves(got))
    for path, value in _leaves(expected):
        other = observed.get(path)
        if type(other) is not type(value) or other != value:
            raise ValueError(path)
    if got != expected:
        raise ValueError("structure")


def review(i, rows):
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    calc, size = {543: (gtc, 16), 544: (wallet, 18), 545: (transfer, 16)}[i]
    changed = mislabeled = 0
    cases = set()
    for row in rows:
        if "_h1a_" not in row["test_id"]:
            continue
        params = row["params"]
        cases.add(tuple(sorted(params.items())))
        expected = calc(params)
        got = row["got"].copy()
        if i == 543:
            # The historical label selects orders 30/40. Both add to a short.
            legacy = got.pop("exits")
            assert legacy == expected["fills"][2:]
            mislabeled += len(legacy)
        if i == 545:
            cursor = row["branch_evidence"]["root_cursor"]
            assert cursor == dict(
                root_advanced=[],
                pre_ops=[703],
                term_advanced=[params["returned_at"] + 6, 34 + 6, 35 + 6],
            )
        validate(expected, got)
        for path, _ in _leaves(got):
            # No comparison uses the submitted expected value.
            try:
                validate(expected, _mutate(got, path))
            except ValueError as error:
                assert error.args == (path,), error.args
                changed += 1
            else:
                raise AssertionError(path)
    assert len(cases) == size
    return dict(rows=size, changes_detected=changed, excluded_exit_labels=mislabeled)
