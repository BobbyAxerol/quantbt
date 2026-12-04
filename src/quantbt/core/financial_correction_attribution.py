"""Same-quantity correction attribution from committed native count journals.

No prices are used as PnL operands. Raw pages remain as observed. Offset
normalization below is a derived physical-boundary projection, never a native
restated fill/journal, historical decision vintage or economic action seal.
"""

from dataclasses import replace
from fractions import Fraction

from .financial_outcome_projection import (
    FinancialRecordedProjectionV1,
    _recorded_context,
)
from .financial_position_episodes import (
    FinancialEpisodeProjectionV1,
    FinancialPositionFillV1,
    project_financial_position_episodes,
)
from .outcome_source import OutcomeInvalid, OutcomeUnavailable

SCHEMA = "quantbt.financial.same_quantity_corrections.v1"


def _require(value, message):
    if not value:
        raise OutcomeInvalid(message)


def _fees(pages, operations, currency):
    result = [[] for _ in operations]
    for row in pages.rows("account.fees"):
        index = row["operation_row"]
        _require(
            index < len(result) and row["ordinal"] == len(result[index]),
            "correction fee operation/ordinal mismatch",
        )
        if row["currency"] != currency:
            raise OutcomeUnavailable("corrected foreign fee needs conversion authority")
        result[index].append((row["currency"], row["count"], row["source_id"]))
    for values in result:
        _require(
            len({row[2] for row in values}) == len(values),
            "duplicate correction fee source within operation",
        )
    return tuple(tuple(rows) for rows in result)


def _roots(pages, metadata, account, instruments, currency):
    operations = pages.rows("account.operations")
    fees = _fees(pages, operations, currency)
    result, originals, effective, sources, identities = [], {}, {}, {}, set()
    index = 0
    while index < len(operations):
        root = operations[index]
        _require(
            root["row"] == index
            and root["root_row"] == index
            and root["parent_row"] is None,
            "exact committed correction root order required",
        )
        _require(
            root["operation_id"] not in identities,
            "duplicate committed correction operation",
        )
        identities.add(root["operation_id"])
        if root["kind"] == "PositionFill":
            _require(
                root["source_event_id"] not in sources,
                "duplicate original correction source",
            )
            _require(
                root["account"] == account and root["instrument"] in instruments,
                "corrected fill owner/instrument mismatch",
            )
            _require(root["lots"] != 0, "original correction fill must be nonzero")
            originals[root["operation_id"]] = root
            effective[root["operation_id"]] = root
            replacement, fee_delta = None, 0
            index += 1
        elif root["kind"] == "Correction":
            target = originals.get(root["target"])
            _require(
                target is not None, "correction target must be an earlier original fill"
            )
            _require(
                root["replacement_row"] == index + 1 < len(operations),
                "exact correction replacement row required",
            )
            replacement = operations[index + 1]
            previous = effective[root["target"]]
            _require(
                replacement["row"] == index + 1
                and replacement["root_row"] == index
                and replacement["parent_row"] == index,
                "exact correction replacement parent/root required",
            )
            if replacement["kind"] != "PositionFill":
                raise OutcomeUnavailable(
                    "only PositionFill correction attribution supported"
                )
            for name in (
                "operation_id",
                "source_event_id",
                "economic_at",
                "definition_revision",
                "account",
                "instrument",
            ):
                _require(
                    replacement[name] == target[name],
                    "correction replacement original identity/scope mismatch",
                )
            _require(
                root["source_event_id"] == target["source_event_id"]
                and replacement["available_at"] == root["available_at"]
                and replacement["revision"] == previous["revision"] + 1
                and root["revision"] > sources[target["source_event_id"]],
                "correction source/revision/knowledge mismatch",
            )
            if replacement["lots"] != target["lots"]:
                raise OutcomeUnavailable(
                    "quantity-changing/void correction needs restated boundaries"
                )
            _require(
                not fees[root["row"]], "correction root cannot introduce unlinked fees"
            )
            fee_delta = sum(row[1] for row in fees[replacement["row"]]) - sum(
                row[1] for row in fees[previous["row"]]
            )
            effective[root["target"]] = replacement
            index += 2
        else:
            raise OutcomeUnavailable(
                "corrected profile supports only fill/correction roots"
            )
        if root["reservation_use_id"] is not None or (
            replacement is not None and replacement["reservation_use_id"] is not None
        ):
            raise OutcomeUnavailable(
                "corrected reserved fills need obligation authority"
            )
        _require(
            metadata["declared_opening_at"]
            <= root["economic_at"]
            <= root["available_at"]
            <= metadata["requested_as_of"],
            "correction root outside declared scope/knowledge",
        )
        if result:
            _require(
                result[-1][0]["available_at"] <= root["available_at"],
                "correction committed knowledge order must be monotone",
            )
        sources[root["source_event_id"]] = root["revision"]
        result.append((root, replacement, fee_delta))
    _require(
        any(replacement is not None for _, replacement, _ in result),
        "corrected profile requires an actual correction",
    )
    if metadata["original_nonzero_fill_count"] is None:
        raise OutcomeUnavailable("original nonzero fill counter is unknown")
    _require(
        metadata["original_nonzero_fill_count"] == len(originals)
        and metadata["account_generation"] == len(result)
        and metadata["last_committed_operation"] == result[-1][0]["operation_id"]
        and metadata["last_available_at"] == result[-1][0]["available_at"],
        "correction original-fill/header population mismatch",
    )
    return result, originals, fees


def _postings(pages, roots, originals, account, currency):
    known = {row["operation_id"]: row for row, _, _ in roots}
    position, cash, previous = {}, {}, -1
    for row in pages.rows("account.position_postings"):
        op = known.get(row["operation_id"])
        _require(
            op is not None and op["row"] >= previous,
            "correction position posting root/order mismatch",
        )
        target = originals[op["target"]] if op["kind"] == "Correction" else op
        _require(
            row["account"] == account
            and row["instrument"] == target["instrument"]
            and all(
                row[name] == op[name]
                for name in ("source_event_id", "economic_at", "available_at")
            ),
            "correction position posting owner/clock mismatch",
        )
        _require(
            op["operation_id"] not in position,
            "one native position posting per correction root required",
        )
        position[op["operation_id"]] = row
        previous = op["row"]
    last = pages.rows("account.opening_balances")[0]["available"]
    previous = -1
    for row in pages.rows("account.cash_postings"):
        op = known.get(row["operation_id"])
        _require(
            op is not None and op["row"] >= previous,
            "correction cash posting root/order mismatch",
        )
        _require(
            row["account"] == account
            and row["currency"] == currency
            and all(
                row[name] == op[name]
                for name in (
                    "source_event_id",
                    "economic_at",
                    "available_at",
                    "definition_revision",
                )
            ),
            "correction cash posting owner/clock mismatch",
        )
        if row["bucket"] != "Available":
            raise OutcomeUnavailable(
                "corrected non-Available posting needs broader authority"
            )
        _require(
            row["before_count"] == last and row["after_count"] != last,
            "correction cash journal continuity mismatch",
        )
        last = row["after_count"]
        cash[op["operation_id"]] = (
            cash.get(op["operation_id"], 0) + last - row["before_count"]
        )
        previous = op["row"]
    _require(
        last == pages.rows("account.terminal_balances")[0]["available"],
        "correction terminal cash mismatch",
    )
    return position, cash


def _journal(
    roots, originals, fees, postings, cash, account, currency, opening_positions
):
    positions = {(a, i): (lots, realized) for a, i, lots, realized in opening_positions}
    offsets, fills, corrections = {}, [], []
    for root, replacement, fee_delta in roots:
        original = originals[root["target"]] if replacement is not None else root
        key = account, original["instrument"]
        before = positions.get(key, (0, 0))
        posting = postings.get(root["operation_id"])
        if posting is None:
            _require(
                replacement is not None, "original fill needs actual position posting"
            )
            after = before
        else:
            _require(
                (posting["before_lots"], posting["before_realized_native_count"])
                == before,
                "corrected native position before-state continuity mismatch",
            )
            after = posting["after_lots"], posting["after_realized_native_count"]
        gross = after[1] - before[1]
        if replacement is None:
            _require(
                after[0] - before[0] == root["lots"],
                "original corrected-profile fill lot mismatch",
            )
            offset = offsets.get(key, 0)
            if any(
                not -(1 << 63) <= count - offset < 1 << 63
                for count in (before[1], after[1])
            ):
                raise OutcomeUnavailable(
                    "derived count-offset projection exceeds signed native field representation"
                )
            # Subtract only recorded prior correction deltas, never price PnL.
            fills.append(
                FinancialPositionFillV1(
                    operation_id=root["operation_id"],
                    source_event_id=root["source_event_id"],
                    account=account,
                    instrument=key[1],
                    currency=currency,
                    economic_at=root["economic_at"],
                    available_at=root["available_at"],
                    before_lots=before[0],
                    after_lots=after[0],
                    before_realized_count=before[1] - offset,
                    after_realized_count=after[1] - offset,
                    fees=fees[root["row"]],
                )
            )
            fee = sum(row[1] for row in fees[root["row"]])
        else:
            _require(
                after[0] == before[0],
                "same-quantity correction changed native inventory",
            )
            offsets[key] = offsets.get(key, 0) + gross
            corrections.append((root, replacement, gross, fee_delta))
            fee = fee_delta
        _require(
            cash.get(root["operation_id"], 0) == gross - fee,
            "per-root corrected native realized/fee/cash mismatch",
        )
        positions[key] = after
    return (
        tuple(fills),
        corrections,
        tuple((a, i, *value) for (a, i), value in sorted(positions.items())),
    )


def _attribute(base, fills, corrections, terminal):
    by_operation, active = {}, {}
    for fill in fills:
        key = fill.account, fill.instrument
        if not fill.before_lots:
            active[key] = (
                f"financial:{fill.account}:{fill.instrument}:{fill.operation_id}"
            )
        reversing = (
            fill.before_lots
            and fill.after_lots
            and ((fill.before_lots > 0) != (fill.after_lots > 0))
        )
        by_operation[fill.operation_id] = None if reversing else active[key]
        if not fill.after_lots:
            active.pop(key)
        elif reversing:
            active[key] = (
                f"financial:{fill.account}:{fill.instrument}:{fill.operation_id}"
            )
    adjustments, evidence = {}, []
    for root, replacement, gross, fee in corrections:
        trade = by_operation[root["target"]]
        if trade is None:
            raise OutcomeUnavailable(
                "corrected reversal fill needs split-effect authority"
            )
        previous = adjustments.get(trade, (0, 0))
        adjustments[trade] = previous[0] + gross, previous[1] + fee
        evidence.append(
            dict(
                correction_operation_id=root["operation_id"],
                target_operation_id=root["target"],
                replacement_row=replacement["row"],
                replacement_revision=replacement["revision"],
                available_at=root["available_at"],
                episode_id=trade,
                native_realized_delta_count=gross,
                fee_delta_count=fee,
            )
        )
    episodes = tuple(
        replace(
            row,
            gross_count=row.gross_count + adjustments.get(row.trade_id, (0, 0))[0],
            fee_count=row.fee_count
            + Fraction(adjustments.get(row.trade_id, (0, 0))[1]),
        )
        for row in base.episodes
    )
    return FinancialEpisodeProjectionV1(
        currency=base.currency,
        episodes=episodes,
        fill_count=base.fill_count,
        terminal_positions=terminal,
    ), evidence


def project_corrected_financial_pages(pages, *, reporting_currency):
    """Return current-known native-count episodes plus explicit correction lineage."""
    (
        metadata,
        account,
        currency,
        units,
        instruments,
        opening_positions,
        terminal_positions,
        opening,
        terminal,
    ) = _recorded_context(pages, reporting_currency=reporting_currency)
    roots, originals, fees = _roots(pages, metadata, account, instruments, currency)
    _require(
        len(roots) <= pages.rows("account.plan_accounts")[0]["maximum_operations"],
        "corrected operations exceed declared account capacity",
    )
    postings, cash = _postings(pages, roots, originals, account, currency)
    fills, corrections, actual_terminal = _journal(
        roots, originals, fees, postings, cash, account, currency, opening_positions
    )
    _require(
        actual_terminal == terminal_positions, "corrected terminal position mismatch"
    )
    base = project_financial_position_episodes(
        fills,
        currency=currency,
        opening_ns=metadata["declared_opening_at"],
        closing_ns=metadata["requested_as_of"],
        opening_positions=opening_positions,
    )
    projection, evidence = _attribute(base, fills, corrections, terminal_positions)
    _require(
        projection.gross_count
        == sum(row[3] for row in terminal_positions)
        - sum(row[3] for row in opening_positions),
        "corrected episode/native realized conservation mismatch",
    )
    recorded = FinancialRecordedProjectionV1(
        account=account,
        currency=currency,
        quantum=pages.rows("account.plan_currencies")[0]["quantum"],
        rounding=pages.rows("account.plan_currencies")[0]["rounding"],
        instruments=units,
        opening_available_count=opening,
        terminal_available_count=terminal,
        projection=projection,
    )
    return recorded, dict(
        schema=SCHEMA,
        known_as_of=metadata["requested_as_of"],
        corrections=evidence,
        original_fill_count=len(fills),
        correction_count=len(corrections),
        raw_journal="UNCHANGED_AS_OBSERVED",
        projection="DERIVED_NATIVE_COUNT_OFFSETS_NOT_RESTATED_FILLS_OR_CAUSAL_REPLAY",
        authority="SAME_QUANTITY_ORIGINAL_EPISODE_TARGET_NOT_ACTION_COMPLETION",
    )
