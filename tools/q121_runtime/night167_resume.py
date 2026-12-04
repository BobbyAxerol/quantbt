"""Bind unchanged qualified nodes to the retained namespace-fixture failure."""
import ast
import json
import xml.etree.ElementTree as ET

from .night167 import ROOT,LANE,BASE_LANE,save
from .qualify import digest

MODIFIED='test_pinned_finder_rejects_foreign_and_unpinned_resolution'
SOURCE='tests/tools/test_night167_worker.py'


def normalized(raw,*,after):
    tree=ast.parse(raw)
    for node in tree.body:
        if isinstance(node,ast.ImportFrom) and node.module=='types' and after:
            node.names=[item for item in node.names if item.name!='ModuleType']
        if isinstance(node,ast.FunctionDef) and node.name==MODIFIED and after:
            for item in ast.walk(node):
                test=item.test if isinstance(item,ast.If) else None
                if (isinstance(test,ast.Compare) and isinstance(test.left,ast.Name)
                        and test.left.id=='kind' and len(test.ops)==1 and isinstance(test.ops[0],ast.Eq)
                        and len(test.comparators)==1 and isinstance(test.comparators[0],ast.Constant)
                        and test.comparators[0].value=='namespace'):
                    if [ast.unparse(value) for value in item.body[1:]]!=[
                        'parent = ModuleType(package)', 'parent.__path__ = [str(directory)]',
                        'monkeypatch.setitem(sys.modules, package, parent)']:
                        raise ValueError('N04_UNAPPROVED_NAMESPACE_FIXTURE_DELTA')
                    item.body=item.body[:1]
    return ast.dump(tree,include_attributes=False)


def qualified_reuse():
    old_intent=BASE_LANE/'commands/perftests/intent.json'
    old_xml=BASE_LANE/'perftests-junit.xml'
    before=LANE/'namespace-fixture-before.py'
    expected=json.loads(old_intent.read_bytes())['source_pins'][SOURCE]
    if digest(before)!=expected or normalized(before.read_bytes(),after=False)!=normalized(
            (ROOT/SOURCE).read_bytes(),after=True):
        raise ValueError('N04_REUSE_SOURCE_DEPENDENCY_DIFFERS')
    cases=ET.fromstring(old_xml.read_bytes()).findall('.//testcase')
    passed=[]; failures=[]
    for case in cases:
        node=case.attrib['classname'].replace('.','/')+'.py::'+case.attrib['name']
        if case.find('failure') is not None or case.find('error') is not None:
            failures.append(node)
        elif case.find('skipped') is None and not case.attrib['name'].startswith(MODIFIED+'['):
            passed.append(node)
    if len(cases)!=147 or len(failures)!=1 or MODIFIED not in failures[0] or len(set(passed))!=len(passed):
        raise ValueError('N04_REUSE_TERMINAL_ROSTER_DIFFERS')
    result=dict(status='REUSE_UNCHANGED_NODES_ONLY',qualified_reused_nodes=passed,
        requalify_entire_modified_parameter_family=True,retained_failures=failures,
        original_junit_sha256=digest(old_xml),original_source_sha256=expected,
        current_source_sha256=digest(ROOT/SOURCE),reused_count=len(passed))
    save(LANE/'qualified-reuse.json',result)
    return ['--deselect='+node for node in passed]
