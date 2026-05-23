from __future__ import annotations

import re
from decimal import Decimal


def success(data=None, **kwargs):
    payload = {"code": 200, "message": "success"}
    if data is not None:
        payload["data"] = data
    payload.update(kwargs)
    return payload


def extract_number(value, cast=int):
    if value in (None, "", "-"):
        return None
    if isinstance(value, (int, float, Decimal)):
        return cast(value)
    match = re.search(r"-?\d+(?:\.\d+)?", str(value))
    if not match:
        return None
    return cast(float(match.group()))
