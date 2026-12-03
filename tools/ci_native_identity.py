"""Pin the installed CI extension to the preceding workflow-built native wheel."""

import argparse
from email.parser import BytesParser
from hashlib import sha256
from importlib import metadata
import json
from pathlib import Path
import sys
import tomllib
import zipfile

from tools.check_release_artifacts import inspect_artifact
from tools.verify_wheels import sha256_file


def native_extension_sha256(archive: zipfile.ZipFile) -> str:
    extensions = [name for name in archive.namelist() if name.endswith((".so", ".pyd", ".dylib"))]
    if len(extensions) != 1:
        raise ValueError("exactly one native extension is required")
    return sha256(archive.read(extensions[0])).hexdigest()


def verify(wheel, *, loaded_path, loaded_version, expected_version, prefix, loaded_package=None):
    if Path(loaded_path).is_symlink():
        raise ValueError("native extension must not be a symlink")
    wheel, loaded_path, prefix = Path(wheel), Path(loaded_path).resolve(), Path(prefix).resolve()
    wheel_hash = sha256_file(wheel)
    if inspect_artifact(wheel):
        raise ValueError("native wheel allowlist/privacy failed")
    package_identity = {}
    with zipfile.ZipFile(wheel) as archive:
        descriptors = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        if len(descriptors) != 1:
            raise ValueError("exactly one distribution metadata member is required")
        package = BytesParser().parsebytes(archive.read(descriptors[0]))
        if (package["Name"] != "quantbt-native" or package["Version"] != expected_version
                or loaded_version != expected_version):
            raise ValueError("native wheel/installed version differs from source declaration")
        expected = native_extension_sha256(archive)
        if loaded_package is not None:
            wrapper = Path(loaded_package)
            member = "_quantbt_native/__init__.py"
            if (wrapper.resolve() != wrapper or not wrapper.is_file()
                    or wrapper.name != "__init__.py" or wrapper.parent.name != "_quantbt_native"
                    or wrapper.parent != loaded_path.parent or archive.namelist().count(member) != 1):
                raise ValueError("U09 requires the canonical loaded wrapper beside the verified extension")
            expected_wrapper = sha256(archive.read(member)).hexdigest()
            if sha256_file(wrapper) != expected_wrapper:
                raise ValueError("loaded native package wrapper differs from workflow-built wheel")
            package_identity = dict(installed_package=wrapper.as_posix(), package_sha256=expected_wrapper)
    if prefix not in loaded_path.parents:
        raise ValueError("native extension is outside the selected CI environment")
    if sha256_file(loaded_path) != expected:
        raise ValueError("installed native extension differs from workflow-built wheel")
    if sha256_file(wheel) != wheel_hash:
        raise ValueError("workflow-built native wheel changed during installed verification")
    return dict(schema="quantbt.ci.native_wheel_identity.v1", wheel=wheel.as_posix(),
        wheel_sha256=wheel_hash, extension_sha256=expected,
        installed_extension=loaded_path.as_posix(), native_version=loaded_version,
        scope="installed bytes match supplied wheel; source lineage belongs to preceding workflow build",
        publication=False, **package_identity)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel-dir", type=Path, required=True)
    parser.add_argument("--github-env", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--export-u09", action="store_true")
    args = parser.parse_args()
    wheels = list(args.wheel_dir.glob("quantbt_native-*.whl"))
    if len(wheels) != 1:
        raise ValueError("one freshly built native wheel is required")
    import _quantbt_native as native
    package = Path(native.__file__)
    origin = package.resolve()
    if origin.suffix not in {".so", ".pyd", ".dylib"}:
        files = list(origin.parent.glob("*.so")) + list(origin.parent.glob("*.pyd")) + list(origin.parent.glob("*.dylib"))
        if len(files) != 1:
            raise ValueError("one installed native extension is required")
        origin = files[0]
    if args.export_u09:
        loaded = sys.modules.get("_quantbt_native._quantbt_native")
        if loaded is None or Path(loaded.__file__) != origin:
            raise ValueError("U09 requires the loaded extension from the workflow-installed package")
    root = Path(__file__).resolve().parents[1]
    declared = tomllib.loads((root / "rust/native_event/pyproject.toml").read_text())["project"]["version"]
    receipt = verify(wheels[0], loaded_path=origin, loaded_version=metadata.version("quantbt-native"),
                     expected_version=declared, prefix=sys.prefix,
                     loaded_package=package if args.export_u09 else None)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x") as stream:
        json.dump(receipt, stream, indent=2, sort_keys=True)
    with args.github_env.open("a") as stream:
        stream.write("QUANTBT_REPAIR_NATIVE_SHA256=" + receipt["extension_sha256"] + "\n")
        if args.export_u09:
            stream.write("QUANTBT_U09_NATIVE_PACKAGE_ORIGIN=" + receipt["installed_package"] + "\n")
            stream.write("QUANTBT_U09_NATIVE_EXTENSION_ORIGIN=" + receipt["installed_extension"] + "\n")
            stream.write("QUANTBT_U09_NATIVE_EXTENSION_SHA256=" + receipt["extension_sha256"] + "\n")
    print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    main()
