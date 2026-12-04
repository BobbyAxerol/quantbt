"""Observe one existing market-wrapper execution; never prepare or replay finance."""


def execute_market_request(request, symbols, result_type, *, scenarios=False):
    from ..optimization.legacy_work_capture import direct_identity, legacy_invocation, scenario_identity

    identity = scenario_identity if scenarios else direct_identity
    with legacy_invocation(lambda: identity(request)) as work:
        payload = request.core.execute() if work is None else work.call_native(request.core, dictionary=True)
        if work is not None and scenarios and work.row().native_work is not None:
            _check_scenario_output(payload, work)
        return result_type(payload=dict(payload), request_signature=request.signature,
                           workload=request.workload, symbols=tuple(str(symbol) for symbol in symbols))


def _check_scenario_output(payload, work):
    import numpy as np

    try:
        batch = work.row().native_work
        ids = payload["scenario_id"]
        fingerprints = payload["request_fingerprint_bytes"]
        n = len(batch.rows)
        if (type(ids) is not np.ndarray or ids.dtype != np.dtype("uint64") or ids.shape != (n,)
                or type(fingerprints) is not np.ndarray or fingerprints.dtype != np.dtype("uint8")
                or fingerprints.shape != (n*32,) or type(payload["fingerprint_width"]) is not int
                or payload["fingerprint_width"] != 32):
            raise ValueError("exact package scenario output identity columns required")
        for ordinal, row in enumerate(batch.rows):
            if (row.output_ordinal != ordinal or int(ids[ordinal]) != row.scenario_id
                    or fingerprints[ordinal*32:(ordinal+1)*32].tobytes().hex() != row.request_fingerprint):
                raise ValueError("package scenario output disagrees with original native work mapping")
    except BaseException as error:
        work.put(capture_error_type=type(error).__module__+"."+type(error).__qualname__)
        raise
