from __future__ import annotations

from flask import Blueprint, jsonify, request, url_for
from sqlalchemy import func
from sqlalchemy.orm import load_only

from models.models import Car
from services.car_service import CarService
from utils.common import success


car_bp = Blueprint("car", __name__)


def car_to_dict(car: Car):
    return {
        "id": car.id,
        "brand": car.brand,
        "series": car.series,
        "model": car.model,
        "price_guide": float(car.price_guide) if car.price_guide is not None else None,
        "price_min": float(car.price_min) if car.price_min is not None else None,
        "fuel_type": car.fuel_type,
        "displacement": car.displacement,
        "max_power": car.max_power,
        "max_torque": car.max_torque,
        "electric_range": car.electric_range,
        "length": car.length,
        "width": car.width,
        "height": car.height,
        "wheelbase": car.wheelbase,
        "seats": car.seats,
        "level": car.level,
        "gearbox": car.gearbox,
        "drive_type": car.drive_type,
        "safety_score": car.safety_score,
        "image_url": car.image_url,
        "feature_json": car.feature_json,
        "detail_url": f"/car/{car.id}",
        "image_proxy_url": url_for("media.car_image", url=car.image_url or "", _external=False),
    }


def car_summary_dict(car: Car):
    return {
        "id": car.id,
        "brand": car.brand,
        "series": car.series,
        "model": car.model,
        "price_guide": float(car.price_guide) if car.price_guide is not None else None,
        "fuel_type": car.fuel_type,
        "electric_range": car.electric_range,
        "wheelbase": car.wheelbase,
        "gearbox": car.gearbox,
        "image_url": car.image_url,
        "detail_url": f"/car/{car.id}",
        "image_proxy_url": url_for("media.car_image", url=car.image_url or "", _external=False),
    }


@car_bp.get("")
def list_cars():
    filters = {
        "page": request.args.get("page", 1, type=int),
        "limit": request.args.get("limit", 20, type=int),
        "brand": request.args.get("brand"),
        "fuel_type": request.args.get("fuel_type"),
        "price_min": request.args.get("price_min", type=float),
        "price_max": request.args.get("price_max", type=float),
        "keyword": request.args.get("keyword"),
    }
    items, total = CarService.query_cars(filters)
    return jsonify(
        {
            "total": total,
            "page": filters["page"],
            "limit": filters["limit"],
            "pages": (total + filters["limit"] - 1) // filters["limit"] if filters["limit"] else 1,
            "items": [car_summary_dict(item) for item in items],
        }
    )


@car_bp.get("/<int:car_id>")
def get_car(car_id: int):
    return jsonify(success(car_to_dict(Car.query.get_or_404(car_id))))


@car_bp.get("/meta/options")
def car_options():
    brands = [row[0] for row in Car.query.with_entities(Car.brand).filter(Car.brand.isnot(None)).distinct().order_by(Car.brand).all()]
    fuels = [row[0] for row in Car.query.with_entities(Car.fuel_type).filter(Car.fuel_type.isnot(None)).distinct().order_by(Car.fuel_type).all()]
    price_range = Car.query.with_entities(func.min(Car.price_guide), func.max(Car.price_guide)).first()
    return jsonify(
        success(
            {
                "brands": brands,
                "fuel_types": fuels,
                "price_min": float(price_range[0]) if price_range and price_range[0] is not None else None,
                "price_max": float(price_range[1]) if price_range and price_range[1] is not None else None,
            }
        )
    )


@car_bp.post("/compare")
def compare():
    car_ids = (request.get_json() or {}).get("car_ids", [])
    cars = CarService.compare(car_ids)
    return jsonify(success([car_to_dict(car) for car in cars]))
