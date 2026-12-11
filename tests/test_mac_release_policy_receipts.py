"""MAC capital callbacks see received facts while native matching owns actual postings."""

from dataclasses import dataclass, replace
import json

from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import CapitalIntent
from quantbt.core.carry import CarryBundle, CarryEvent

from tests.test_mac_p09_native_reference import ENTITLEMENT_ID, PAYMENT_ID, _limit
from tests.test_mac_p11_joint import A_ENTRY, B_ENTRY, B_EXIT, ClockedAlpha, _inputs, _opportunity, _qualified_request
from tests.test_mac_p11_joint import dynamic_request


@dataclass(frozen=True)
class PolicyFrame:
    at: int
    decision: int
    frontier: int | str
    available: int
    headroom: int | None
    margin: tuple[tuple[str, int], ...]
    pending: tuple[str, ...]
    claims: tuple[tuple[str, int], ...]
    holds: tuple[tuple[tuple[str, int], int], ...]
    version: int


class RecordingPolicy:
    def __init__(self, frames, *, fund_b):
        self.frames = frames
        self.fund_b = fund_b

    def on_capital_frontier(self, context):
        resources, capital = context.resources, context.capital
        at = context.received_at
        self.frames.append(PolicyFrame(
            at, context.decision_id, resources.frontier_id, resources.available_count,
            resources.headroom_count, resources.owner_margin, resources.pending_owner,
            tuple(sorted(capital.claims.items())), tuple(sorted(capital.holds.items())), capital.version,
        ))
        if at == 2 and not capital.claims["a"]:
            return (CapitalIntent("fund-a", "grant", "a", 150),)
        if (self.fund_b and at in (8, 10) and not capital.claims["b"]
                and dict(resources.owner_margin).get("a", 0) > 60):
            return (CapitalIntent(f"fund-b-{at}", "grant", "b", 100),)
        return ()

    def snapshot_state(self):
        return b"policy-observes-current-claims"

    def restore_state(self, state):
        assert state == b"policy-observes-current-claims"


class ReceiptAlpha(ClockedAlpha):
    def __init__(self, symbol, schedule, reports):
        super().__init__(symbol, schedule)
        self.account_reports = reports

    def on_order_event(self, context):
        view = context.observations
        self.account_reports.append((context.received_at, tuple(
            (*map(int, ids), *map(int, clocks))
            for ids, clocks in zip(
                view.received_account_report_ids.reshape(-1, 2),
                view.received_account_report_times.reshape(-1, 3),
                strict=True,
            )
        )))
        return super().on_order_event(context)

    def snapshot_state(self):
        return json.dumps(self.submitted, separators=(",", ":")).encode("ascii")

    def restore_state(self, state):
        self.submitted = [tuple(row) for row in json.loads(state)]


def _request(*, executable_lots, decision_times, carry=(), with_b=False):
    base = dynamic_request().financial
    orders = base.order_bundle
    opportunities = (replace(orders.opportunities[0], lots=executable_lots),)
    if with_b:
        opportunities += (
            _opportunity(21, at=12, symbol=1, side=1, price=100, lots=1),
            _opportunity(22, at=14, symbol=1, side=1, price=100, lots=1),
        )
    return _qualified_request(replace(
        base, carry_bundle=CarryBundle(carry),
        order_bundle=replace(orders, opportunities=opportunities, decision_times=decision_times),
    ))


def _run(native, *, order_lots=4, fund_b=False, checkpoint_at=None):
    frames = []
    actors = {"a": [], "b": []}
    reports = {"a": [], "b": []}
    a_commands = {2: _limit(A_ENTRY, side=1, lots=order_lots, price=100)}
    b_commands = {
        at: replace(_limit(order, side=1, lots=1, price=100), symbol=1)
        for at, order in ((8, B_ENTRY), (11, B_EXIT))
    } if fund_b else {}

    def create(name, symbol, schedule):
        def build(params):
            assert not params
            actor = ReceiptAlpha(symbol, schedule, reports[name])
            actors[name].append(actor)
            return actor
        return build

    def policy(params):
        assert not params
        return RecordingPolicy(frames, fund_b=fund_b)

    clocks = (("a", (2,)), ("b", tuple(b_commands)))
    spec, registry, market = _inputs(native, clocks, create("a", 0, a_commands), create("b", 1, b_commands), policy)
    endpoint = QuantBTEndpoint.alpha_portfolio(registry=registry, market=market, spec=spec)
    if checkpoint_at is None:
        result = endpoint.backtest()
    else:
        with endpoint.begin() as owner:
            while (frontier := owner.advance()) is not None and frontier.received_at < checkpoint_at:
                pass
            assert frontier is not None and frontier.received_at == checkpoint_at
            checkpoint = owner.checkpoint()
        with endpoint.begin(checkpoint=checkpoint) as restored:
            while restored.advance() is not None:
                pass
            result = restored.finish()
    return result, frames, actors, reports


def _at(frames, timestamp):
    matching = [frame for frame in frames if frame.at == timestamp]
    assert matching, timestamp
    return matching


def _money(frames, timestamp):
    return {
        (frame.available, frame.headroom, frame.margin, frame.pending)
        for frame in _at(frames, timestamp)
    }


def _fills(result):
    return [
        (row["correlation_id"], row["instrument"], row["economic_at"], row["lots"], row["price"])
        for row in result.native_result.financial_audit_page("account.operations", 0)["rows"]
        if row["kind"] == "PositionFill" and row["parent_row"] is None
    ]


def test_mac_policy_fill_size_cannot_fund_other_book_before_native_report():
    runs = {
        lots: _run(_request(executable_lots=lots, decision_times=(2, 8, 9, 11), with_b=True),
                   order_lots=5, fund_b=True)
        for lots in (2, 4)
    }
    low, low_frames, low_actors, _ = runs[2]
    high, high_frames, high_actors, _ = runs[4]
    assert [row for row in low_frames if row.at < 10] == [row for row in high_frames if row.at < 10]
    assert _money(low_frames, 8) == {(990, 1000, (("a", 0), ("b", 0)), ())}
    for lots, frames, actors in ((2, low_frames, low_actors), (4, high_frames, high_actors)):
        a, = actors["a"]
        assert [(at, known) for at, known, _ in a.views if at < 10] == [(2, 0), (7, 0)]
        assert [(at, known) for at, known, _ in a.views if at == 10] == [(10, lots)]
        assert all(dict(row.margin)["a"] == 20 * lots for row in _at(frames, 10))
        assert all(dict(row.claims)["b"] == 0 for row in _at(frames, 8))

    for result in (low, high):
        decisions = {row.action_key: row for row in result.capital_decisions}
        denied = decisions[f"native-order-{B_ENTRY}-{B_ENTRY}"]
        assert (denied.status, denied.accepted_count) == ("REJECTED", 0)
        assert "fund-b-8" not in decisions
    assert low.capital.claims == {"a": 150, "b": 0}
    assert high.capital.claims == {"a": 150, "b": 100}
    grant, = [row for row in high.capital_decisions if row.action_key == "fund-b-10"]
    assert (grant.accepted_count, grant.frontier_id) == (100, _at(high_frames, 10)[0].frontier)
    assert _fills(low) == [(A_ENTRY, 0, 7, 2, "100")]
    assert _fills(high) == [(A_ENTRY, 0, 7, 4, "100"), (B_EXIT, 1, 14, 1, "100")]


def _funding_request(rate):
    funding = dynamic_request().financial.carry_bundle.events
    fixing, bill = funding
    mark = CarryEvent(490, "mark", (0, 1000), 9, 9, 590, 0, reference="110")
    return _request(
        executable_lots=4, decision_times=(2, 8, 11, 13, 15, 17),
        carry=(mark, fixing, replace(bill, rate=rate)),
    )


def _assert_funding_delivery(result, frames, reports, amount):
    assert _fills(result) == [(A_ENTRY, 0, 7, 4, "100")]
    assert result.alpha("a").net_lots == {0: 4} and result.alpha("a").funding_count == -amount
    assert result.alpha("b").funding_count == 0 and not result.capital.holds
    assert result.nav == 1038 - amount
    rows = result.native_result.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert rows == [{"payment_id": PAYMENT_ID, "entitlement": ENTITLEMENT_ID, "amount": -amount, "revision": 0}]
    assert all(not frame.holds and not frame.pending for frame in frames if frame.at >= 11)
    assert _money(frames, 13) == {(998, 950, (("a", 88), ("b", 0)), ())}
    assert _money(frames, 15) == {(998, 950, (("a", 88), ("b", 0)), ())}
    received = {(at, row) for at, rows in reports["a"] for row in rows}
    assert received
    assert all(at >= 16 and row[1:] == (PAYMENT_ID, 11, 11, 16) for at, row in received)
    assert len({row[0] for _, row in received}) == 1
    assert any(at == 16 for at, _ in received)
    assert all(not rows for _, rows in reports["b"])
    for at in (16, 17):
        assert _money(frames, at) == {(998 - amount, 950 - amount, (("a", 88), ("b", 0)), ())}


def test_mac_policy_cash_only_funding_receipt_is_causal_across_cold_restore():
    small, small_frames, _, small_reports = _run(_funding_request("0.01"))
    large, large_frames, _, large_reports = _run(_funding_request("0.02"))
    restored, restored_frames, _, restored_reports = _run(_funding_request("0.02"), checkpoint_at=13)
    assert [row for row in small_frames if row.at < 16] == [row for row in large_frames if row.at < 16]
    _assert_funding_delivery(small, small_frames, small_reports, 4)
    _assert_funding_delivery(large, large_frames, large_reports, 8)
    _assert_funding_delivery(restored, restored_frames, restored_reports, 8)
    assert large_frames == restored_frames and large_reports == restored_reports
    assert large.capital_decisions == restored.capital_decisions
    for section in ("account.operations", "account.fees", "account.terminal_balances", "carry.funding_payments"):
        assert large.native_result.financial_audit_page(section, 0)["rows"] == (
            restored.native_result.financial_audit_page(section, 0)["rows"]
        )


def test_mac_policy_mark_vintages_follow_received_authority_and_keep_newer_source():
    # Both marks publish at t12 in native order, but their receipt order is reversed.
    older = CarryEvent(490, "mark", (0, 1000), 11, 12, 590, 0, reference="90", received_at=18)
    newer = CarryEvent(491, "mark", (0, 1000), 12, 12, 590, 1, reference="110",
                       received_at=15, microstep=1, revision=1)
    request = _request(executable_lots=4, decision_times=(2, 13, 14, 16, 19),
                       carry=(older, newer))
    result, frames, _, _ = _run(request)
    assert _fills(result) == [(A_ENTRY, 0, 7, 4, "100")]
    assert result.nav == 1038
    assert _money(frames, 13) == _money(frames, 14) == {(998, 918, (("a", 80), ("b", 0)), ())}
    assert _money(frames, 16) == _money(frames, 19) == {(998, 950, (("a", 88), ("b", 0)), ())}
