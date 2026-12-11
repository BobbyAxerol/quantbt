"""Allocate same-instrument virtual targets around one native NET position."""
from dataclasses import asdict, dataclass
from fractions import Fraction
from hashlib import sha256

from ..contracts._shared import ContractError, canonical_json, require_identifier, strict_json, timestamp_ns
from ..contracts.numeric import checked_count
from ..core.order_execution import OrderExecutionCommand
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


@dataclass(frozen=True, slots=True)
class NettedOwnerLotsV1:
    lots: int
    trade_value_tick_lots: int
    quote_fee_counts: int

    def gross_mark_pnl_tick_lots(self, mark_ticks):
        return self.trade_value_tick_lots + self.lots * checked_count(mark_ticks)


class NettedAlphaIntentsV1:
    """One target cohort driven by received fills on an existing native session.

    Internal transfers are attribution at a declared reference price, with no
    physical fill or fee. An IOC may fill only part of the remaining delta.
    A venue flip uses a reducing tranche and waits for acknowledged flatness
    before opening the opposite side.
    """

    def __init__(self, *, financial_request, account, symbol, opening, opening_mark_ticks,
                 gross_lot_cap, batches, first_order_id=200_000):
        from ..core.financial_transport import financial_component

        self._account, self._symbol = map(checked_count, (account, symbol))
        component = financial_component(financial_request)
        orders = component.order_bundle
        if (component.accounts != (self._account,) or component.admission != "model_proposal"
                or component.reporting_currency != 0 or len(component.currencies) != 1
                or orders is None or orders.initial_risk is None
                or tuple(row.method for row in orders.initial_risk.profiles) != ("gross",)):
            raise ValueError("same-instrument allocation requires one native linear quote NET account")
        binding = next((row for row in orders.instruments if row.symbol == self._symbol), None)
        if (binding is None or binding.kind != "position" or orders.algorithm_bundle is not None
                or orders.package_bundle is not None or orders.recorded_reports or orders.definition_events):
            raise ValueError("bind a static native linear definition and explicit target cohort")
        self._instrument = binding.instrument
        definition = component.instruments[self._instrument]
        if definition.product != "linear" or definition.settlement != 0:
            raise ValueError("virtual allocation uses one linear quote-settled physical position")
        self._base = self._next = checked_count(first_order_id)
        if any(row.command.symbol == self._symbol or row.command.order_id >= self._base
               or row.command.command_id >= self._base for row in orders.scheduled_commands):
            raise ValueError("scheduled commands overlap the netting symbol or order namespace")
        opening_mark = checked_count(opening_mark_ticks)
        self._cap = checked_count(gross_lot_cap)
        if opening_mark <= 0 or self._cap <= 0:
            raise ValueError("netting needs positive quote mark and virtual gross limit")
        self._owners = tuple(sorted(opening))
        if not self._owners:
            raise ValueError("netting requires owners")
        self._books = {}
        for owner in self._owners:
            require_identifier(owner, "owner")
            lots = checked_count(opening[owner])
            self._books[owner] = NettedOwnerLotsV1(lots, -lots * opening_mark, 0)
        physical_opening = sum(row[2] for row in component.opening_positions
                               if row[:2] == (self._account, self._instrument))
        if physical_opening != sum(row.lots for row in self._books.values()):
            raise ContractError("NETTING_POSITION_MISMATCH", "opening", "virtual opening must reconcile to native net lots")
        self._schedules = tuple(batches)
        self._at = {}
        for batch in self._schedules:
            if type(batch) is not NettedTargetBatchV1:
                raise TypeError("exact NettedTargetBatchV1 required")
            if (batch.decision_at in self._at or batch.decision_at not in orders.decision_times
                    or set(dict(batch.targets)) != set(self._owners)):
                raise ValueError("each native decision must identify every bound virtual book")
            if sum(abs(lots) for _, lots in batch.targets) > self._cap:
                raise ContractError("VIRTUAL_GROSS_CAP", "targets", "target cohort exceeds its gross lots limit")
            self._at[batch.decision_at] = batch
        if sum(abs(book.lots) for book in self._books.values()) > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "opening", "opening cohort exceeds its gross lots limit")
        self._binding = sha256(canonical_json({
            "schema": "quantbt.netted_alpha_intents.v1", "account": account, "symbol": symbol,
            "instrument": asdict(binding), "product": asdict(definition), "opening": opening,
            "opening_mark": opening_mark, "gross_cap": self._cap,
            "batches": [asdict(row) for row in self._schedules], "first_order_id": first_order_id,
        }).encode("ascii")).hexdigest()
        self._completed = set()
        self._batch = None
        self._pending = {}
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

    def _post(self, owner, signed_lots, price, fee=0):
        row = self._books[owner]
        self._books[owner] = NettedOwnerLotsV1(
            checked_count(row.lots + signed_lots),
            row.trade_value_tick_lots - signed_lots * price,
            checked_count(row.quote_fee_counts + fee),
        )

    def _plan(self, batch):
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
            transfers.append(InternalLotTransferV1(seller, buyer, amount, batch.reference_ticks, batch.decision_at))
            buy_idx += int(pending[buyer] == 0)
            sell_idx += int(pending[seller] == 0)
        gross = sum(map(abs, positions.values()))
        if gross > self._cap:
            raise ContractError("VIRTUAL_GROSS_CAP", "internal", "internal cross exceeds the gross lots limit")
        for owner, lots in pending.items():
            gross += abs(positions[owner] + lots) - abs(positions[owner])
            if gross > self._cap:
                raise ContractError("VIRTUAL_GROSS_CAP", "partial", "partial allocation can exceed the gross lots limit")
        for row in transfers:
            self._post(row.buyer, row.lots, row.price_ticks)
            self._post(row.seller, -row.lots, row.price_ticks)
        self._transfers.extend(transfers)
        self._batch, self._pending = batch.decision_at, pending

    def _apply_fill(self, report, side, remaining):
        quantity, price = report.fill_delta, report.fill_price_ticks
        if not 0 < quantity <= remaining or price is None or any(asset != 0 for asset, _ in report.fees):
            raise ContractError("NETTING_RECEIPT_MISMATCH", "report", "fill or fee cannot be attributed to the declared child")
        fee = sum(value for _, value in report.fees)
        if any(side * lots < 0 for lots in self._pending.values()) or sum(abs(lots) for lots in self._pending.values()) < quantity:
            raise ContractError("NETTING_RECEIPT_MISMATCH", "report", "fill exceeds its same-side allocation")
        allocated = 0
        for owner, pending in self._pending.items():
            portion = min(quantity - allocated, side * pending)
            if portion == 0:
                continue
            before = allocated
            allocated += portion
            fee_portion = int(Fraction(fee * allocated, quantity)) - int(Fraction(fee * before, quantity))
            self._post(owner, side * portion, price, fee_portion)
            self._pending[owner] -= side * portion
            if allocated == quantity:
                break
        if allocated != quantity:
            raise ContractError("NETTING_RECEIPT_MISMATCH", "report", "fill exceeds the unallocated virtual delta")
        self._filled += quantity

    def _complete(self):
        self._completed.add(self._batch)
        self._batch, self._pending = None, {}

    def _sync(self, view):
        order, side, requested, reducing = self._outstanding
        reports = received_order_reports(view, (order,), include_fees=True)[order]
        for report in reports:
            if report.kind == "Corrected":
                raise ContractError("NETTING_CORRECTION_REQUIRED", "report", "reconcile corrected virtual allocations")
            if report.kind == "Filled" and report.fill_delta and report.report_id not in self._receipts:
                self._apply_fill(report, side, requested - self._filled)
                self._receipts.add(report.report_id)
        last = max(reports, key=lambda item: item.report_id, default=None)
        if last is None or not (last.terminal or last.kind == "Rejected"):
            return False
        if last.kind != "Rejected" and last.filled != self._filled:
            return False
        self._outstanding = None
        if not reducing or self._filled < requested:
            self._complete()
        return True

    def on_order_event(self, context):
        """Submit a physical delta only after observing its predecessor's effect."""
        if self._outstanding is not None and not self._sync(context.observations):
            return
        physical = context.known_position_count(self._account, self._instrument)
        if physical != sum(row.lots for row in self._books.values()):
            raise ContractError("NETTING_POSITION_MISMATCH", "position", "native inventory differs from allocated actual lots")
        if self._batch is None:
            batch = self._at.get(context.received_at)
            if batch is None or batch.decision_at in self._completed:
                return
            self._plan(batch)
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
            "books": {owner: asdict(row) for owner, row in self._books.items()},
            "transfers": [asdict(row) for row in self._transfers],
            "outstanding": self._outstanding, "filled": self._filled, "receipts": sorted(self._receipts),
            "completed": sorted(self._completed), "batch": self._batch, "pending": self._pending,
        }).encode("ascii")

    def restore_state(self, packet):
        data = strict_json(packet.decode("ascii"))
        if (data["binding"] != self._binding or set(data["books"]) != set(self._owners)
                or data["batch"] not in (None, *self._at) or set(data["pending"]) - set(self._owners)
                or set(data["completed"]) - self._at.keys() or data["next"] < self._base):
            raise ContractError("NETTING_CHECKPOINT_MISMATCH", "checkpoint", "state does not bind the prepared cohort")
        self._books = {owner: NettedOwnerLotsV1(**data["books"][owner]) for owner in self._owners}
        self._transfers = [InternalLotTransferV1(**row) for row in data["transfers"]]
        self._outstanding = data["outstanding"]
        self._receipts, self._completed = set(data["receipts"]), set(data["completed"])
        self._next, self._filled, self._batch = data["next"], data["filled"], data["batch"]
        self._pending = {owner: data["pending"][owner] for owner in self._owners if owner in data["pending"]}
