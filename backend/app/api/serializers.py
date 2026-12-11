"""Conversion ORM -> dict JSON."""
from datetime import datetime


def row(obj, exclude=()):
    out = {}
    for c in obj.__table__.columns:
        if c.name in exclude:
            continue
        v = getattr(obj, c.name)
        out[c.name] = v.isoformat() if isinstance(v, datetime) else v
    return out
