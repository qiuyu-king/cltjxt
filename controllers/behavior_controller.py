from __future__ import annotations

from flask import Blueprint, jsonify, request

from controllers.user_controller import require_auth
from models.models import Car
from services.behavior_service import BehaviorService
from utils.common import success


behavior_bp = Blueprint("behavior", __name__)


@behavior_bp.post("")
@require_auth
def record_behavior():
    data = request.get_json() or {}
    if not data.get("car_id") or not data.get("behavior_type"):
        return jsonify({"code": 400, "message": "car_id and behavior_type required"}), 400
    BehaviorService.record(request.user_id, int(data["car_id"]), data["behavior_type"], data.get("weight"))
    return jsonify(success())


@behavior_bp.get("")
def list_behaviors():
    user_id = request.args.get("user_id", type=int)
    page = request.args.get("page", 1, type=int)
    limit = request.args.get("limit", 10, type=int)
    behavior_type = request.args.get("behavior_type")
    rows, total = BehaviorService.get_history_page(user_id, page=page, limit=limit, behavior_type=behavior_type)
    car_map = {car.id: car for car in Car.query.filter(Car.id.in_([row.car_id for row in rows])).all()} if rows else {}
    return jsonify(
        success(
            {
                "items": [
                    {
                        "id": row.id,
                        "user_id": row.user_id,
                        "car_id": row.car_id,
                        "behavior_type": row.behavior_type,
                        "weight": float(row.weight),
                        "timestamp": row.timestamp.isoformat(),
                        "car_info": {
                            "id": car_map[row.car_id].id,
                            "brand": car_map[row.car_id].brand,
                            "series": car_map[row.car_id].series,
                            "model": car_map[row.car_id].model,
                            "price_guide": float(car_map[row.car_id].price_guide) if car_map[row.car_id].price_guide is not None else None,
                        } if row.car_id in car_map else None,
                    }
                    for row in rows
                ],
                "total": total,
                "page": page,
                "limit": limit,
                "pages": (total + limit - 1) // limit if limit else 1,
            }
        )
    )
