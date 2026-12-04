"""Fresh-process identity probe; use -I outside the checkout for installed B0."""

from __future__ import annotations

import hashlib
import importlib.metadata as metadata
import importlib.util
import json
from pathlib import Path
import platform
import resource
import sys


def probe() -> dict:
    distributions = {}
    for name in ("quantbt-engine", "quantbt-native", "numpy", "pandas", "numba",
                 "optuna", "cmaes", "scipy", "scikit-learn", "matplotlib", "pytest"):
        try:
            dist = metadata.distribution(name)
        except metadata.PackageNotFoundError:
            distributions[name] = {"status": "NOT_INSTALLED"}
            continue
        direct = json.loads(dist.read_text("direct_url.json") or "{}")
        distributions[name] = {"version": dist.version,
                               "editable": bool(direct.get("dir_info", {}).get("editable")),
                               "direct_url_present": bool(direct)}
    modules = {}
    for name in ("quantbt", "_quantbt_native"):
        spec = importlib.util.find_spec(name)
        modules[name] = None if spec is None else spec.origin
    import quantbt
    from quantbt.planning.capabilities import load_rust_capability_snapshot

    status = load_rust_capability_snapshot()
    native = metadata.distribution("quantbt-native")
    binaries = {}
    for item in native.files or ():
        if str(item).endswith((".so", ".pyd")):
            path = Path(native.locate_file(item))
            binaries[str(item)] = hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "python": platform.python_version(), "platform": platform.platform(),
        "machine": platform.machine(), "libc": platform.libc_ver(),
        "prefix": sys.prefix, "modules": modules,
        "distributions": distributions, "imported_core_version": quantbt.__version__,
        "native": {"available": status.available, "compatible": status.compatible,
                   "executable": status.executable, "version": status.version,
                   "api_version": status.api_version, "reason": status.reason,
                   "fingerprint": status.fingerprint, "capabilities": dict(status.capabilities),
                   "semantic_descriptor": dict(status.semantic_descriptor),
                   "binary_sha256": binaries},
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    }


if __name__ == "__main__":
    print(json.dumps(probe(), sort_keys=True, allow_nan=False))
