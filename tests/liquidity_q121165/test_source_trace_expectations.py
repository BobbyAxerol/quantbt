"""Independent literal arithmetic only; never native or matching conformance.

Run with unittest discovery, without pytest collection or a QuantBT import.
Historical ignored receipts are deliberately NOT inputs to these tests.
"""

import copy
import json
from decimal import Decimal, localcontext
from pathlib import Path
import unittest


FIXTURE = (Path(__file__).resolve().parents[2] / "docs" / "upgrades" /
           "q121-16-5" / "parent_package_expected_traces.json")
ZERO = Decimal("0")


def number(value):
    if not isinstance(value, str):
        raise AssertionError("amount must be a Decimal string")
    result = Decimal(value)
    if not result.is_finite():
        raise AssertionError("nonfinite amount")
    return result


def equal(actual, expected, label):
    if actual != expected:
        raise AssertionError(f"{label}: {actual!r} != {expected!r}")


def require(condition, label):
    if not condition:
        raise AssertionError(label)


def unique_fills(case):
    """An identical received execution retry is not another economic fill."""
    seen = {}
    for fill in case["fills"]:
        old = seen.setdefault(fill[0], fill)
        equal(old, fill, "conflicting execution identity")
    return list(seen.values())


def validate_case(case):
    with localcontext() as context:
        context.prec = 60
        _validate_case(case)


def _validate_case(case):
    orders = {row[0]: row for row in case["orders"]}
    equal(len(orders), len(case["orders"]), "unique order identities")
    opening = {asset: number(amount) for asset, amount in case["opening"].items()}
    fills = unique_fills(case)
    cancels = case["cancels"]
    for order in orders.values():
        require(order[4] in (-1, 1), "signed side")
        require(number(order[5]) > ZERO, "positive requested amount")
        require(order[3] in opening, "asset in opening")
        require(order[7] is None or order[7] in opening, "reserve asset in opening")
    for fill in fills:
        _, identity, economic, available, received, quantity, price, fee = fill
        order = orders[identity]
        require(all(type(t) is int for t in (economic, available, received)), "integer ns")
        require(order[9] <= economic <= available <= received, "fill clock frontier")
        require(number(quantity) > ZERO and number(price) > ZERO, "positive fill")
        equal(number(fee), ZERO, "explicit zero-fee scope")
        for cancel in cancels:
            if cancel["order"] == identity and cancel["outcome"] == "canceled":
                require(economic < cancel["effective_at"], "fill at/after cancel effectiveness")

    previous = None
    for snapshot in case["snapshots"]:
        at = snapshot["at"]
        require(type(at) is int and (previous is None or previous < at), "ordered ns checkpoints")
        previous = at
        state = {row[0]: row for row in snapshot["orders"]}
        equal(len(state), len(snapshot["orders"]), "unique checkpoint orders")
        equal(set(state), {key for key, order in orders.items() if order[9] <= at},
              "all submitted orders retained")
        physical_filled = {key: ZERO for key in orders}
        known_filled = {key: ZERO for key in orders}
        settled = dict(opening)
        for fill in fills:
            _, identity, economic, _, received, quantity, price, fee = fill
            order = orders[identity]
            quantity, price, fee = number(quantity), number(price), number(fee)
            if economic <= at:
                physical_filled[identity] += quantity
                settled[order[3]] += quantity * order[4]
                if order[3] != "H":
                    settled["Q"] -= quantity * price * order[4]
                settled["Q"] -= fee
            if received <= at:
                known_filled[identity] += quantity
        reserved = {asset: ZERO for asset in opening}
        for identity, row in state.items():
            order = orders[identity]
            _, filled, known_live, physical_live, pending, terminal = row
            filled, known_live, physical_live, terminal = map(
                number, (filled, known_live, physical_live, terminal))
            require(type(pending) is bool, "pending cancel boolean")
            require(min(filled, known_live, physical_live, terminal) >= ZERO,
                    "nonnegative order partition")
            equal(filled, known_filled[identity], "received cumulative fill")
            equal(filled + known_live + terminal, number(order[5]), "order conservation")
            require(physical_filled[identity] <= number(order[5]), "no physical overfill")
            require(known_filled[identity] <= physical_filled[identity], "knowledge cannot lead truth")
            for cancel in cancels:
                if cancel["order"] != identity:
                    continue
                requested, received = cancel["requested_at"], cancel["received_at"]
                require(requested <= received, "cancel receipt clock")
                if requested <= at < received:
                    require(pending, "cancel pending commitment not silently removed")
                    equal(known_live, number(order[5]) - filled, "pending leaves retained")
                if cancel["outcome"] == "canceled":
                    effective = cancel["effective_at"]
                    require(requested <= effective <= received, "cancel effective clock")
                    if at >= effective:
                        equal(physical_live, ZERO, "effective cancellation releases physical leaves")
                    if at >= received:
                        equal(known_live, ZERO, "received cancellation releases actor leaves")
                elif at >= received:
                    equal(physical_live, number(order[5]) - physical_filled[identity],
                          "rejected cancel preserves physical leaves")
                    equal(known_live, number(order[5]) - filled,
                          "rejected cancel preserves actor leaves")
            if order[7] is not None:
                reserved[order[7]] += physical_live * number(order[8])
        equal(set(snapshot["ledger"]), set(opening), "all ledger assets")
        for asset, amounts in snapshot["ledger"].items():
            balance, reserve, available = map(number, amounts)
            equal(balance, settled[asset], f"{asset} fill-ledger conservation")
            equal(reserve, reserved[asset], f"{asset} reference reserve")
            equal(available, balance - reserve, f"{asset} reference available")
            if asset != "H":
                require(available >= ZERO, "no physical spot/cash overspend")

        entries = [row for key, row in state.items()
                   if orders[key][1:3] == ["algorithm", "entry"]]
        target, filled, commitment, unissued, terminal = map(number, snapshot["budget"])
        equal(filled, sum((number(row[1]) for row in entries), ZERO), "parent known fills")
        equal(commitment, sum((number(row[2]) for row in entries), ZERO), "parent commitments")
        require(min(target, filled, commitment, unissued, terminal) >= ZERO, "parent nonnegative")
        equal(target, filled + commitment + unissued + terminal, "original parent conservation")
        if "exit" in snapshot:
            exits = [row for key, row in state.items()
                     if orders[key][1] == "algorithm" and orders[key][2] in ("tp", "stop")]
            exit_filled = sum((number(row[1]) for row in exits), ZERO)
            exit_commitment = sum((number(row[2]) for row in exits), ZERO)
            stop_commitment = sum((number(row[2]) for row in exits
                                   if orders[row[0]][2] == "stop"), ZERO)
            activated, triggered = snapshot["protection"]
            opened = filled - exit_filled
            free = opened - exit_commitment
            require(opened >= ZERO and free >= ZERO, "no protection overcommit/oversell")
            waiting = max(opened - stop_commitment, ZERO) if activated and triggered else ZERO
            equal(list(map(number, snapshot["exit"])),
                  [exit_filled, exit_commitment, opened, free, waiting], "protection arithmetic")
        if "risk" in snapshot:
            assets = case["factor_assets"]
            target = number(case["risk_target"])
            actual = sum((settled[asset] for asset in assets), ZERO) - target
            known = sum((opening[asset] for asset in assets), ZERO) - target
            for identity, quantity in known_filled.items():
                order = orders[identity]
                if order[3] in assets:
                    known += quantity * order[4]
            working = sum((number(row[2]) * orders[key][4] for key, row in state.items()
                           if orders[key][2] == "hedge"), ZERO)
            equal(list(map(number, snapshot["risk"])), [actual, known, known + working],
                  "actual/known/projected residual are distinct")

    if "liquidity" in case:
        for asset, values in case["liquidity"].items():
            initial, consumed, remaining = (number(values[key]) for key in
                                            ("initial", "consumed", "remaining"))
            actual = sum((number(fill[5]) for fill in fills if orders[fill[1]][3] == asset), ZERO)
            equal(consumed, actual, "shared liquidity consumed once")
            equal(initial, consumed + remaining, "shared liquidity conservation")
            require(remaining >= ZERO, "accessible depth bound")
    if "matched" in case:
        matched = case["matched"]
        target, actual, remaining = (number(matched[key]) for key in ("target", "actual", "remaining"))
        equal(target, actual + remaining, "matched parent conservation")
        equal(actual / target, number(matched["completion"]), "matched completion")
        for asset, ratio in matched["ratios"].items():
            signed = sum((number(fill[5]) * orders[fill[1]][4] for fill in fills
                          if orders[fill[1]][1] == "package" and orders[fill[1]][3] == asset), ZERO)
            equal(signed, actual * number(ratio), "matched signed leg ratio")
    if "residual_intervals" in case:
        integral = ZERO
        for start, end, residual in case["residual_intervals"]:
            require(end > start, "positive residual interval")
            actual = sum((opening[asset] for asset in case["factor_assets"]), ZERO)
            for fill in fills:
                order = orders[fill[1]]
                if fill[2] <= start and order[3] in case["factor_assets"]:
                    actual += number(fill[5]) * order[4]
            equal(actual - number(case["risk_target"]), number(residual), "physical interval risk")
            integral += abs(number(residual)) * Decimal(end - start) / Decimal("1000000000")
        equal(integral, number(case["absolute_residual_seconds"]), "BASE seconds, not ns")


class SourceTraceExpectations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = json.loads(FIXTURE.read_text(encoding="ascii"))
        cls.cases = {case["id"]: case for case in cls.data["cases"]}

    def test_literal_roster_and_scope(self):
        self.assertEqual(set(self.cases), {f"P{i:02d}" for i in range(1, 13)} |
                         {f"C{i:02d}" for i in range(1, 7)})
        self.assertEqual(sum(case["group"] == "parent" for case in self.cases.values()), 12)
        self.assertEqual(sum(case["group"] == "composition" for case in self.cases.values()), 6)
        self.assertFalse(self.data["scope"]["nested_algorithm_package_legs"])
        self.assertEqual(self.data["scope"]["native_runs_authorized"], 0)
        self.assertEqual(self.data["scope"]["nonzero_base_fee_protection"], "UNSUPPORTED_GUARD_RETAINED")
        self.assertFalse(self.data["run_reconciliation"]["new_native_proof"])
        self.assertEqual(self.data["run_reconciliation"]["missing_direct_cell_tuples"], 9)

    def test_all_literal_checkpoints(self):
        for identity, case in self.cases.items():
            with self.subTest(case=identity):
                validate_case(case)

    def test_fill_and_trigger_oco_are_distinct(self):
        self.assertEqual(self.cases["P01"]["oco"], "fill")
        self.assertEqual(self.cases["P01"]["cancels"], [])
        self.assertEqual(self.cases["P03"]["oco"], "trigger")
        self.assertEqual(self.cases["P03"]["cancels"][0]["requested_at"], 4)
        self.assertFalse(any(row[1] == "s" for row in self.cases["P03"]["fills"]))

    def test_identical_execution_retry_is_not_a_second_fill(self):
        case = copy.deepcopy(self.cases["P07"])
        case["fills"].append(copy.deepcopy(case["fills"][1]))
        validate_case(case)

    def test_residual_clock_is_nanoseconds(self):
        self.assertEqual(number(self.cases["C05"]["absolute_residual_seconds"]),
                         Decimal("0.000000027"))
        validate_case(self.cases["C05"])

    def corrupt(self, identity, change):
        case = copy.deepcopy(self.cases[identity])
        change(case)
        with self.assertRaises(AssertionError):
            validate_case(case)

    def test_negative_parent_target_reused(self):
        self.corrupt("P07", lambda c: c["snapshots"][1]["budget"].__setitem__(3, "3"))

    def test_negative_pending_cancel_released_early(self):
        self.corrupt("P09", lambda c: c["snapshots"][0]["orders"][0].__setitem__(2, "0"))

    def test_negative_rejected_cancel_erases_leaves(self):
        self.corrupt("P06", lambda c: c["snapshots"][0]["orders"][1].__setitem__(3, "0"))

    def test_negative_reference_cash_reserve(self):
        self.corrupt("C02", lambda c: c["snapshots"][0]["ledger"]["Q"].__setitem__(1, "0"))

    def test_negative_phantom_rollback_of_committed_fill(self):
        self.corrupt("C03", lambda c: c["snapshots"][0]["ledger"]["A"].__setitem__(0, "0"))

    def test_negative_conflicting_duplicate_execution(self):
        def change(case):
            duplicate = copy.deepcopy(case["fills"][0])
            duplicate[5] = "2"
            case["fills"].append(duplicate)
        self.corrupt("P07", change)

    def test_negative_fill_at_cancel_boundary(self):
        self.corrupt("P08", lambda c: c["fills"].append(
            ["bad", "e2", 30, 30, 32, "1", "100", "0"]))

    def test_negative_future_fill_knowledge(self):
        self.corrupt("P10", lambda c: c["snapshots"][0]["orders"][0].__setitem__(1, "3"))

    def test_negative_oversold_protection(self):
        self.corrupt("P01", lambda c: c["snapshots"][0]["orders"][2].__setitem__(2, "7"))

    def test_negative_matched_parent_falsely_complete(self):
        self.corrupt("C04", lambda c: c["matched"].__setitem__("remaining", "0"))

    def test_negative_shared_depth_replenished(self):
        self.corrupt("C01", lambda c: c["liquidity"]["A"].__setitem__("remaining", "3"))

    def test_negative_projected_risk_reported_as_actual(self):
        self.corrupt("C05", lambda c: c["snapshots"][0]["risk"].__setitem__(0, "0"))

    def test_negative_nanoseconds_mislabeled_as_seconds(self):
        self.corrupt("C05", lambda c: c.__setitem__("absolute_residual_seconds", "27"))

    def test_negative_nonfinite_or_float_amount(self):
        for value in ("NaN", "Infinity", 0.5):
            with self.subTest(value=value), self.assertRaises(AssertionError):
                number(value)


if __name__ == "__main__":
    unittest.main()
