"""Exact Git preimages for the historical Controller source guards."""
from hashlib import sha256
import subprocess


def reviewed_controller_sources(root, pins, tmp_path_factory, *, commit=None):
    """Stage reviewed Git bytes when a commit is given or the checkout differs."""
    if commit is None:
        if all((root / name).is_file() and sha256((root / name).read_bytes()).hexdigest() == expected
               for name, expected in pins.items()):
            return root
        commit = "7021a23b978c221150ebe61a142007710b833d41"

    staged = tmp_path_factory.mktemp("controller-reviewed-sources")
    for name, expected in pins.items():
        raw = subprocess.check_output(["git", "show", f"{commit}:{name}"], cwd=root)
        assert sha256(raw).hexdigest() == expected, name
        path = staged / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    return staged
