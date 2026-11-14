"""Read the restricted literal schemas of the authenticated Rust emitters."""
import ast
import json
import re

from .controller_output_inventory import ROOT, verify_build_sources
from .limited165.actual_domains import domain
from .limited165.wire_schema import need

PREFIX = "rust/native_event/src/order_output/"
STRING = r'"(?:\\.|[^"\\])*"'


def _strings(source):
    return tuple(json.loads(row) for row in re.findall(STRING, source))


def schemas(*, root=ROOT):
    pins = verify_build_sources(root)
    result = []
    for name in ("commands", "orders", "instruments", "reports", "account", "rules"):
        path = PREFIX + name + ".rs"
        need(path in pins, "schema emitter source binding")
        source = (root / path).read_text()
        constants = {key: _strings(value) for key, value in re.findall(
            r"const\s+(\w+):\s*&\[&str\]\s*=\s*&\[([^;]+)\];", source, re.S)}
        marker = "fn schemas("
        need(source.count(marker) == 1, "unique static schemas function")
        body = source.split(marker, 1)[1]
        pattern = r"(" + STRING + r")\s*,\s*(" + STRING + r")\s*,\s*(&\[[^\]]*\]|[A-Z_]+)\s*[,)]"
        rows = re.findall(pattern, body, re.S)
        expected = 17 if name == "reports" else body.count("schema(")
        need(len(rows) == expected and expected > 0, "complete restricted schema grammar")
        for label, dtype, columns in rows:
            columns = _strings(columns) if columns.startswith("&[") else constants[columns]
            label = json.loads(label)
            if name == "reports":
                label = "report_" + label
            result.append((label, json.loads(dtype), len(columns), list(columns)))
    source = (root / (PREFIX + "codes.rs")).read_text()
    match = re.search(r"fn schema\(\) -> Vec<EnumSchema>\s*\{\s*(vec!\[.*\])\s*\}\s*$", source, re.S)
    need(match is not None, "complete enum literal function")
    enums = ast.literal_eval(match[1].replace("vec!", ""))
    need(len(result) == 75 and len({row[0] for row in result}) == 75
         and len(enums) == 12, "complete fixed schema roster")
    for row in result:
        need(row[0].isascii() and all(column.isascii() for column in row[3]), "ASCII schema labels")
    return result, enums


def schema_layouts(*, root=ROOT):
    arrays, enums = schemas(root=root)
    return domain(arrays), domain(enums)
