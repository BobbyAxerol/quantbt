"""New metadata grant; reuses the old bounded reader without changing its scope."""
from __future__ import annotations

from datetime import datetime, timezone
import ast
import hashlib
from http.client import HTTPSConnection, HTTPException
import json
from pathlib import Path
import time
from urllib.parse import parse_qs, urlsplit

from ..cold165.catalog import read_body
from ..observed_slice import _json_bytes, _write_new


def save(path, value):
    _write_new(path, _json_bytes(value))


def validate_url(url, *, derived=False):
    parsed = urlsplit(url)
    paths = {
        "www.okx.com": {
            "/cdn/assets/okfe/broker-center/assets/brokerHistory-DF7doxYI.js"},
        "pypi.org": {"/pypi/python-okx/json"},
        "raw.githubusercontent.com": {
            "/okxapi/python-okx/master/okx/PublicData.py",
            "/okxapi/python-okx/master/okx/consts.py"},
    }
    permitted = (parsed.hostname == "www.okx.com"
                 and parsed.path == "/api/v5/public/market-data-history"
                 and bool(parsed.query)) if derived else (
                     parsed.path in paths.get(parsed.hostname, set()) and not parsed.query)
    if (parsed.scheme != "https" or parsed.username or parsed.password
            or parsed.fragment or parsed.port not in (None, 443) or not permitted):
        raise ValueError("unregistered public metadata route")
    return parsed


class MetadataGrant:
    """No retries, redirects, archive reads or access to environment credentials."""

    def __init__(self, plan, output, *, connection=HTTPSConnection):
        self.plan, self.output, self.connection = plan, Path(output), connection
        if (plan["maximum_requests"] != 8 or plan["maximum_body_bytes"] != 2 * 1024**2
                or plan["maximum_per_body_bytes"] != 512 * 1024
                or plan["total_seconds"] != 300):
            raise ValueError("metadata grant differs from owner limits")
        for row in plan["objects"]:
            validate_url(row["url"])
        self.deadline = time.monotonic() + 280
        self.rows = []
        # Durable spent intents prevent resuming a crashed request as a free retry.
        self.intents = [json.loads(p.read_bytes()) for p in self.output.glob("*.intent.json")]
        self.derived = []

    def register_derived(self, rows, witness):
        if self.derived or len(rows) > 4 or not witness:
            raise ValueError("derived schema witness or roster missing")
        names = {"sdk-public-source.body", "sdk-route-constants.body",
                 "official-history-script.body", "sdk-project-metadata.body"}
        if set(witness) != names:
            raise ValueError("complete primary schema chain required")
        bodies = {}
        for name in names:
            body = (self.output / name).read_bytes()
            record = json.loads((self.output / name.replace(".body", ".json")).read_bytes())
            actual = hashlib.sha256(body).hexdigest()
            if (record["status"] != "COMPLETE" or record["http_status"] != 200
                    or actual != witness[name] or actual != record["body_sha256"]
                    or len(body) != record["body_bytes"]):
                raise ValueError("incomplete or changed primary schema witness")
            bodies[name] = body.decode("utf-8")
        method = next((node for node in ast.walk(ast.parse(bodies["sdk-public-source.body"]))
                       if isinstance(node, ast.FunctionDef) and node.name == "get_market_data_history"), None)
        if (method is None or [arg.arg for arg in method.args.args] !=
                ["self", "module", "instType", "dateAggrType", "begin", "end", "instIdList", "instFamilyList"]
                or "MARKET_DATA_HISTORY = '/api/v5/public/market-data-history'" not in bodies["sdk-route-constants.body"]
                or "https://github.com/okxapi/python-okx" not in bodies["sdk-project-metadata.body"]):
            raise ValueError("primary schema does not establish the approved request")
        bindings = {}
        for node in ast.parse(bodies["sdk-route-constants.body"]).body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
                for target in node.targets:
                    if isinstance(target, ast.Name):
                        bindings[target.id] = node.value.value
        required = {key: key for key in ("module", "instType", "dateAggrType", "begin", "end")}
        params = method.body[0] if method.body else None
        returned = method.body[-1] if method.body else None
        call = returned.value if isinstance(returned, ast.Return) else None
        mapping = ({key.value: value.id for key, value in zip(params.value.keys, params.value.values)
                    if isinstance(key, ast.Constant) and isinstance(value, ast.Name)}
                   if isinstance(params, ast.Assign) and isinstance(params.value, ast.Dict) else {})
        if (bindings.get("GET") != "GET" or bindings.get("MARKET_DATA_HISTORY") != "/api/v5/public/market-data-history"
                or len(method.body) != 4 or mapping != required
                or not isinstance(params.targets[0], ast.Name) or params.targets[0].id != "params"
                or not isinstance(call, ast.Call) or call.keywords
                or not isinstance(call.func, ast.Attribute) or call.func.attr != "_request_with_params"
                or not isinstance(call.func.value, ast.Name) or call.func.value.id != "self"
                or [arg.id if isinstance(arg, ast.Name) else None for arg in call.args] != ["GET", "MARKET_DATA_HISTORY", "params"]):
            raise ValueError("GET/route/required-parameter binding not established")
        for statement, key in zip(method.body[1:3], ("instIdList", "instFamilyList")):
            if (not isinstance(statement, ast.If) or len(statement.body) != 1 or statement.orelse
                    or ast.dump(statement.test) != ast.dump(ast.parse(key + " is not None", mode="eval").body)
                    or ast.dump(statement.body[0]) != ast.dump(ast.parse(f"params['{key}'] = {key}").body[0])):
                raise ValueError("optional instrument binding not established")
        for row in rows:
            parsed = validate_url(row["url"], derived=True)
            query = parse_qs(parsed.query, strict_parsing=True, keep_blank_values=True)
            common = {"instType": ["SPOT"], "dateAggrType": ["daily"],
                      "begin": ["1793750400000"], "end": ["1794009599999"],
                      "instIdList": ["ETH-USDT"]}
            if (query.get("module") not in (["1"], ["4"], ["5"])
                    or {key: value for key, value in query.items() if key != "module"} != common
                    or "e.DAILY=`daily`" not in bodies["official-history-script.body"]):
                raise ValueError("derived instrument/date/parameter scope differs from grant")
            symbol = {"1": "TRADE_HISTORY", "4": "ORDER_BOOK_400", "5": "ORDER_BOOK_5000"}[query["module"][0]]
            if f"e.{symbol}=`{query['module'][0]}`" not in bodies["official-history-script.body"]:
                raise ValueError("module enum not established by primary source")
        save(self.output / "derived-plan.json", {"objects": rows, "schema_witness": witness})
        self.derived = rows

    def fetch(self, row):
        if row not in self.plan["objects"] and row not in self.derived:
            raise ValueError("unsealed metadata object")
        parsed = validate_url(row["url"], derived=row in self.derived)
        if any(x["object"]["id"] == row["id"] or x["object"]["url"] == row["url"]
               for x in self.intents):
            raise ValueError("request already spent; no retry")
        reserved = sum(x["object"]["maximum_bytes"] for x in self.intents)
        if (len(self.intents) >= 8 or not 0 < row["maximum_bytes"] <= 512 * 1024
                or reserved + row["maximum_bytes"] > 2 * 1024**2
                or time.monotonic() >= self.deadline):
            raise ValueError("metadata allowance exhausted")
        intent = {"ordinal": len(self.intents) + 1, "object": row,
                  "reserved_utc": datetime.now(timezone.utc).isoformat()}
        save(self.output / (row["id"] + ".intent.json"), intent)
        self.intents.append(intent)
        body, headers, code, error, conn = b"", {}, None, None, None
        status = "TRANSPORT_FAILURE"
        try:
            conn = self.connection(parsed.hostname,
                timeout=min(25, max(0.1, self.deadline - time.monotonic())))
            conn.request("GET", parsed.path + ("?" + parsed.query if parsed.query else ""),
                         headers={"User-Agent": "QuantBT-Q121165-source-metadata",
                                  "Accept-Encoding": "identity"})
            response = conn.getresponse()
            code = response.status
            status, body, headers = read_body(response, row["maximum_bytes"], self.deadline)
        except (OSError, HTTPException, ValueError) as problem:
            error = {"type": type(problem).__name__}
        finally:
            if conn is not None:
                conn.close()
            record = {"id": row["id"], "url": row["url"], "ordinal": intent["ordinal"],
                      "status": status, "http_status": code, "error": error,
                      "body_bytes": len(body), "body_sha256": hashlib.sha256(body).hexdigest(),
                      "headers": headers, "retrieved_utc": datetime.now(timezone.utc).isoformat(),
                      "historical_available_at": None}
            _write_new(self.output / (row["id"] + ".body"), body)
            save(self.output / (row["id"] + ".json"), record)
            self.rows.append(record)
        return record, body


def probe_complete(rows, skipped, expected_count):
    return not skipped and len(rows) == expected_count and all(
        row["status"] == "COMPLETE" and row["http_status"] == 200 for row in rows)
