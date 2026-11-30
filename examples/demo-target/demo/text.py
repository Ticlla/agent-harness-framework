def slug(title):
    return "-".join(title.lower().split())


def parse_version(value):
    parts = value.split(".")
    if len(parts) != 3:
        raise ValueError("expected MAJOR.MINOR.PATCH, got %r" % value)
    return tuple(int(p) for p in parts)
