"""Bounded actual domain packets, never an account or live-owner restoration."""
import json
from pathlib import Path
from types import MappingProxyType

import numpy as np

from . import qualify as q

PARENT = ".maturin/q121-16-4/attempt-001"
SOURCES = {
    "triangle": ("stage1-native-bands-v2/triangular-base-family", "1958192dd47731b7d4e8d7c0885bddc121321596ee6fe6f30c140394bf5756bc", "arbitrage"),
    "basket": ("stage1-native-bands-v2/index_basket-base-family", "49048cb98beb8f4047130ae14e48e5277be3aa96f8d66b39b1d32f16377046f2", "arbitrage"),
    "shared": ("stage3-shared-successor/portfolio-base-family", "84c4e6ca98fa2bc4242cdb6f8866f06a08f1842ce2b003fe7389cd491e5541a7", "portfolio"),
}


def input_pins(root):
    pins = {}
    def pin(path, limit, expected=None):
        if (not path.is_relative_to(root/PARENT) or path.is_symlink() or path.resolve() != path
                or not path.is_file() or path.stat().st_size > limit):
            raise ValueError("bounded canonical actual packet member required: "+str(path))
        sha = q.digest(path)
        if expected is not None and sha != expected:
            raise ValueError("actual packet/hash identity drift")
        pins[str(path.relative_to(root))] = sha
        return path.read_bytes()
    for name,(relative,sha,_) in SOURCES.items():
        folder = root/PARENT/relative
        value = json.loads(pin(folder/"packet-manifest.json",256*1024,sha))
        manifests = [value]
        if name == "shared":
            manifests.append(json.loads(pin(folder/"stage3-native-extra.json",64*1024)))
        for manifest in manifests:
            refs = manifest["blobs"]
            if sum(ref["raw_bytes"] for ref in refs.values()) > 16*1024**2:
                raise ValueError("actual packet decoded budget16MiB exceeded")
            for ref in refs.values():
                if not 0 < ref["raw_bytes"] <= 4*1024**2:
                    raise ValueError("actual packet member decoded budget4MiB exceeded")
                pin(Path(manifest["store"])/(ref["encoded_sha256"]+".blob"),4*1024**2,ref["encoded_sha256"])
            for spec in manifest["arrays"].values():
                dtype = np.dtype(spec["dtype"])
                if dtype.hasobject or dtype.kind not in "biuf" or any(type(n) is not int or n < 0 for n in spec["shape"]):
                    raise ValueError("primitive packet arrays required")
            size = sum(np.dtype(s["dtype"]).itemsize*__import__("math").prod(s["shape"]) for s in manifest["arrays"].values())
            if size > 16*1024**2:
                raise ValueError("actual packet array budget16MiB exceeded")
        receipt = json.loads(pin(folder/"receipt.json",256*1024))
        if not receipt["status"].startswith("PASS"):
            raise ValueError("accepted actual packet receipt required")
        for file in ("public-metadata.json","entry.json","oracle.json","report-text.json"):
            pin(folder/file,256*1024)
    return pins


def load(root):
    from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult
    from .campaign164_packet import read_packet
    from .stage3164_native_packet import read_packet as read_extra
    pins = input_pins(root)
    values = {}
    for name,(relative,sha,preset) in SOURCES.items():
        folder = root/PARENT/relative
        cold = read_extra(folder) if name == "shared" else read_packet(folder)
        metadata = json.loads((folder/"public-metadata.json").read_bytes())
        if metadata.get("financial_contract") != "native_currency_v1":
            raise ValueError("actual public native financial metadata required")
        result = NativeFinancialReplayResult(cold.native,MappingProxyType(metadata),cold.observation_history)
        values[name] = dict(result=result,preset=preset,manifest_sha256=sha,
            scope="ACTUAL_SAVED_NATIVE_DATA_IN_PUBLIC_RESULT_WRAPPER_NOT_RESTORED_LIVE_OWNER")
    return values,pins


def validate_view(view,result):
    panels = {p.key:p for p in view.panels}
    b = result.observation_history.buffers
    nav = panels["native_history:nav"]
    if b["valid"].any():
        if len(nav.series) != 1:
            raise ValueError("exact retained native NAV series required")
        for actual,expected in ((nav.series[0].x,b["clocks"][:,0]),(nav.series[0].y,b["nav"]),
                                (nav.series[0].valid,b["valid"])):
            np.testing.assert_array_equal(actual,expected)
    elif nav.series or nav.status != "UNAVAILABLE":
        raise ValueError("invalid native NAV cannot become a zero path")
    wallet_keys = set(map(tuple,b["wallet_keys"].tolist()))
    for account,currency in wallet_keys:
        panel = panels[f"native_history:wallet:{account}:{currency}"]
        rows = np.flatnonzero(np.all(b["wallet_keys"] == (account,currency),axis=1))
        samples = np.repeat(np.arange(len(b["nav"])),np.diff(b["wallet_offsets"]))
        original = b["wallet_counts"][rows]
        if any(abs(int(v)) > 2**53 for v in original.ravel()):
            if panel.series or not panel.facts:
                raise ValueError("unsafe integer source cannot become float series")
        else:
            if len(panel.series) != 7:
                raise ValueError("every retained wallet bucket required")
            for i,series in enumerate(panel.series):
                np.testing.assert_array_equal(series.x,b["clocks"][samples[rows],0])
                np.testing.assert_array_equal(series.y,original[:,i].astype(float))
    package = getattr(result.native.order_execution,"packages",None)
    if package is not None:
        schema = {n:(w,c) for n,_d,w,c in package.array_schema}
        def rows(name):
            width,columns = schema[name]
            return [dict(zip(columns,map(int,row),strict=True)) for row in getattr(package,name).reshape(-1,width)]
        expected = [{**ids,**values,"actor_known_disposition":package.leg_dispositions[i],"demand_unit":package.leg_units[i]}
            for i,(ids,values) in enumerate(zip(rows("leg_ids"),rows("leg_values"),strict=True))]
        actual = [json.loads(v) for k,v in panels["native_packages:legs"].facts if k.startswith("Package ")]
        if actual != expected:
            raise ValueError("original package leg rows changed in projection")
    return dict(status="PASS_ACTUAL_SOURCE_TO_PUBLIC_VIEW_NOT_ACCOUNT_REEXECUTION",panels=len(panels),
        native_snapshots=len(b["nav"]),valid_nav=int(b["valid"].sum()),wallet_keys=len(wallet_keys),
        observed_position_rows=len(b["position_lots"]),source_manifest_retained=True)
