"""Verify reusable local artifacts and join regressions for identical wheels."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

from packaging.tags import sys_tags
from packaging.utils import parse_wheel_filename

from . import night168_package as artifacts
from .night168_installer import verify_members
from .runtime_installed import require


def _sealed_archive(ref, expected, distribution, version):
    path = Path(ref['path'])
    require(artifacts.digest(path) == ref['sha256'], f'{distribution} wheel hash changed')
    members = artifacts.wheel_members(path, distribution, version)
    actual = {name: sha256(body).hexdigest() for name, body in members.items()}
    require(actual == expected, f'{distribution} member seal changed')
    return path, members


def reusable_core_artifacts(manifest_path):
    """Reuse producer artifacts when core packaging inputs and retained bytes still match."""
    manifest_path = Path(manifest_path)
    core = json.loads(manifest_path.read_bytes())
    require(core['status'] == 'PASS_LOCAL_SOURCE_EXACT_ARTIFACTS', 'qualified producer required')
    apf, _, package = artifacts.require_source_pins(core['source_pins'])
    require(package == core['package_sources'], 'core package source changed')
    dependencies = manifest_path.with_name('core-build-dependencies.json')
    require(artifacts.digest(dependencies) == core['build_dependencies_sha256'], 'build dependency seal changed')
    backend = json.loads(dependencies.read_bytes())
    for name, expected in backend['input_files'].items():
        require(artifacts.digest(name) == expected, f'offline build dependency changed: {name}')
    sdist = core['artifacts']['sdist']
    require(artifacts.digest(sdist['path']) == sdist['sha256'], 'sdist hash changed')
    members = artifacts.sdist_members(Path(sdist['path']), package)
    require({name: sha256(body).hexdigest() for name, body in members.items()} == core['member_seals']['sdist'],
            'sdist member seal changed')
    for role in ('wheel', 'sdist-wheel'):
        wheel, _ = _sealed_archive(core['artifacts'][role], core['member_seals'][role], 'quantbt-engine', '1.2.1')
        require(apf.verify_artifacts(wheel, Path(sdist['path'])) == package, 'package source join changed')
    return core


def reusable_native_artifact(receipt_path, *, receipt_sha256):
    """Reuse an accepted local native build while its full Rust input tree is exact."""
    receipt_path = artifacts.canonical(Path(receipt_path), exists=True)
    body = receipt_path.read_bytes()
    require(sha256(body).hexdigest() == receipt_sha256, 'native build receipt changed')
    native = json.loads(body)

    raw = subprocess.check_output(['git', 'ls-files', '--cached', '--others', '--exclude-standard',
                                   '-z', '--', 'rust'], cwd=artifacts.ROOT)
    names = set(os.fsdecode(raw).split('\0')) - {''}
    sources = native['rust_sources']
    require(names and names == sources.keys(), 'native Rust source inventory changed')
    for name, expected in sources.items():
        path = artifacts.ROOT / name
        require(path.is_file() and artifacts.digest(path) == expected, f'native Rust source changed: {name}')

    path = Path(native['wheel'])
    _, _, _, tags = parse_wheel_filename(path.name)
    require(any(tag.platform != 'any' for tag in tags.intersection(sys_tags())),
            'native wheel tag is incompatible with this interpreter')
    _, members = _sealed_archive({'path': path, 'sha256': native['wheel_sha256']}, native['members'],
                                  'quantbt-native', '0.4.4')
    extensions = [name for name in members if name.endswith('.so')]
    require(len(extensions) == 1 and extensions[0].startswith('_quantbt_native/')
            and members[extensions[0]].startswith(b'\x7fELF')
            and sha256(members[extensions[0]]).hexdigest() == native['elf_sha256'],
            'native ELF identity changed')
    return native


def regression_inputs(core, native, role, test_inputs):
    """Capture before a run and compare after it, including its actual test inputs."""
    require(role in ('wheel', 'sdist-wheel') and isinstance(test_inputs, dict) and test_inputs,
            'installed role and sealed test inputs required')
    require(core['records_verified'] and core['metadata_parity'] and core['privacy_allowlist'],
            'verified producer manifest required')
    ref = core['artifacts'][role]
    require(artifacts.digest(ref['path']) == ref['sha256']
            and artifacts.digest(native['wheel']) == native['wheel_sha256'], 'installed wheel bytes changed')
    for name, expected in test_inputs.items():
        path = Path(name)
        require(path.is_absolute() and artifacts.digest(path) == expected, f'test input changed: {name}')
    interpreter = Path(sys.executable).resolve(strict=True)
    return dict(core=ref['sha256'], native=native['wheel_sha256'], test_inputs=dict(test_inputs),
                interpreter=artifacts.digest(interpreter), python=sys.version)


def installed_regression_receipt(before, after, junit, *, exit_code, expected_cases):
    """Record the just-executed direct wheel result against the pinned inputs."""
    require(before == after and exit_code == 0, 'installed regression failed or its inputs changed')
    payload = Path(junit).read_bytes()
    rows = list(ElementTree.fromstring(payload).iter('testcase'))
    cases = [(row.get('classname'), row.get('name')) for row in rows]
    bad_tags = {'failure', 'error', 'skipped'}
    require(cases and all(name and case for name, case in cases) and len(set(cases)) == len(cases)
            and not any(child.tag in bad_tags for row in rows for child in row),
            'installed regression has failed, skipped or duplicate cases')
    require(sorted(cases) == sorted(expected_cases), 'installed regression roster changed')
    return dict(inputs=before, junit_sha256=sha256(payload).hexdigest(), cases=len(cases))


def _checked_join(core, native, direct_receipt, test_inputs, direct_junit):
    current = regression_inputs(core, native, 'sdist-wheel', test_inputs)
    direct = regression_inputs(core, native, 'wheel', test_inputs)
    require(current == direct == direct_receipt['inputs'] and direct_receipt['cases'] > 0,
            'wheel bytes or regression inputs changed; run the rebuilt wheel regression')
    require(artifacts.digest(direct_junit) == direct_receipt['junit_sha256'], 'direct regression report changed')
    sdist = core['artifacts']['sdist']
    require(artifacts.digest(sdist['path']) == sdist['sha256'], 'sdist hash changed')
    return current, sdist


def reusable_installed_join(core, native, join_path, test_inputs, *, receipt_sha256, direct_junit, expected_cases):
    """Read a sealed prior installation and regression receipt with no reinstall."""
    body = Path(join_path).read_bytes()
    require(sha256(body).hexdigest() == receipt_sha256, 'installed join receipt changed')
    proof = json.loads(body)
    require(proof['status'] == 'PASS_IDENTICAL_WHEEL_REGRESSION_JOIN'
            and proof['installed_smoke'] == 'PASS', 'successful installed join required')
    shared = proof['shared_regression']
    current, sdist = _checked_join(core, native, shared, test_inputs, direct_junit)
    require(proof['sdist_sha256'] == sdist['sha256'], 'installed join sdist changed')
    require(installed_regression_receipt(current, current, direct_junit, exit_code=0,
                                         expected_cases=expected_cases) == shared,
            'installed regression receipt changed')
    return proof


def join_rebuilt_wheel(core, native, direct_receipt, test_inputs, *, direct_junit, uv, scratch_parent):
    """Fresh offline install and import of the rebuilt wheel, sharing only exact regression evidence."""
    current, sdist = _checked_join(core, native, direct_receipt, test_inputs, direct_junit)
    rebuilt, packages = _sealed_archive(core['artifacts']['sdist-wheel'], core['member_seals']['sdist-wheel'],
                                       'quantbt-engine', '1.2.1')
    native_path, extension = _sealed_archive({'path': native['wheel'], 'sha256': native['wheel_sha256']},
                                               native['members'], 'quantbt-native', '0.4.4')
    require(not packages.keys() & extension.keys(), 'core/native archive member overlap')
    install_budget = (3 * sum(len(body) for body in (*packages.values(), *extension.values()))
                      + rebuilt.stat().st_size + native_path.stat().st_size + 2 * 1024**2)
    workspace = os.statvfs(artifacts.ROOT)
    free = os.statvfs(scratch_parent)
    shared_disk = Path(scratch_parent).stat().st_dev == artifacts.ROOT.stat().st_dev
    require(workspace.f_bavail * workspace.f_frsize >= 5 * 1024**3 + (install_budget if shared_disk else 0),
            'workspace disk reserve is unavailable')
    require(free.f_bavail * free.f_frsize >= install_budget, 'fresh install scratch capacity is unavailable')
    with TemporaryDirectory(prefix='quantbt-wheel-join-', dir=scratch_parent) as root:
        root = Path(root)
        target = root / 'site'
        env = dict(os.environ, TMPDIR=str(root), UV_CACHE_DIR=str(root / 'uv-cache'),
                   XDG_CACHE_HOME=str(root / 'cache'), MPLCONFIGDIR=str(root / 'mpl'),
                   NUMBA_CACHE_DIR=str(root / 'numba'))
        subprocess.run([uv, '--no-config', 'pip', 'install', '--python', sys.executable, '--offline',
            '--no-index', '--no-deps', '--link-mode', 'copy', '--target', target, rebuilt, native_path],
            cwd=root, env=env, check=True, capture_output=True)
        installed = {name: path.read_bytes() for name, path in artifacts.tree_files(target).items()}
        verify_members(installed, {**packages, **extension})
        tools = Path(artifacts.__file__).resolve().parent
        proof = subprocess.check_output([sys.executable, '-I', '-B', '-c', _IMPORT_PROBE, tools, target],
                                        cwd=root, env=env, text=True)
        origins = json.loads(proof)
        require(set(origins) == {'core', 'native'}
                and all(Path(origin).resolve().is_relative_to(target) for origin in origins.values()),
                'wheel import was resolved outside its fresh installation')
    require(not root.exists() and current == regression_inputs(core, native, 'sdist-wheel', test_inputs)
            and artifacts.digest(sdist['path']) == sdist['sha256']
            and artifacts.digest(direct_junit) == direct_receipt['junit_sha256'], 'fresh wheel custody changed')
    return dict(status='PASS_IDENTICAL_WHEEL_REGRESSION_JOIN', installed_smoke='PASS', scratch_removed=str(root),
                installed_imports={name: Path(origin).relative_to(target).as_posix()
                                   for name, origin in origins.items()},
                shared_regression=direct_receipt, sdist_sha256=sdist['sha256'])


_IMPORT_PROBE = """
import json
import sys
sys.path.insert(0, sys.argv[1])
from runtime_installed import bootstrap_only, verify_module_origins
target = bootstrap_only(sys.argv[2])
import _quantbt_native
import quantbt.backends.financial_stream_adapter as core
verify_module_origins(target)
assert callable(_quantbt_native.NativeFeedbackSessionCore.from_financial_stream_v2)
print(json.dumps(dict(core=core.__file__, native=_quantbt_native.__file__)))
"""
