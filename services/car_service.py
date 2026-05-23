from __future__ import annotations

from sqlalchemy import or_
from sqlalchemy.orm import load_only

from dao.db import paginate
from models.models import Car


class CarService:
    @staticmethod
    def query_cars(filters: dict):
        query = Car.query
        if filters.get("brand"):
            query = query.filter(Car.brand == filters["brand"])
        if filters.get("fuel_type"):
            query = query.filter(Car.fuel_type == filters["fuel_type"])
        if filters.get("price_min") is not None:
            query = query.filter(Car.price_guide >= filters["price_min"])
        if filters.get("price_max") is not None:
            query = query.filter(Car.price_guide <= filters["price_max"])
        if filters.get("keyword"):
            keyword = f"%{filters['keyword']}%"
            query = query.filter(or_(Car.model.like(keyword), Car.series.like(keyword)))
        query = query.options(
            load_only(
                Car.id,
                Car.brand,
                Car.series,
                Car.model,
                Car.price_guide,
                Car.fuel_type,
                Car.electric_range,
                Car.wheelbase,
                Car.gearbox,
                Car.image_url,
            )
        )
        query = query.order_by(Car.id.desc())
        return paginate(query, filters["page"], filters["limit"])

    @staticmethod
    def compare(car_ids: list[int]):
        return Car.query.filter(Car.id.in_(car_ids)).all()
