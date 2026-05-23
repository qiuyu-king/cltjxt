from __future__ import annotations

from io import BytesIO

import requests
from flask import Blueprint, Response, request, send_file


media_bp = Blueprint("media", __name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    )
}


def placeholder_svg(label: str = "No Image"):
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="640" height="360">
      <rect width="100%" height="100%" fill="#ece8de"/>
      <text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle"
            fill="#6b7280" font-family="Segoe UI, PingFang SC, sans-serif" font-size="28">{label}</text>
    </svg>
    """.strip()
    return Response(svg, mimetype="image/svg+xml")


@media_bp.get("/car-image")
def car_image():
    url = request.args.get("url", "").strip()
    if not url.startswith("http"):
        return placeholder_svg()
    try:
        resp = requests.get(url, headers=HEADERS, timeout=8)
        resp.raise_for_status()
        content_type = resp.headers.get("Content-Type", "image/jpeg")
        return send_file(BytesIO(resp.content), mimetype=content_type, max_age=86400)
    except Exception:
        return placeholder_svg()
