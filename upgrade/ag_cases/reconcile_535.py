"""Check the AG535 reconnect witness independently of fixture expectations."""


def _expected(row):
    params = row["params"]
    clock = row["clock"]
    if "guard_kind" in params:
        if params["guard_kind"] == "mismatched_opening_max_age":
            return {
                "error_class": "OutcomeInvalid",
                "error_msg": "imported V6 opening FX differs from sealed predecessor",
            }
        assert params["guard_kind"] == "mid_session_altered_fx"
        return {
            "error_class": "ValueError",
            "error_msg": "financial stream: changed immutable observation/risk/audit/execution policy",
        }
    if "hops" not in params:
        if "future_fx_at" in params:
            assert clock["future_fx_at"] > clock["receipt_at"] > clock["fee_at"]
            refreshed = params["mode"] == "avail_39"
        else:
            refreshed = params["observe"]
        return {"closed_values": [2, -27, 12 + (2 if refreshed else 1), 0.5]}

    cutoff = clock["fee_at"]
    assert (clock["opening_fx_at"], cutoff) == (27, 40)
    arrival = params.get("new_avail")
    if params.get("mode", "").startswith("avail_"):
        arrival = int(params["mode"].split("_")[1])
    refreshed = arrival is not None and arrival <= cutoff
    usable = cutoff - (39 if refreshed else clock["opening_fx_at"]) <= params["max_age"]
    # FX changes reporting. The native fee remains one unit in its own wallet.
    result = {
        "status": "available" if usable else "stale_outcome_unavailable",
        "terminal_balances": [1260 - 50 + 59, 50 + 10 - 1 - 59, 1104, 0],
    }
    if params["hops"] == 1:
        fee = 2 if refreshed else 1
        result.update(
            fee_reporting_count=fee if usable else -1,
            quote_revision=(5 if refreshed else 4) if usable else -1,
            closed_values=[2, -27, 12 + fee, 0.5] if usable else [],
            inherited_fills=1,
            suffix_fills=3,
        )
    return result


def _validate(row):
    if row["got"] != _expected(row):
        raise ValueError(row["test_id"])


def review_fx(rows):
    """Reject changed economics, wrong cutoff or skipped reconnect guards."""
    if not __debug__:
        raise RuntimeError("Verification requires assertions")
    assert len(rows) == 24
    changes = 0
    for row in rows:
        _validate(row)
        observed = row["got"]
        for key, value in observed.items():
            if isinstance(value, list):
                changed = [value[0] + 1, *value[1:]] if value else [0]
            elif isinstance(value, str):
                changed = value + "_wrong"
            else:
                changed = value + 1
            corrupt = dict(observed, **{key: changed})
            try:
                _validate(dict(row, got=corrupt, exp=corrupt))
            except ValueError as exc:
                assert exc.args == (row["test_id"],)
                changes += 1
            else:
                raise AssertionError(f"undetected change to {key}")
    return {"rows": len(rows), "changes_detected": changes}
