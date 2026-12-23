"""Allocate same-instrument virtual targets around one native NET position."""
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256

from ..backends._financial_callback import RequestBoundOrders
from ..contracts._shared import ContractError, canonical_json, require_identifier, strict_json, timestamp_ns
from ..contracts.numeric import checked_count
from ..core.order_execution import OrderExecutionCommand
from .nav_targets import NettedNavBatchV1
from .netted_risk_attribution import NettedFillAllocationV1, funding_and_closeout_attribution, split_counts
from .order_feedback import received_order_reports


@dataclass(frozen=True, slots=True, kw_only=True)
class NettedTargetBatchV1:
    decision_at: int
    expires_at: int
    reference_ticks: int
    reference_received_at: int
    limit_ticks: int
    targets: tuple[tuple[str, int], ...]

    def __post_init__(self):
        for name in ("decision_at", "expires_at", "reference_received_at"):
            timestamp_ns(getattr(self, name), name)
        if not self.reference_received_at < self.decision_at < self.expires_at:
            raise ValueError("reference must precede netting decision and expiry")
        if min(checked_count(self.reference_ticks), checked_count(self.limit_ticks)) <= 0:
            raise ValueError("netting prices must use positive instrument ticks")
        if type(self.targets) is not tuple or not self.targets:
            raise TypeError("declare an immutable owner and target-lot tuple")
        names = []
        for row in self.targets:
            if type(row) is not tuple or len(row) != 2:
                raise TypeError("each netting target requires an immutable owner and lots pair")
            owner, lots = row
            require_identifier(owner, "owner")
            names.append(owner)
            checked_count(lots)
        if len(set(names)) != len(names):
            raise ValueError("each owner must have a distinct target")
        object.__setattr__(self, "targets", tuple(sorted(self.targets)))


@dataclass(frozen=True, slots=True)
class InternalLotTransferV1:
    seller: str
    buyer: str
    lots: int
    price_ticks: int
    decision_at: int
    decision_event_id: int | None = None
    callback_id: int | None = None


@dataclass(frozen=True, slots=True)
class NettedOwnerLotsV1:
    lots: int
    trade_value_tick_lots: int
    quote_fee_counts: int

    def gross_mark_pnl_tick_lots(self, mark_ticks):
        return self.trade_value_tick_lots + self.lots * checked_count(mark_ticks)


class NettedAlphaIntentsV1(RequestBoundOrders):
    """One target cohort driven by received fills on an existing native session.

    Internal transfers are attribution at a declared reference price, with no
    physical fill or fee. An IOC may fill only part of the remaining delta.
    A venue flip uses a reducing tranche and waits for acknowledged flatness
    before opening the opposite side.
    """

    def __init__(self, *, financial_request, account, symbol, opening, opening_mark_ticks,
                 gross_lot_cap, batches, first_order_id=200_000):
        from ..core.financial_hedge import hedge_setup
        from ..core.financial_transport import financial_component

        self._account, self._symbol = map(checked_count, (account, symbol))
        component = financial_component(financial_request)
        orders = component.order_bundle
        if (component.accounts != (self._account,) or component.admission != "model_proposal"
                or component.reporting_currency != 0 or len(component.currencies) != 1
                or orders is None or orders.initial_risk is None or hedge_setup(component)
                or tuple(row.method for row in orders.initial_risk.profiles) != ("gross",)):
            raise ValueError("same-instrument allocation requires one native linear quote NET account")
        binding = next((row for row in orders.instruments if row.symbol == self._symbol), None)
        if (binding is None or binding.kind != "position" or orders.algorithm_bundle is not None
                or orders.package_bundle is not None or orders.recorded_reports or orders.definition_events):
            raise ValueError("bind a static native linear definition and explicit target cohort")
        self._instrument = binding.instrument
        if sum(row.instrument == self._instrument and row.kind == "position" for row in orders.instruments) != 1:
            raise ValueError("bind exactly one order symbol to the netted native instrument")
        definition = component.instruments[self._instrument]
        if definition.product != "linear" or definition.settlement != 0:
            raise ValueError("virtual allocation uses one linear quote-settled physical position")
        self._quote_per_tick_lot = (Fraction(binding.price_quantum) * Fraction(definition.quantity_quantum)
                                    * Fraction(definition.multiplier))
        self._base = self._next = checked_count(first_order_id)
        self._sizing = {}
        self._request = financial_request
        self._bind_request(financial_request)
        events = () if component.carry_bundle is None else component.carry_bundle.events
        self._maintenance = self._bind_maintenance(events)
        fixings = {row.event_id for row in events if row.kind == "funding_entitlement"
                   and row.payload[:2] == (self._account, self._instrument)}
        payments = {row.event_id: row for row in events if row.kind == "funding_payment" and row.payload[0] in fixings}
        declared_wakes = set(orders.decision_times)
        if self._maintenance:
            declared_wakes.update(row.received_at for row in payments.values() if row.received_at is not None)
            declared_wakes.update(row.received_at for row in events if row.kind == "funding_correction"
                                  and row.payload[0] in payments and row.received_at is not None)
        self._retain_lots = bool(self._maintenance or fixings or component.retention == "audit")
        self._allocations = {}
        self._risk_interrupted = False
        self._maintenance_terminal = set()
        if any(row.command.symbol == self._symbol or row.command.order_id >= self._base
               or row.command.command_id >= self._base for row in orders.scheduled_commands):
            raise ValueError("scheduled commands overlap the netting symbol or order namespace")
        opening_mark = checked_count(opening_mark_ticks)
        self._opening_mark = opening_mark
        self._cap = checked_count(gross_lot_cap)
        if opening_mark <= 0 or self._cap <= 0:
            raise ValueError("netting needs positive quote mark and virtual gross limit")
        self._owners = tuple(sorted(opening))
        if not self._owners:
            raise ValueError("netting requires owners")
        self._opening = {owner: checked_count(opening[owner]) for owner in self._owners}
        self._books = {}
        for owner in self._owners:
            require_identifier(owner, "owner")
            lots = self._opening[owner]
            self._books[owner] = NettedOwnerLotsV1(lots, -lots * opening_mark, 0)
        physical_opening = sum(row[2] for row in component.opening_positions
                               if row[:2] == (self._account, self._instrument))
        if physical_opening != sum(row.lots for row in self._books.values()):
            raise ContractError("NETTING_POSITION_MISMATCH", "opening", "virtual opening must reconcile to native net lots")
        self._schedules = tuple(batches)
        self._at = {}
        for batch in self._schedules:
            if type(batch) not in (NettedTargetBatchV1, NettedNavBatchV1):
                raise TypeError("exact NettedTargetBatchV1 or NettedNavBatchV1 required")
            weighted = type(batch) is NettedNavBatchV1
            declared = batch.weights_bps if weighted else batch.targets
            if (batch.decision_at in self._at or batch.decision_at not in declared_wakes
                    or set(dict(declared)) != set(self._owners)):
                raise ValueError("each native decision must identify every bound virtual book")
            if not weighted and sum(abs(lots) for _, lots in batch.targets) > self._cap:
                raise ContractError("VIRTUAL_GROSS_CAP", "targets", "target cohort exceeds its gross lots limit")
            self._at[batch.decision_at] = batch
        if sum(abs(book.lots) for book in self._books.values()) > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "opening", "opening cohort exceeds its gross lots limit")
        self._binding = sha256(canonical_json({
            "schema": "quantbt.netted_alpha_intents.v2", "request": self._request_key, "account": account, "symbol": symbol,
            "instrument": asdict(binding), "product": asdict(definition), "opening": opening,
            "opening_mark": opening_mark, "gross_cap": self._cap,
            "batches": [asdict(row) for row in self._schedules], "first_order_id": first_order_id,
            **({"risk_attribution": [asdict(event) for event in events]} if self._retain_lots else {}),
        }).encode("ascii")).hexdigest()
        self._completed = set()
        self._batch = None
        self._pending = {}
        self._reductions_first = False
        self._outstanding = None
        self._filled = 0
        self._receipts = set()
        self._transfers = []

    @property
    def accounts(self):
        """Virtual attribution snapshots keyed by alpha ID."""
        return dict(self._books)

    @property
    def internal_transfers(self):
        return tuple(self._transfers)

    @property
    def outstanding_target_times(self):
        """Target slots that have yet to reach a native terminal disposition."""
        return tuple(sorted(self._at.keys() - self._completed))

    def needs_received_nav(self, at):
        return type(self._at.get(at)) is NettedNavBatchV1 and at not in self._completed

    @property
    def sizing_receipts(self):
        """Decision, delivered NAV (decimal display) and signed target lots."""
        return tuple((at, nav, self._at[at].resolve(float(nav), self._quote_per_tick_lot))
                     for at, nav in sorted(self._sizing.items()))

    @property
    def fill_allocations(self):
        if not self._retain_lots:
            raise ValueError("retain audit for complete virtual fill attribution")
        return tuple(self._allocations.values())

    def _bind_maintenance(self, events):
        from ..core.order_maintenance import BAR1M_DETECTION_KIND, KIND, validate_maintenance_check

        mandates = {}
        for event in events:
            if event.kind not in (KIND, BAR1M_DETECTION_KIND) or event.payload[:2] != (self._account, self._symbol):
                continue
            validate_maintenance_check(event)
            _, _, order, _, command, _, _ = event.payload[:7]
            existing = mandates.setdefault(order, (command, event.economic_at))
            if max(order, command) >= self._base or existing[0] != command:
                raise ValueError("maintenance uses its own order and command IDs below the actor namespace")
            mandates[order] = (command, min(existing[1], event.economic_at))
        return mandates

    def financial_attribution(self, result):
        """Project received virtual ownership onto the exact completed native audit."""
        if not self._retain_lots:
            raise ValueError("financial attribution requires a bound funding or maintenance source")
        return self._reconcile(result)

    def _reconcile(self, result, audit=None):
        return funding_and_closeout_attribution(self._request, result, account=self._account,
            opening_mark=self._opening_mark, audit=audit,
            instrument=self._instrument, opening=self._opening, closing=self.accounts,
            fills=tuple(self._allocations.values()), transfers=self.internal_transfers)

    def _post(self, owner, signed_lots, price, fee=0):
        row = self._books[owner]
        self._books[owner] = NettedOwnerLotsV1(
            checked_count(row.lots + signed_lots),
            row.trade_value_tick_lots - signed_lots * price,
            checked_count(row.quote_fee_counts + fee),
        )

    def _plan(self, batch, decision_event_id, callback_id, nav):
        if type(batch) is NettedNavBatchV1:
            targets = dict(batch.resolve(nav, self._quote_per_tick_lot))
            if sum(map(abs, targets.values())) > self._cap:
                raise ContractError("VIRTUAL_GROSS_CAP", "targets", "sized cohort exceeds its gross lots limit")
        else:
            targets = dict(batch.targets)
        pending = {owner: checked_count(targets[owner] - self._books[owner].lots) for owner in self._owners}
        positions = {owner: self._books[owner].lots for owner in self._owners}
        buys = [owner for owner, lots in pending.items() if lots > 0]
        sells = [owner for owner, lots in pending.items() if lots < 0]
        transfers = []
        buy_idx = sell_idx = 0
        while buy_idx < len(buys) and sell_idx < len(sells):
            buyer, seller = buys[buy_idx], sells[sell_idx]
            amount = min(pending[buyer], -pending[seller])
            pending[buyer] -= amount
            pending[seller] += amount
            positions[buyer] += amount
            positions[seller] -= amount
            transfers.append(InternalLotTransferV1(seller, buyer, amount, batch.reference_ticks, batch.decision_at,
                                                   decision_event_id if self._retain_lots else None,
                                                   callback_id if self._retain_lots else None))
            buy_idx += int(pending[buyer] == 0)
            sell_idx += int(pending[seller] == 0)
        gross = sum(map(abs, positions.values()))
        if gross > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "internal", "internal cross exceeds the gross lots limit")
        # Preserve the declared owner priority if every partial is safe.
        # Otherwise release gross first, then grow it to the checked target.
        # Both legs are monotone even for a virtual reversal through zero.
        reductions_first = False
        for owner, lots in pending.items():
            gross += abs(positions[owner] + lots) - abs(positions[owner])
            reductions_first |= gross > self._cap
        if gross > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "targets", "target cohort exceeds its gross lots limit")
        self._reductions_first = reductions_first
        for row in transfers:
            self._post(row.buyer, row.lots, row.price_ticks)
            self._post(row.seller, -row.lots, row.price_ticks)
        if type(batch) is NettedNavBatchV1:
            self._sizing[batch.decision_at] = str(nav)
        self._transfers.extend(transfers)
        self._batch, self._pending = batch.decision_at, pending

    def _book_fill(self, order, report, side, portions, *, forced=False):
        quantity, price, fee = report.fill_delta, report.fill_price_ticks, sum(value for _, value in report.fees)
        if (report.account != self._account or report.symbol != self._symbol or report.side != side
                or side not in (-1, 1) or not quantity or price is None or any(asset != 0 for asset, _ in report.fees)
                or any(lots < 0 for _, lots in portions) or sum(lots for _, lots in portions) != quantity):
            raise ContractError("NETTING_RECEIPT_MISMATCH", "report", "fill or fee cannot be attributed to the declared child")
        allocated = tuple((owner, side * lots, count) for (owner, lots), (_, count) in zip(
            portions, split_counts(fee, portions, quantity), strict=True) if lots)
        for owner, lots, count in allocated:
            self._post(owner, lots, price, count)
        if self._retain_lots:
            self._allocations[report.report_id] = NettedFillAllocationV1(
                report.report_id, order, report.economic_at, report.available_at, report.received_at,
                price, allocated, forced)
        return allocated

    def _apply_fill(self, order, report, side, remaining):
        quantity = report.fill_delta
        if not 0 < quantity <= remaining or any(side * lots < 0 for lots in self._pending.values()):
            raise ContractError("NETTING_RECEIPT_MISMATCH", "report", "fill exceeds its same-side allocation")
        portions = dict.fromkeys(self._pending, 0)
        left = quantity
        if self._reductions_first:
            for owner, pending in self._pending.items():
                reduce = max(0, -side * self._books[owner].lots)
                portions[owner] = min(left, side * pending, reduce)
                left -= portions[owner]
        for owner, pending in self._pending.items():
            extra = min(left, side * pending - portions[owner])
            portions[owner] += extra
            left -= extra
        gross = sum(abs(book.lots + side * portions.get(owner, 0)) for owner, book in self._books.items())
        if gross > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "partial", "partial allocation exceeds the gross lots limit")
        for owner, lots, _ in self._book_fill(order, report, side, tuple(portions.items())):
            self._pending[owner] -= lots
        self._filled += quantity

    def _apply_maintenance(self, order, report):
        # A transfer after an unseen closeout can consume another sleeve's
        # inventory. Refuse that ambiguous ownership instead of rewriting it.
        if any(row.decision_at >= report.economic_at for row in self._transfers):
            raise ContractError("NETTING_LATE_MAINTENANCE", "report", "closeout overlaps a virtual transfer")
        side = report.side
        physical = sum(row.lots for row in self._books.values())
        if (report.command_id != self._maintenance[order][0] or side not in (-1, 1)
                or not 0 < report.fill_delta <= -side * physical):
            raise ContractError("NETTING_MAINTENANCE_MISMATCH", "report", "closeout must reduce actual net exposure")
        eligible = tuple((owner, max(0, -side * row.lots)) for owner, row in self._books.items())
        allocated = split_counts(report.fill_delta, eligible, sum(lots for _, lots in eligible))
        self._book_fill(order, report, side, allocated, forced=True)
        self._risk_interrupted = self._batch is not None

    def _complete(self):
        self._completed.add(self._batch)
        self._batch, self._pending = None, {}
        self._reductions_first = False

    def _sync(self, reports):
        order, side, requested, reducing = self._outstanding
        last = max(reports, key=lambda item: item.report_id, default=None)
        if last is None or not (last.terminal or last.kind == "Rejected"):
            return False
        if last.kind != "Rejected" and last.filled != self._filled:
            return False
        self._outstanding = None
        if not reducing or self._filled < requested or self._risk_interrupted:
            self._complete()
        return True

    def _receive(self, view):
        outstanding = self._outstanding
        order_ids = tuple(self._maintenance) + (() if outstanding is None else (outstanding[0],))
        reports = received_order_reports(view, order_ids, include_fees=True)
        timeline = sorted((report.report_id, order, report) for order, rows in reports.items() for report in rows)
        for key, order, report in timeline:
            if report.kind == "Corrected":
                raise ContractError("NETTING_CORRECTION_REQUIRED", "report", "reconcile corrected virtual allocations")
            if order in self._maintenance and (report.terminal or report.kind == "Rejected"):
                self._maintenance_terminal.add(order)
            if report.kind != "Filled" or not report.fill_delta or key in self._allocations or key in self._receipts:
                continue
            if order in self._maintenance:
                self._apply_maintenance(order, report)
            else:
                _, side, requested, _ = outstanding
                self._apply_fill(order, report, side, requested - self._filled)
                self._receipts.add(key)
        return outstanding is None or self._sync(reports[outstanding[0]])

    def on_order_event(self, context):
        """Submit a physical delta only after observing its predecessor's effect."""
        if not self._receive(context.observations):
            return
        physical = context.known_position_count(self._account, self._instrument)
        if physical != sum(row.lots for row in self._books.values()):
            raise ContractError("NETTING_POSITION_MISMATCH", "position", "native inventory differs from allocated actual lots")
        if self._risk_interrupted:
            if self._batch is not None:
                self._complete()
            self._risk_interrupted = False
            return
        if self._batch is None:
            batch = self._at.get(context.received_at)
            if batch is None or batch.decision_at in self._completed:
                return
            if any(due <= context.received_at and order not in self._maintenance_terminal
                   for order, (_, due) in self._maintenance.items()):
                return
            nav = context.received_nav if type(batch) is NettedNavBatchV1 else None
            self._plan(batch, context.observations.event_id, context.decision_id, nav)
        batch = self._at[self._batch]
        delta = sum(self._pending.values())
        if not delta or context.received_at >= batch.expires_at:
            self._complete()
            return
        side = 1 if delta > 0 else -1
        reducing = side * physical < 0
        lots = min(abs(physical), abs(delta)) if reducing else abs(delta)
        order = self._next
        command = OrderExecutionCommand(command_id=order, order_id=order, action="place",
            task_id=0, revision_id=1, account=self._account, symbol=self._symbol,
            side=side, style="limit", price_ticks=batch.limit_ticks, tif="ioc",
            demand_unit="lots", demand_count=lots, reduce_only=reducing, post_only=False)
        context.submit(command)
        self._outstanding = (order, side, lots, reducing)
        self._next += 1
        self._filled = 0
        self._receipts.clear()

    def snapshot_state(self):
        return canonical_json({"binding": self._binding, "next": self._next,
            "sizing": sorted(self._sizing.items()),
            "books": {owner: asdict(row) for owner, row in self._books.items()},
            "transfers": [asdict(row) for row in self._transfers],
            "outstanding": self._outstanding, "filled": self._filled, "receipts": sorted(self._receipts),
            "completed": sorted(self._completed), "batch": self._batch, "pending": self._pending,
            **({"allocation": "reduce_first_v1"} if self._reductions_first else {}),
            **({"allocations": [asdict(row) for row in self._allocations.values()],
                "risk_interrupted": self._risk_interrupted,
                "maintenance_terminal": sorted(self._maintenance_terminal)} if self._retain_lots else {}),
        }).encode("ascii")

    def restore_state(self, packet):
        from copy import copy
        from .netted_risk_attribution import validate_books

        restored = copy(self)
        restored._load_state(packet)
        if restored._retain_lots:
            validate_books(restored._opening, restored._opening_mark, restored.accounts,
                           restored.fill_allocations, restored.internal_transfers)
        self.__dict__.update(restored.__dict__)

    def _load_state(self, packet):
        data = strict_json(packet.decode("ascii"))
        if "allocation" in data and (data["allocation"] != "reduce_first_v1" or data["batch"] is None):
            raise ContractError("NETTING_CHECKPOINT_MISMATCH", "allocation", "invalid partial allocation policy")
        self._reductions_first = "allocation" in data
        if (data["binding"] != self._binding or set(data["books"]) != set(self._owners)
                or data["batch"] not in (None, *self._at) or set(data["pending"]) - set(self._owners)
                or set(data["completed"]) - self._at.keys() or data["next"] < self._base):
            raise ContractError("NETTING_CHECKPOINT_MISMATCH", "checkpoint", "state does not bind the prepared cohort")
        self._sizing = dict(data["sizing"])
        planned = set(data["completed"]) | {data["batch"]}
        weighted = {at for at in planned if type(self._at.get(at)) is NettedNavBatchV1}
        if set(self._sizing) != weighted or len(data["sizing"]) != len(weighted):
            raise ContractError("NETTING_CHECKPOINT_MISMATCH", "sizing", "missing or duplicate sizing receipts")
        self._books = {owner: NettedOwnerLotsV1(**data["books"][owner]) for owner in self._owners}
        self._transfers = [InternalLotTransferV1(**row) for row in data["transfers"]]
        self._outstanding = data["outstanding"]
        if self._retain_lots:
            restored = tuple(NettedFillAllocationV1(**(row | {"portions":tuple(map(tuple, row["portions"])),
                "realized_quote_counts":tuple(map(tuple, row["realized_quote_counts"]))}))
                             for row in data["allocations"])
            self._allocations = {row.report_id: row for row in restored}
            self._risk_interrupted = data["risk_interrupted"]
            self._maintenance_terminal = set(data["maintenance_terminal"])
            if (len(self._allocations) != len(restored) or type(self._risk_interrupted) is not bool
                    or self._maintenance_terminal - self._maintenance.keys()):
                raise ContractError("NETTING_CHECKPOINT_MISMATCH", "checkpoint", "invalid retained allocation state")
        self._receipts, self._completed = set(data["receipts"]), set(data["completed"])
        self._next, self._filled, self._batch = data["next"], data["filled"], data["batch"]
        self._pending = {owner: data["pending"][owner] for owner in self._owners if owner in data["pending"]}
