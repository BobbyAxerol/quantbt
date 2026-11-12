"""Upper bytes for the existing indent=2 JSON writer, not a new serializer."""
import json

from .wire_schema import measure, need


def _object(items, depth):
    n = len(items)
    if not n:
        return 2
    # Braces, key/colon-space/value, commas, opening and closing line indents.
    return (2 + sum(len(json.dumps(key, ensure_ascii=True)) + 2 + value for key, value in items)
            + n-1 + n*(1+2*(depth+1)) + 1+2*depth)


def pretty_upper(node, depth=0):
    need(depth <= 24, "pretty JSON nesting domain")
    if node.kind == "array":
        # ClosedCapture uses indices 0000..0255 and retains each alias.
        value = _object([("$array", len(json.dumps("native__a0255")))], depth)
    elif node.kind in {"object", "tuple", "list"}:
        wrapped = node.kind == "object" and (node.class_name is not None or node.tagged)
        inner_depth = depth + int(wrapped)
        if node.kind == "object":
            value = _object([(key, pretty_upper(child, inner_depth+1)) for key, child in node.fields], inner_depth)
        elif node.kind == "list":
            need(node.maximum is not None, "known pretty sequence length")
            n = node.maximum
            values = 0 if not n else n*pretty_upper(node.item, inner_depth+1)
            value = 2 if not n else 2+values+n-1+n*(1+2*(inner_depth+1))+1+2*inner_depth
        else:
            n = len(node.fields)
            values = sum(pretty_upper(child, inner_depth+1) for _, child in node.fields)
            value = 2 if not n else 2+values+n-1+n*(1+2*(inner_depth+1))+1+2*inner_depth
        if wrapped:
            value = _object([("$object", value)], depth)
    else:
        row = measure(node)
        need(row is not None, "known pretty scalar domain")
        value = row[0]
    return max(value, 4) if node.nullable else value
