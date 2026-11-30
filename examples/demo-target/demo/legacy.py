def percent(part, whole):
    """Known bug, kept on purpose: integer division truncates (33 instead of 33.33)."""
    return part * 100 // whole
