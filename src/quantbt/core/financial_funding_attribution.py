"""Attribute native paid funding counts; no execution, rate PnL or source minting.

This is a fact projection, not a before-execution witness, a full account
reconciliation or an economic action-completion authority.
"""

from bisect import bisect_left, bisect_right
from dataclasses import dataclass, field
import hashlib
import json

from .financial_outcome_pages import FinancialAuditPagesV1
from .financial_position_episodes import (
    FinancialEpisodeProjectionV1,
    FinancialPositionFillV1,
    _signed,
    _unsigned,
    project_financial_position_episodes,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable


def _digest(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def _sha(value):
    if (
        type(value) is not str
        or len(value) != 64
        or any(c not in "0123456789abcdef" for c in value)
    ):
        raise OutcomeInvalid("exact funding fact digest required")


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialCarryChronologyV1:
    flat: tuple[int, ...]
    visited: int
    closing_ns: int
    identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, "identity", _digest(self._payload()))

    def _payload(self):
        return dict(
            schema="quantbt.financial.carry_chronology.v1",
            flat=self.flat,
            visited=self.visited,
            closing_ns=self.closing_ns,
        )

    def _fields(self):
        _unsigned(self.visited, "visited carry events")
        _signed(self.closing_ns, "carry observation horizon")
        if type(self) is not FinancialCarryChronologyV1 or type(self.flat) is not tuple:
            raise OutcomeInvalid("exact immutable carry chronology required")
        if self.visited > 200_000:
            raise OutcomeUnavailable("carry chronology exceeds bounded population")
        if len(self.flat) != 9 * self.visited:
            raise OutcomeUnavailable("complete nine-column carry trace is not retained")
        seen, previous = set(), None
        for start in range(0, len(self.flat), 9):
            row = self.flat[start : start + 9]
            for value in row:
                _signed(value, "recorded carry trace cell")
            event = row[0] & ((1 << 64) - 1)
            if event in seen or not row[1] <= row[2] <= self.closing_ns:
                raise OutcomeInvalid("duplicate carry event or inconsistent clocks")
            if previous is not None and row[2] < previous:
                raise OutcomeInvalid("carry trace availability order is inconsistent")
            if (
                not -1 <= row[3] < 1 << 32
                or not -1 <= row[4] < 1 << 16
                or not 0 <= row[8] <= 4
            ):
                raise OutcomeInvalid(
                    "carry trace owner/currency/disposition is invalid"
                )
            seen.add(event)
            previous = row[2]

    def validate(self):
        self._fields()
        if type(self.identity) is not str or self.identity != _digest(self._payload()):
            raise OutcomeInvalid("carry chronology content identity mismatch")

    def rows(self):
        self.validate()
        return tuple(
            dict(
                event_id=self.flat[i] & ((1 << 64) - 1),
                economic_at=self.flat[i + 1],
                available_at=self.flat[i + 2],
                account=None if self.flat[i + 3] == -1 else self.flat[i + 3],
                currency=None if self.flat[i + 4] == -1 else self.flat[i + 4],
                eligible_lots=self.flat[i + 5],
                amount_count=self.flat[i + 6],
                requested_lots=self.flat[i + 7],
                disposition=self.flat[i + 8],
            )
            for i in range(0, len(self.flat), 9)
        )

    def to_metadata(self):
        self.validate()
        return dict(
            self._payload(),
            identity=self.identity,
            authority="RECORDED_CARRY_CLOCKS_NOT_EXECUTED_SOURCE_OR_ACTION_BINDING",
        )

    def __reduce__(self):
        self.validate()
        return _restore_chronology, (
            self.flat,
            self.visited,
            self.closing_ns,
            self.identity,
        )


def _restore_chronology(flat, visited, closing, identity):
    value = FinancialCarryChronologyV1(flat=flat, visited=visited, closing_ns=closing)
    if type(identity) is not str or value.identity != identity:
        raise OutcomeInvalid("transported carry chronology identity mismatch")
    return value


@dataclass(frozen=True, slots=True, kw_only=True)
class FinancialFundingAttributionV1:
    pages_identity: str
    projection_identity: str
    chronology_identity: str
    account: int
    currency: int
    episode_amounts: tuple[tuple[str, int], ...]
    payments: tuple[tuple[int, int, str | None, int, int], ...]
    identity: str = field(init=False)

    def __post_init__(self):
        self._fields()
        object.__setattr__(self, "identity", _digest(self._payload()))

    def _payload(self):
        return dict(
            schema="quantbt.financial.funding_attribution.v1",
            pages_identity=self.pages_identity,
            projection_identity=self.projection_identity,
            chronology_identity=self.chronology_identity,
            account=self.account,
            currency=self.currency,
            episode_amounts=self.episode_amounts,
            payments=self.payments,
        )

    def _fields(self):
        if type(self) is not FinancialFundingAttributionV1:
            raise OutcomeInvalid("exact financial funding attribution required")
        for value in (
            self.pages_identity,
            self.projection_identity,
            self.chronology_identity,
        ):
            _sha(value)
        _unsigned(self.account, "funding account", 32)
        _unsigned(self.currency, "funding currency", 16)
        if type(self.episode_amounts) is not tuple or type(self.payments) is not tuple:
            raise OutcomeInvalid("immutable funding episode/payment tuples required")
        amounts, totals, ids, entitlements = {}, {}, set(), set()
        for row in self.episode_amounts:
            if (
                type(row) is not tuple
                or len(row) != 2
                or type(row[0]) is not str
                or not row[0]
                or row[0] in amounts
            ):
                raise OutcomeInvalid("unique immutable funding episode amount required")
            if type(row[1]) is not int:
                raise OutcomeInvalid("exact aggregate episode funding count required")
            amounts[row[0]], totals[row[0]] = row[1], 0
        for row in self.payments:
            if type(row) is not tuple or len(row) != 5:
                raise OutcomeInvalid("exact funding payment membership required")
            payment, entitlement, trade, amount, revision = row
            _unsigned(payment, "funding payment")
            _unsigned(entitlement, "funding entitlement")
            _signed(amount, "native funding amount")
            _unsigned(revision, "funding revision", 32)
            if (
                payment in ids
                or entitlement in entitlements
                or trade is not None
                and (type(trade) is not str or trade not in amounts)
            ):
                raise OutcomeInvalid("duplicate or foreign funding membership")
            if trade is None and amount != 0:
                raise OutcomeInvalid("nonzero funding cannot lack an entitled episode")
            if trade is not None:
                totals[trade] += amount
            ids.add(payment)
            entitlements.add(entitlement)
        if totals != amounts:
            raise OutcomeInvalid(
                "episode funding differs from complete native payments"
            )

    def validate(self):
        self._fields()
        if type(self.identity) is not str or self.identity != _digest(self._payload()):
            raise OutcomeInvalid("funding attribution content identity mismatch")

    @property
    def funding_count(self):
        self.validate()
        return sum(row[3] for row in self.payments)

    def to_metadata(self):
        self.validate()
        return dict(
            self._payload(),
            identity=self.identity,
            funding_count=self.funding_count,
            correction_membership="FINAL_NATIVE_PAYMENT_VINTAGE_NOT_PER_CORRECTION_EVENT_TARGET",
            authority="NATIVE_FUNDING_FACT_PROJECTION_NOT_EXECUTED_SOURCE_OR_ACTION_BINDING",
        )

    def __reduce__(self):
        self.validate()
        return _restore_attribution, (self._payload(), self.identity)


def _restore_attribution(payload, identity):
    values = dict(payload)
    if values.pop("schema", None) != "quantbt.financial.funding_attribution.v1":
        raise OutcomeInvalid("transported funding attribution schema mismatch")
    value = FinancialFundingAttributionV1(**values)
    if type(identity) is not str or value.identity != identity:
        raise OutcomeInvalid("transported funding attribution identity mismatch")
    return value


def _facts(pages, fills, projection, chronology):
    if (
        type(pages) is not FinancialAuditPagesV1
        or type(chronology) is not FinancialCarryChronologyV1
    ):
        raise OutcomeInvalid(
            "typed complete native pages and carry chronology required"
        )
    pages.validate()
    chronology.validate()
    header = pages.metadata()
    if (
        header["financial_status"] != "COMPLETE"
        or header["groups"]["carry_package"]["status"] != "COMPLETE"
    ):
        raise OutcomeUnavailable("complete financial and carry audit required")
    if chronology.closing_ns != header["requested_as_of"]:
        raise OutcomeInvalid("funding chronology horizon mismatch")
    accounts, currencies = (
        pages.rows("account.plan_accounts"),
        pages.rows("account.plan_currencies"),
    )
    if len(accounts) != 1 or len(currencies) != 1:
        raise OutcomeUnavailable(
            "one physical funding account/native currency required"
        )
    account, currency = accounts[0]["account"], currencies[0]["currency"]
    instruments = pages.rows("account.plan_instruments")
    if any(
        row["product"] != "Linear" or row["settlement"] != currency
        for row in instruments
    ):
        raise OutcomeUnavailable(
            "funding requires declared same-currency Linear instruments"
        )
    instrument_ids = {row["instrument"] for row in instruments}
    if len(instrument_ids) != len(instruments):
        raise OutcomeInvalid("duplicate funding instrument definition")
    opening = pages.rows("account.opening_positions")
    if any(row["lots"] for row in opening):
        raise OutcomeUnavailable(
            "funding episode attribution requires full flat-opening lifetime"
        )
    if any(
        row["account"] != account or row["instrument"] not in instrument_ids
        for row in opening
    ):
        raise OutcomeInvalid("opening funding baseline has a foreign owner/instrument")
    if type(projection) is not FinancialEpisodeProjectionV1 or type(fills) is not tuple:
        raise OutcomeInvalid(
            "typed native episode projection and immutable fills required"
        )
    projection.validate()
    if any(
        type(fill) is not FinancialPositionFillV1
        or (fill.account, fill.currency) != (account, currency)
        for fill in fills
    ):
        raise OutcomeInvalid("funding fill owner/currency differs from recorded scope")
    expected = project_financial_position_episodes(
        fills,
        currency=currency,
        opening_ns=header["declared_opening_at"],
        closing_ns=header["requested_as_of"],
        opening_positions=tuple(
            (
                row["account"],
                row["instrument"],
                row["lots"],
                row["realized_native_count"],
            )
            for row in opening
        ),
    )
    if projection != expected:
        raise OutcomeInvalid(
            "funding projection differs from actual native fill population"
        )
    operations = pages.rows("account.operations")
    known = {}
    for row in operations:
        if row["parent_row"] is not None or row["kind"] not in {
            "PositionFill",
            "Reserve",
            "Release",
            "SettledCashflow",
        }:
            raise OutcomeUnavailable(
                "funding needs original fill/cash roots, not restated or other lifecycle effects"
            )
        if row["kind"] == "SettledCashflow" and row["channel"] != "Funding":
            raise OutcomeUnavailable("other cash channels are not funding")
        if row["operation_id"] in known:
            raise OutcomeInvalid("duplicate funding-scope operation ID")
        known[row["operation_id"]] = row
    _joined_fills(pages, header, fills, known, account, currency)
    if any(fill.instrument not in instrument_ids for fill in fills) or any(
        row["instrument"] not in instrument_ids
        for row in pages.rows("carry.entitlements")
    ):
        raise OutcomeInvalid("funding references an undefined native instrument")
    return header, account, currency, known


def _joined_fills(pages, header, fills, known, account, currency):
    postings = pages.rows("account.position_postings")
    actual = {key: row for key, row in known.items() if row["kind"] == "PositionFill"}
    count = header["original_nonzero_fill_count"]
    if count is None:
        raise OutcomeUnavailable("original fill population is unmeasured")
    if len(postings) != len(fills) or len(actual) != len(fills) or count != len(fills):
        raise OutcomeInvalid("funding requires every original nonzero fill/posting")
    fees = {}
    for row in pages.rows("account.fees"):
        fees.setdefault(row["operation_row"], []).append(
            (row["currency"], row["count"], row["source_id"])
        )
    for fill, posting in zip(fills, postings, strict=True):
        if type(fill) is not FinancialPositionFillV1:
            raise OutcomeInvalid("exact recorded native funding fill required")
        fill.validate()
        op = actual.get(fill.operation_id)
        if op is None:
            raise OutcomeInvalid("funding fill lacks its original financial operation")
        fields = (
            "operation_id",
            "source_event_id",
            "account",
            "instrument",
            "economic_at",
            "available_at",
        )
        if any(
            getattr(fill, name) != op[name] or posting[name] != op[name]
            for name in fields
        ):
            raise OutcomeInvalid("funding fill/operation/posting identity mismatch")
        if (fill.account, fill.currency) != (
            account,
            currency,
        ) or fill.after_lots - fill.before_lots != op["lots"]:
            raise OutcomeInvalid("funding fill owner/currency/actual lots mismatch")
        if any(
            getattr(fill, name) != posting[key]
            for name, key in (
                ("before_lots", "before_lots"),
                ("after_lots", "after_lots"),
                ("before_realized_count", "before_realized_native_count"),
                ("after_realized_count", "after_realized_native_count"),
            )
        ):
            raise OutcomeInvalid("funding fill differs from native position deltas")
        if fill.fees != tuple(fees.get(op["row"], ())):
            raise OutcomeInvalid("funding fill fee membership mismatch")


def _position_prefixes(fills, dispatch):
    positions, active, groups = {}, {}, {}
    for fill in fills:
        key = fill.account, fill.instrument
        before, after = fill.before_lots, fill.after_lots
        if before != positions.get(key, 0):
            raise OutcomeInvalid("funding position prefix is discontinuous")
        if after == 0:
            active[key] = None
        elif before == 0 or (before > 0) != (after > 0):
            active[key] = (
                f"financial:{fill.account}:{fill.instrument}:{fill.operation_id}"
            )
        groups.setdefault(key, []).append(
            (fill.economic_at, fill.available_at, after, active[key],
             dispatch.ordinals[fill.operation_id] if dispatch is not None else None)
        )
        positions[key] = after
    return {
        key: (tuple(row[0] for row in rows), tuple(row[1] for row in rows), rows,
              tuple(row[4] for row in rows) if dispatch is not None else ())
        for key, rows in groups.items()
    }


def _fixing_offset(group, row, dispatch):
    if group is None:
        return -1
    economic, available, _, ordinals = group
    before = bisect_left(economic, row['economic_at'])
    visible = bisect_right(available, row['available_at'])
    if dispatch is None:
        return min(before, visible) - 1
    through = bisect_right(economic, row['economic_at'])
    fixing = dispatch.fixing(row, same_tick=before != through)
    visible = min(visible, bisect_left(ordinals, fixing.ordinal))
    if fixing.anchor_ordinal is not None:
        known_at_anchor = max(bisect_left(available, fixing.economic_at),
                              bisect_right(ordinals, fixing.anchor_ordinal))
        visible = min(visible, known_at_anchor)
    return min(through if fixing.includes_economic_tick else before, visible) - 1


def _trace(rows, event, account, currency, eligible, requested):
    row = rows.get(event)
    if row is None:
        raise OutcomeUnavailable("funding event economic/availability clock is missing")
    if (
        row["account"],
        row["currency"],
        row["eligible_lots"],
        row["requested_lots"],
        row["disposition"],
    ) != (account, currency, eligible, requested, 0):
        raise OutcomeInvalid("funding event owner/exposure/disposition mismatch")
    return row


def _cash(pages, known, trace, payments, account, currency):
    funding = {
        key: row for key, row in known.items() if row["kind"] == "SettledCashflow"
    }
    changes = {key: 0 for key in funding}
    posting_counts = dict.fromkeys(funding, 0)
    for row in pages.rows("account.cash_postings"):
        op = funding.get(row["operation_id"])
        if op is None:
            continue
        if (
            any(
                row[name] != op[name]
                for name in (
                    "source_event_id",
                    "economic_at",
                    "available_at",
                    "account",
                    "currency",
                )
            )
            or row["bucket"] != "Available"
        ):
            raise OutcomeInvalid("funding cash journal owner/clock/bucket mismatch")
        changes[op["operation_id"]] += row["after_count"] - row["before_count"]
        posting_counts[op["operation_id"]] += 1
    funding_rows = {row["row"] for row in funding.values()}
    if any(
        row["count"] and row["operation_row"] in funding_rows
        for row in pages.rows("account.fees")
    ):
        raise OutcomeUnavailable("funding-event fees require separate cost membership")
    payment_by_id = {row["payment_id"]: row for row in payments}
    entitlement_ids = {
        row["entitlement_id"] for row in pages.rows("carry.entitlements")
    }
    cash_events = set()
    for key, op in funding.items():
        if posting_counts[key] > 1 or op["count"] != 0 and posting_counts[key] != 1:
            raise OutcomeInvalid("funding cash root needs its unique native posting")
        # CarrySession.operation records the original carry event explicitly here;
        # source_event_id instead identifies the resulting financial operation.
        row = trace.get(op["correlation_id"])
        if row is None:
            raise OutcomeUnavailable(
                "funding cash operation lacks retained carry clock"
            )
        event = op["correlation_id"]
        if event in cash_events or event in entitlement_ids:
            raise OutcomeInvalid(
                "funding cash event is duplicated or is only an entitlement"
            )
        cash_events.add(event)
        payment = payment_by_id.get(event)
        if payment is not None and (
            op["revision"] > payment["revision"]
            or op["revision"] == payment["revision"]
            and op["count"] != payment["amount"]
        ):
            raise OutcomeInvalid(
                "funding payment cash and final native vintage disagree"
            )
        if (
            op["account"],
            op["currency"],
            row["account"],
            row["currency"],
            row["amount_count"],
            row["disposition"],
            row["economic_at"],
            row["available_at"],
            changes[key],
        ) != (
            account,
            currency,
            account,
            currency,
            op["count"],
            0,
            op["economic_at"],
            op["available_at"],
            op["count"],
        ):
            raise OutcomeInvalid(
                "native funding operation/trace/cash amounts do not reconcile"
            )
    total = sum(row["count"] for row in funding.values())
    if any(
        trace[event]["amount_count"] != 0 and event not in cash_events
        for event in payment_by_id
    ):
        raise OutcomeInvalid(
            "nonzero original funding payment lacks its cash operation"
        )
    if total != sum(row["amount"] for row in payments):
        raise OutcomeInvalid(
            "complete native funding payments differ from Funding-channel cash"
        )


def attribute_financial_funding(pages, fills, projection, chronology, *, clock=None):
    """Join native final payment vintages to entitled episodes in O((F+E) log F)."""
    header, account, currency, known = _facts(pages, fills, projection, chronology)
    trace = {row["event_id"]: row for row in chronology.rows()}
    episodes = {row.trade_id: row for row in projection.episodes}
    amounts = dict.fromkeys(episodes, 0)
    if clock is not None:
        from .financial_funding_dispatch import FundingDispatch
        dispatch = FundingDispatch(clock)
    else:
        dispatch = None
    prefixes = _position_prefixes(fills, dispatch)
    entitlements, owners = pages.rows("carry.entitlements"), {}
    for entitlement in entitlements:
        event = entitlement["entitlement_id"]
        if event in owners or entitlement["account"] != account:
            raise OutcomeInvalid("duplicate or foreign funding entitlement")
        if not entitlement["paid"]:
            raise OutcomeUnavailable(
                "unpaid funding entitlement is not a settled episode cost"
            )
        row = _trace(
            trace,
            event,
            account,
            currency,
            entitlement["lots"],
            entitlement["requested_lots"],
        )
        if (
            row["amount_count"] != 0
            or row["economic_at"] < header["declared_opening_at"]
        ):
            raise OutcomeInvalid("funding entitlement amount/opening boundary mismatch")
        group = prefixes.get((account, entitlement["instrument"]))
        offset = _fixing_offset(group, row, dispatch)
        lots, owner = (0, None) if offset < 0 else group[2][offset][2:4]
        if lots != entitlement["lots"]:
            raise OutcomeInvalid(
                "funding eligible lots differ from actual pre-boundary inventory"
            )
        if lots and (
            owner not in episodes
            or episodes[owner].instrument != entitlement["instrument"]
            or (episodes[owner].side == "long") != (lots > 0)
        ):
            raise OutcomeUnavailable(
                "historical funding episode membership is ambiguous"
            )
        owners[event] = entitlement, row, owner
    payments, selected, seen, payment_ids = (
        pages.rows("carry.funding_payments"),
        [],
        set(),
        set(),
    )
    for payment in payments:
        event, entitlement_id = payment["payment_id"], payment["entitlement"]
        if (
            entitlement_id not in owners
            or entitlement_id in seen
            or event in payment_ids
            or event in owners
        ):
            raise OutcomeInvalid("duplicate or unmatched native funding payment")
        entitlement, boundary, owner = owners[entitlement_id]
        row = _trace(
            trace,
            event,
            account,
            currency,
            entitlement["lots"],
            entitlement["requested_lots"],
        )
        if (
            row["available_at"] < boundary["available_at"]
            or row["economic_at"] < boundary["economic_at"]
        ):
            raise OutcomeInvalid("funding payment precedes its entitlement")
        if payment["revision"] == 0 and row["amount_count"] != payment["amount"]:
            raise OutcomeInvalid("original native funding payment amount mismatch")
        if owner is None and payment["amount"] != 0:
            raise OutcomeInvalid("nonzero funding without entitled inventory")
        if owner is not None:
            amounts[owner] += payment["amount"]
        selected.append(
            (event, entitlement_id, owner, payment["amount"], payment["revision"])
        )
        seen.add(entitlement_id)
        payment_ids.add(event)
    if seen != set(owners):
        raise OutcomeInvalid("paid funding entitlement lacks its unique native payment")
    _cash(pages, known, trace, payments, account, currency)
    return FinancialFundingAttributionV1(
        pages_identity=pages.identity,
        projection_identity=_digest(projection.to_metadata()),
        chronology_identity=chronology.identity,
        account=account,
        currency=currency,
        episode_amounts=tuple(amounts.items()),
        payments=tuple(selected),
    )
