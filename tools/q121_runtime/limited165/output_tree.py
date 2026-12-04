"""Check the serialized tree, not just its pre-wrapper Python object depth."""


def validate_depth(value, depth=0):
    if depth > 24:
        raise ValueError("serialized output nesting budget exceeded")
    if isinstance(value, dict):
        for child in value.values():
            validate_depth(child, depth + 1)
    elif isinstance(value, (tuple, list)):
        for child in value:
            validate_depth(child, depth + 1)
