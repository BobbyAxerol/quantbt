"""Tiny authored output sources are parsed and hashed, never imported or executed."""
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime import carry167_preparation_dependencies as deps
from .test_carry167_preparation_dependencies import fixture, verify


OUTPUT_SOURCE = "tools/q121_runtime/carry167_study_provenance.py"
DISPOSITION = "EXACT_OUTPUT_PARTITION_ONLY_PREPARATION_EXCEPTION"
OLD_ASSIGNMENT = b'page_rows = 1 if table == "public_meta_snapshots" else self.page_rows'
NEW_ASSIGNMENT = (
    b'page_rows = 1 if table in {"public_meta_snapshots", '
    b'"public_wfo_metadata", "public_result_metadata"} else self.page_rows'
)
BEFORE = b'''"""Authored source, never execute."""
import authored_output_dependency

OUTPUT_KIND = "tiny"

class Other:
    def unchanged(self):
        return OUTPUT_KIND

class StudySink(BaseSink):
    @rows_hook
    def rows(self, table: str, values=(), *, include=True) -> object:
        marker = "unchanged"
        page_rows = 1 if table == "public_meta_snapshots" else self.page_rows
        yield table, page_rows, values, marker, include

    def finish(self):
        return OUTPUT_KIND

def untouched():
    return OUTPUT_KIND
'''
AFTER = BEFORE.replace(OLD_ASSIGNMENT, NEW_ASSIGNMENT)


def altered(raw, old, new):
    assert raw.count(old) == 1
    return raw.replace(old, new, 1)


def test_only_exact_output_partition_assignment_is_admitted():
    assert len(BEFORE) + len(AFTER) < 1024**2
    assert deps.output_partition_only_change(BEFORE, AFTER) is None


@pytest.mark.parametrize("side", ["before", "after", "both"])
def test_whitespace_comments_quotes_and_parentheses_are_only_ast_differences(side):
    before, after = BEFORE, AFTER

    def restyled(raw):
        raw = raw.replace(b'"public_meta_snapshots"', b"'public_meta_snapshots'")
        raw = raw.replace(b'"public_wfo_metadata"', b"'public_wfo_metadata'")
        raw = raw.replace(b'"public_result_metadata"', b"'public_result_metadata'")
        raw = raw.replace(b"page_rows = 1 if ", b"page_rows = (1 if ")
        raw = raw.replace(b" else self.page_rows\n", b" else self.page_rows)  # authored comment\n")
        return b"# no source execution\n\n" + raw.replace(b"        marker =", b"        marker  =")

    if side in {"before", "both"}:
        before = restyled(before)
    if side in {"after", "both"}:
        after = restyled(after)
    assert deps.output_partition_only_change(before, after) is None


@pytest.mark.parametrize(("old", "new"), [
    (b'"unchanged"', b'"arbitrary row mutation"'),
    (b"yield table, page_rows, values, marker, include", b"yield table, 99, values, marker, include"),
    (b"        yield table,", b"        arbitrary_row_operation()\n        yield table,"),
    (b"    def finish(self):\n        return OUTPUT_KIND", b"    def finish(self):\n        return 9"),
    (b"def untouched():\n    return OUTPUT_KIND", b"def untouched():\n    return 9"),
    (b"def unchanged(self):\n        return OUTPUT_KIND", b"def unchanged(self):\n        return 9"),
    (b"import authored_output_dependency", b"import unexpected_dependency"),
    (b"import authored_output_dependency", b"import authored_output_dependency\nimport extra_dependency"),
    (b'OUTPUT_KIND = "tiny"', b'OUTPUT_KIND = "changed"'),
    (b'OUTPUT_KIND = "tiny"', b'OUTPUT_KIND = "tiny"\nEXTRA_GLOBAL = 7'),
    (b"table: str", b"table: bytes"),
    (b"values=()", b"values=None"),
    (b"include=True", b"include=False"),
    (b"*, include=True", b"include=True"),
    (b"-> object", b"-> list"),
    (b"    @rows_hook\n", b"    @other_rows_hook\n"),
    (b"    @rows_hook\n", b"    @rows_hook\n    @extra_hook\n"),
    (b"    @rows_hook\n", b""),
    (b"class StudySink(BaseSink):", b"class StudySink(OtherBase):"),
    (b"class StudySink(BaseSink):", b"class StudySink:"),
    (b"class StudySink(BaseSink):", b"@class_hook\nclass StudySink(BaseSink):"),
    (b"    def rows(", b"    async def rows("),
])
def test_every_non_assignment_ast_change_is_rejected(old, new):
    with pytest.raises(ValueError):
        deps.output_partition_only_change(BEFORE, altered(AFTER, old, new))


@pytest.mark.parametrize("assignment", [
    OLD_ASSIGNMENT,
    NEW_ASSIGNMENT.replace(b"public_wfo_metadata", b"private_wfo_metadata"),
    NEW_ASSIGNMENT.replace(b'"public_result_metadata"}', b'"public_result_metadata", "extra"}'),
    NEW_ASSIGNMENT.replace(b', "public_wfo_metadata"', b""),
    NEW_ASSIGNMENT.replace(b'"public_result_metadata"}', b'"public_result_metadata", "public_result_metadata"}'),
    NEW_ASSIGNMENT.replace(b'{"public_meta_snapshots", "public_wfo_metadata"',
        b'{"public_wfo_metadata", "public_meta_snapshots"'),
    NEW_ASSIGNMENT.replace(b"{", b"[").replace(b"}", b"]"),
    NEW_ASSIGNMENT.replace(b"table in", b"table not in"),
    NEW_ASSIGNMENT.replace(b"1 if table", b"2 if table"),
    NEW_ASSIGNMENT.replace(b"1 if table", b"True if table"),
    NEW_ASSIGNMENT.replace(b"else self.page_rows", b"else 1"),
    NEW_ASSIGNMENT.replace(b"else self.page_rows", b"else self.other_page_rows"),
    NEW_ASSIGNMENT.replace(b"1 if table", b"self.page_rows if table").replace(b"else self.page_rows", b"else 1"),
    NEW_ASSIGNMENT.replace(b"page_rows =", b"other_rows ="),
    NEW_ASSIGNMENT.replace(b"page_rows =", b"self.page_rows ="),
    NEW_ASSIGNMENT.replace(b"page_rows =", b"page_rows = other_rows ="),
    NEW_ASSIGNMENT.replace(b"page_rows =", b"page_rows: int ="),
])
def test_current_assignment_requires_exact_target_predicate_members_and_branches(assignment):
    with pytest.raises(ValueError):
        deps.output_partition_only_change(BEFORE, altered(AFTER, NEW_ASSIGNMENT, assignment))


@pytest.mark.parametrize("assignment", [
    NEW_ASSIGNMENT,
    OLD_ASSIGNMENT.replace(b"table ==", b"table !="),
    OLD_ASSIGNMENT.replace(b'== "public_meta_snapshots"', b'in {"public_meta_snapshots"}'),
    OLD_ASSIGNMENT.replace(b"1 if table", b"2 if table"),
    OLD_ASSIGNMENT.replace(b"else self.page_rows", b"else 1"),
    OLD_ASSIGNMENT.replace(b"page_rows =", b"other_rows ="),
])
def test_historical_assignment_is_not_an_arbitrary_preimage(assignment):
    with pytest.raises(ValueError):
        deps.output_partition_only_change(altered(BEFORE, OLD_ASSIGNMENT, assignment), AFTER)


@pytest.mark.parametrize(("before", "after"), [(BEFORE, BEFORE), (AFTER, AFTER), (AFTER, BEFORE)])
def test_unchanged_or_reversed_predicate_pair_is_not_the_exception(before, after):
    with pytest.raises(ValueError):
        deps.output_partition_only_change(before, after)


@pytest.mark.parametrize("side", ["before", "after", "both"])
@pytest.mark.parametrize("declaration", ["class", "rows", "async_rows", "assignment", "other_assignment"])
def test_duplicate_declarations_are_rejected_on_either_side(side, declaration):
    def duplicate(raw, assignment):
        if declaration == "class":
            return raw + b"\nclass StudySink:\n    pass\n"
        if declaration in {"rows", "async_rows"}:
            prefix = b"async " if declaration == "async_rows" else b""
            method = b"    " + prefix + b"def rows(self):\n        pass\n\n    def finish(self):"
            return altered(raw, b"    def finish(self):", method)
        extra = assignment if declaration == "assignment" else b"page_rows = 7"
        return altered(raw, assignment, assignment + b"\n        " + extra)

    before = duplicate(BEFORE, OLD_ASSIGNMENT) if side in {"before", "both"} else BEFORE
    after = duplicate(AFTER, NEW_ASSIGNMENT) if side in {"after", "both"} else AFTER
    with pytest.raises(ValueError):
        deps.output_partition_only_change(before, after)


@pytest.mark.parametrize("side", ["before", "after", "both"])
@pytest.mark.parametrize("raw", [
    b"",
    b"class Other:\n    pass\n",
    b"class StudySink:\n    pass\n",
    b"class StudySink:\n    def rows(self):\n        pass\n",
    b"if True:\n    class StudySink:\n        def rows(self):\n            pass\n",
    b"class StudySink:\n    def other(self):\n        def rows(self):\n            pass\n",
])
def test_missing_or_non_top_level_declarations_fail_closed(side, raw):
    before = raw if side in {"before", "both"} else BEFORE
    after = raw if side in {"after", "both"} else AFTER
    with pytest.raises(ValueError):
        deps.output_partition_only_change(before, after)


@pytest.mark.parametrize("side", ["before", "after"])
@pytest.mark.parametrize("raw", [b"\xff", b"\x00", b"class StudySink(:\n", b"def rows(\n"])
def test_malformed_source_bytes_and_syntax_are_rejected(side, raw):
    before, after = (raw, AFTER) if side == "before" else (BEFORE, raw)
    with pytest.raises((ValueError, SyntaxError)):
        deps.output_partition_only_change(before, after)


@pytest.mark.parametrize("side", ["before", "after"])
@pytest.mark.parametrize("raw", [None, "class StudySink: pass", bytearray(BEFORE)])
def test_source_preimages_require_exact_bytes(side, raw):
    before, after = (raw, AFTER) if side == "before" else (BEFORE, raw)
    with pytest.raises(ValueError):
        deps.output_partition_only_change(before, after)


def output_fixture(root, *, before=BEFORE, after=AFTER):
    assert len(before) + len(after) < 1024**2
    value = fixture(root)
    path = root / OUTPUT_SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(after)
    historical_sha, current_sha = store.digest(before), store.digest(after)
    value.historical_seal["pins"][OUTPUT_SOURCE] = historical_sha
    value.historical_seal["source_pins"][OUTPUT_SOURCE] = historical_sha
    value.current_source_pins[OUTPUT_SOURCE] = current_sha
    value.reviewed_source["changed"].append(dict(path=OUTPUT_SOURCE,
        historical_sha256=historical_sha, current_sha256=current_sha))
    return value


def test_dependency_verifier_admits_only_reviewed_pinned_output_partition_exception(tmp_path):
    assert deps.OUTPUT_SOURCE == OUTPUT_SOURCE
    value = output_fixture(tmp_path)
    before = {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    result = verify(value, output_preimage=BEFORE)
    output = [row for row in result["exceptions"] if row["path"] == OUTPUT_SOURCE]
    assert output == [dict(path=OUTPUT_SOURCE,
        historical_sha256=store.digest(BEFORE), current_sha256=store.digest(AFTER), disposition=DISPOSITION)]
    assert result["historical_pins"] == 6
    assert result["historical_source_files"] == 5
    assert len(result["exceptions"]) == 4
    assert result["current_source_pins"][OUTPUT_SOURCE] == store.digest(AFTER)
    assert result["request_builders_called"] == result["financial_invocations"] == 0
    assert before == {str(path): path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}


def test_output_preimage_remains_optional_for_unchanged_existing_fixture(tmp_path):
    assert verify(fixture(tmp_path))["financial_invocations"] == 0


@pytest.mark.parametrize("kind", ["omitted", "none", "wrong_bytes", "current_bytes", "non_bytes"])
def test_changed_output_requires_authenticated_historical_preimage(tmp_path, kind):
    value = output_fixture(tmp_path)
    options = {} if kind == "omitted" else {"output_preimage": {
        "none": None, "wrong_bytes": BEFORE + b"# forged preimage\n",
        "current_bytes": AFTER, "non_bytes": BEFORE.decode("ascii"),
    }[kind]}
    with pytest.raises(ValueError):
        verify(value, **options)


@pytest.mark.parametrize("kind", ["historical_hash", "current_hash", "missing_current_pin",
    "wrong_current_pin", "unreviewed", "duplicate_review", "wrong_output_path"])
def test_output_review_requires_exact_pair_current_pin_and_named_exception(tmp_path, kind):
    value = output_fixture(tmp_path)
    row = value.reviewed_source["changed"][-1]
    if kind == "historical_hash":
        row["historical_sha256"] = "b" * 64
    elif kind == "current_hash":
        row["current_sha256"] = "b" * 64
    elif kind == "missing_current_pin":
        del value.current_source_pins[OUTPUT_SOURCE]
    elif kind == "wrong_current_pin":
        value.current_source_pins[OUTPUT_SOURCE] = "b" * 64
    elif kind == "unreviewed":
        value.reviewed_source["changed"].pop()
    elif kind == "duplicate_review":
        value.reviewed_source["changed"].append(dict(row))
    else:
        row["path"] = "tools/q121_runtime/not_the_output_source.py"
    with pytest.raises(ValueError):
        verify(value, output_preimage=BEFORE)


def test_unreviewed_output_drift_is_rejected_without_a_preimage(tmp_path):
    value = output_fixture(tmp_path)
    value.reviewed_source["changed"].pop()
    with pytest.raises(ValueError):
        verify(value)


@pytest.mark.parametrize(("old", "new"), [
    (b'"unchanged"', b'"wrong rows body"'),
    (b"    def finish(self):\n        return OUTPUT_KIND", b"    def finish(self):\n        return 7"),
    (b"import authored_output_dependency", b"import new_output_edge"),
    (b"include=True", b"include=False"),
    (NEW_ASSIGNMENT, NEW_ASSIGNMENT.replace(b"public_wfo_metadata", b"unreviewed_metadata")),
    (NEW_ASSIGNMENT, NEW_ASSIGNMENT + b"\n        " + NEW_ASSIGNMENT),
])
def test_even_fully_reviewed_and_repinned_output_cannot_change_other_ast(tmp_path, old, new):
    value = output_fixture(tmp_path, after=altered(AFTER, old, new))
    with pytest.raises(ValueError):
        verify(value, output_preimage=BEFORE)


def test_matching_historical_hash_does_not_waive_the_exact_original_assignment(tmp_path):
    forged_before = altered(BEFORE, OLD_ASSIGNMENT, OLD_ASSIGNMENT.replace(b"1 if", b"7 if"))
    value = output_fixture(tmp_path, before=forged_before)
    with pytest.raises(ValueError):
        verify(value, output_preimage=forged_before)


@pytest.mark.parametrize("side", ["before", "after"])
def test_reviewed_and_pinned_malformed_output_is_not_accepted(tmp_path, side):
    before, after = (b"class StudySink(:\n", AFTER) if side == "before" else (BEFORE, b"\xff")
    value = output_fixture(tmp_path, before=before, after=after)
    with pytest.raises((ValueError, SyntaxError)):
        verify(value, output_preimage=before)
