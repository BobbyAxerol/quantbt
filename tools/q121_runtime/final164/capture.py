"""Durable public-call custody before assertions; no accounting implementation."""
import json
import os
import time
from types import SimpleNamespace

from . import control as c

_installed = False
_entry_sha = None


def record_direct_intent(request, label):
    if _entry_sha is None or c.digest(c.ENTRY) != _entry_sha:
        raise ValueError("capture must bind the frozen owner entry before account execution")
    node=os.environ.get("PYTEST_CURRENT_TEST","").split(" (",1)[0]
    roster=json.loads(c.COLLECTION.read_text())
    if roster["entry_sha256"] != _entry_sha or node not in roster["nodes"]:
        raise ValueError("account outside collected current-entry test roster")
    from quantbt.contracts._shared import canonical_json
    from hashlib import sha256
    fd=int(os.environ.get("Q121_FINAL164_OWNER_FD","-1"))
    opened=os.fstat(fd);current=(c.ROOT/".maturin/q121-runtime-owner.lock").stat()
    if (opened.st_dev,opened.st_ino)!=(current.st_dev,current.st_ino):
        raise ValueError("inherited final runtime owner differs")
    c.require_gate("pure");c.require_gate("probe");c.require_gate("collect");c.staging()
    c.resources(forecast=64*1024)
    ledger = c.LANE/"native-session-intents"
    ledger.mkdir(exist_ok=True)
    index = len(list(ledger.glob("*.json")))+1
    if index > c.MAX_CALLS:
        raise ValueError("final account ceiling exhausted")
    binding = dict(key=label, entry_sha256=c.digest(c.ENTRY), native_wheel_sha256=c.WHEEL_SHA,
                   request_sha256=sha256(canonical_json(request).encode()).hexdigest())
    output = c.LANE/"accounts"/str(index).zfill(3)
    output.mkdir(parents=True, exist_ok=False)
    c.save(ledger/(str(index).zfill(3)+".json"),dict(binding=binding, pid=os.getpid(),
        node=os.environ.get("PYTEST_CURRENT_TEST"), output=str(output.relative_to(c.ROOT)),
        category="FINAL_CONFORMANCE_PUBLIC_ATTEMPT_NOT_INDEPENDENT_MARKET_SAMPLE",clock_ns=time.time_ns()))
    return output, binding


def save_result(result, output, binding):
    from ..pilot164.packet import encode, SCHEMA
    from ..campaign164_store import BlobStore
    raw, header, specs = encode(result)
    try:
        refs = BlobStore(c.LANE/"blobs",max_store_bytes=6*1024**2).put_many({
            "arrays":(raw,"gzip+npz"),"header":(header,"gzip")})
    except BaseException:
        emergency=c.SCRATCH/("emergency-"+output.name)
        emergency.mkdir(exist_ok=False)
        (emergency/"arrays.gz").write_bytes(raw)
        (emergency/"header.gz").write_bytes(header)
        c.save(emergency/"manifest.json",dict(binding=binding,arrays=specs,
            status="LOSSLESS_EMERGENCY_PACKET_DO_NOT_CLEAN"))
        raise
    c.save(output/"full-output.json",dict(schema=SCHEMA,binding=binding,blobs=refs,arrays=specs))
    c.save(output/"packet-saved.json",dict(status="FULL_PACKET_SAVED_BEFORE_ASSERTIONS",
        native_status=result.native.status,manifest_sha256=c.digest(output/"full-output.json")))


def install():
    global _installed, _entry_sha
    if _installed:
        return
    from quantbt import QuantBTEndpoint
    c.entry();_entry_sha = c.digest(c.ENTRY)
    original = QuantBTEndpoint.simulate

    def captured(self, *args, **kwargs):
        request = kwargs.get("financial_request")
        if request is None:
            raise ValueError("final qualification only admits explicit financial requests")
        label = os.environ.get("PYTEST_CURRENT_TEST", "owned-interrupt-child")
        output,binding = record_direct_intent(request,label)
        at = time.monotonic()
        try:
            result = original(self,*args,**kwargs)
        except BaseException as error:
            partial = getattr(error,"quantbt_financial_partial",None)
            if partial is not None:
                save_result(SimpleNamespace(native=partial,metadata={"partial":True},observation_history=None),output,binding)
            c.save(output/"outcome.json",dict(status="EXCEPTION_RETAINED",type=type(error).__name__,
                message=str(error),partial_saved=partial is not None,seconds=time.monotonic()-at))
            raise
        save_result(result,output,binding)
        c.save(output/"outcome.json",dict(status="COMPLETED_PACKET_SAVED_BEFORE_ASSERTIONS",
            native_status=result.native.status,seconds=time.monotonic()-at))
        return result

    QuantBTEndpoint.simulate = captured
    _installed = True
