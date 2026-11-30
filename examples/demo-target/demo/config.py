DEFAULTS = {"retries": 2, "timeout": 30}


def load(overrides=None):
    cfg = dict(DEFAULTS)
    cfg.update(overrides or {})
    return cfg
