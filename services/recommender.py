from __future__ import annotations

from collections import defaultdict
from decimal import Decimal
from time import time

import numpy as np
from flask import url_for
from sqlalchemy.orm import load_only

from models.models import Behavior, Car, CarSimilarity, HotCar, User
from services.behavior_service import DEFAULT_WEIGHTS


CAR_FEATURE_CACHE = {"expires_at": 0, "cars": [], "matrix": None, "feature_names": []}


class RecommenderService:
    @staticmethod
    def get_recommendations(user_id: int, top_n: int = 10):
        user = User.query.get_or_404(user_id)
        user_behaviors = Behavior.query.filter_by(user_id=user_id).order_by(Behavior.timestamp.desc()).all()
        if not user_behaviors:
            return RecommenderService._hot_recommendations(top_n, user)

        interacted = defaultdict(float)
        for row in user_behaviors:
            interacted[row.car_id] += float(row.weight or DEFAULT_WEIGHTS.get(row.behavior_type, 1.0))

        cars, matrix, feature_names = RecommenderService._get_cached_car_features()
        if not cars:
            return []

        allowed_ids = RecommenderService._allowed_car_ids(user, cars)
        excluded_ids = set(interacted.keys())

        cf_scores, cf_reasons = RecommenderService._item_cf(interacted, allowed_ids)
        cb_scores, cb_reasons = RecommenderService._content_based(
            user, cars, matrix, feature_names, excluded_ids, allowed_ids
        )

        alpha = 0.7 if len(cf_scores) >= 5 else 0.2
        combined = defaultdict(float)
        reasons = {}

        for car_id, score in cf_scores.items():
            combined[car_id] += alpha * score
            reasons.setdefault(car_id, cf_reasons.get(car_id))

        for car_id, score in cb_scores.items():
            combined[car_id] += (1 - alpha) * score
            reasons.setdefault(car_id, cb_reasons.get(car_id))

        ranked = sorted(combined.items(), key=lambda item: item[1], reverse=True)[:top_n]
        return RecommenderService._build_response(ranked, reasons, cars)

    @staticmethod
    def _item_cf(interacted: dict[int, float], allowed_ids: set[int]):
        scores = defaultdict(float)
        reasons = {}
        source_cars = {car.id: car for car in Car.query.filter(Car.id.in_(interacted.keys())).all()}
        rows = (
            CarSimilarity.query.filter(CarSimilarity.car_id_1.in_(interacted.keys()))
            .order_by(CarSimilarity.car_id_1.asc(), CarSimilarity.similarity.desc())
            .all()
        )

        per_source_count = defaultdict(int)
        for row in rows:
            if row.car_id_2 in interacted or row.car_id_2 not in allowed_ids:
                continue
            if per_source_count[row.car_id_1] >= 20:
                continue

            per_source_count[row.car_id_1] += 1
            weight = interacted.get(row.car_id_1, 0.0)
            contribution = float(row.similarity) * weight
            scores[row.car_id_2] += contribution
            if row.car_id_2 not in reasons or contribution > reasons[row.car_id_2]["contribution"]:
                source = source_cars.get(row.car_id_1)
                reasons[row.car_id_2] = {
                    "contribution": contribution,
                    "reason": f"因为您喜欢 {source.model if source else '相似车型'}",
                }

        return scores, {key: value["reason"] for key, value in reasons.items()}

    @staticmethod
    def _content_based(
        user: User,
        cars: list[Car],
        matrix: np.ndarray,
        feature_names: list[str],
        excluded_ids: set[int],
        allowed_ids: set[int],
    ):
        profile, reason_hint = RecommenderService._user_profile_vector(user, cars, feature_names)
        scores = RecommenderService._cosine(profile, matrix)

        result_scores = {}
        reasons = {}
        for idx, car in enumerate(cars):
            if car.id in excluded_ids or car.id not in allowed_ids:
                continue
            result_scores[car.id] = float(scores[idx])
            reasons[car.id] = f"因为您偏好 {reason_hint}"
        return result_scores, reasons

    @staticmethod
    def _user_profile_vector(user: User, cars: list[Car], feature_names: list[str]):
        behaviors = Behavior.query.filter_by(user_id=user.id).order_by(Behavior.timestamp.desc()).all()
        car_by_id = {car.id: car for car in cars}
        vectors = []
        recent_car = None
        fuel_scores = defaultdict(float)
        brand_scores = defaultdict(float)
        budget_values = []

        for behavior in behaviors:
            car = car_by_id.get(behavior.car_id)
            if not car:
                continue
            if recent_car is None:
                recent_car = car
            weight = float(behavior.weight or DEFAULT_WEIGHTS.get(behavior.behavior_type, 1.0))
            vector = RecommenderService._vector_from_feature_names(
                RecommenderService._car_feature_dict(car), feature_names
            )
            vectors.append(vector * weight)
            if car.fuel_type:
                fuel_scores[car.fuel_type] += weight
            if car.brand:
                brand_scores[car.brand] += weight
            if car.price_guide is not None:
                budget_values.append(float(car.price_guide))

        if vectors:
            return np.mean(vectors, axis=0), RecommenderService._build_behavior_reason_hint(
                user, recent_car, fuel_scores, brand_scores, budget_values
            )

        virtual = {
            "brand": "",
            "fuel_type": user.preferred_fuel or "不限",
            "price_guide": RecommenderService._mid_budget(user),
            "wheelbase": 2800,
            "electric_range": 500 if user.preferred_fuel in {"纯电", "混动"} else 0,
            "safety_score": 8,
            "max_power": 150,
            "max_torque": 300,
            "seats": 5,
        }
        profile = RecommenderService._vector_from_feature_names(virtual, feature_names)
        return profile, RecommenderService._build_profile_reason_hint(user)

    @staticmethod
    def _budget_value_to_wan(value):
        if value is None:
            return None
        amount = float(value)
        if amount <= 0:
            return None
        return amount / 10000 if amount >= 1000 else amount

    @staticmethod
    def _budget_range_in_wan(user: User):
        return (
            RecommenderService._budget_value_to_wan(user.budget_min),
            RecommenderService._budget_value_to_wan(user.budget_max),
        )

    @staticmethod
    def _mid_budget(user: User):
        budget_min, budget_max = RecommenderService._budget_range_in_wan(user)
        if budget_min is not None and budget_max is not None:
            return (budget_min + budget_max) / 2
        return budget_max or budget_min or 20

    @staticmethod
    def _format_budget_hint(user: User):
        budget_min, budget_max = RecommenderService._budget_range_in_wan(user)
        if budget_min is not None and budget_max is not None:
            return f"{budget_min:g}-{budget_max:g} 万"
        if budget_min is not None:
            return f"{budget_min:g} 万以上"
        if budget_max is not None:
            return f"{budget_max:g} 万以内"
        return ""

    @staticmethod
    def _allowed_car_ids(user: User, cars: list[Car]):
        budget_min, budget_max = RecommenderService._budget_range_in_wan(user)
        if budget_min is None and budget_max is None:
            return {car.id for car in cars}

        allowed = set()
        for car in cars:
            if car.price_guide is None:
                allowed.add(car.id)
                continue
            price = float(car.price_guide)
            if budget_min is not None and price < budget_min:
                continue
            if budget_max is not None and price > budget_max:
                continue
            allowed.add(car.id)
        return allowed

    @staticmethod
    def _build_profile_reason_hint(user: User):
        parts = []
        budget_hint = RecommenderService._format_budget_hint(user)
        if budget_hint:
            parts.append(f"{budget_hint}价位")
        if user.preferred_fuel:
            parts.append(f"{user.preferred_fuel}车型")
        return "、".join(parts) if parts else "您的选车画像"

    @staticmethod
    def _build_behavior_reason_hint(
        user: User,
        recent_car: Car | None,
        fuel_scores: dict[str, float],
        brand_scores: dict[str, float],
        budget_values: list[float],
    ):
        fuel_hint = RecommenderService._resolve_fuel_behavior_hint(fuel_scores)
        if fuel_hint:
            return fuel_hint
        if budget_values:
            avg_budget = sum(budget_values) / len(budget_values)
            return f"{avg_budget:.1f}万左右价位车型"
        if brand_scores:
            top_brand = max(brand_scores.items(), key=lambda item: item[1])[0]
            return f"您最近关注较多的{top_brand}车型"
        if recent_car and recent_car.fuel_type:
            return f"最近浏览的{recent_car.fuel_type}车型"
        budget_hint = RecommenderService._format_budget_hint(user)
        if budget_hint:
            return f"{budget_hint}价位车型"
        if user.preferred_fuel:
            return f"{user.preferred_fuel}车型"
        if recent_car and recent_car.brand:
            return f"最近浏览的{recent_car.brand}车型"
        return "最近浏览过的车型风格"

    @staticmethod
    def _resolve_fuel_behavior_hint(fuel_scores: dict[str, float]):
        if not fuel_scores:
            return ""

        ranked = sorted(fuel_scores.items(), key=lambda item: item[1], reverse=True)
        top_fuel, top_score = ranked[0]
        total_score = sum(fuel_scores.values())
        second_score = ranked[1][1] if len(ranked) > 1 else 0.0

        # 行为太少，或者第一名优势不明显，就不要武断地下结论说“你偏好某种动力”。
        if total_score < 3:
            return ""
        if len(ranked) > 1 and top_score <= second_score * 1.5:
            return ""
        if total_score > 0 and top_score / total_score < 0.6:
            return ""
        return f"您最近关注较多的{top_fuel}车型"

    @staticmethod
    def _car_feature_dict(car: Car):
        return {
            "brand": car.brand or "",
            "fuel_type": car.fuel_type or "",
            "price_guide": float(car.price_guide or 0),
            "wheelbase": car.wheelbase or 0,
            "electric_range": car.electric_range or 0,
            "safety_score": car.safety_score or 0,
            "max_power": car.max_power or 0,
            "max_torque": car.max_torque or 0,
            "seats": car.seats or 5,
        }

    @staticmethod
    def _build_car_matrix(cars: list[Car]):
        rows = [RecommenderService._car_feature_dict(car) for car in cars]
        brands = sorted({row["brand"] for row in rows})
        fuels = sorted({row["fuel_type"] for row in rows})
        feature_names = [f"brand::{name}" for name in brands] + [f"fuel_type::{name}" for name in fuels]
        feature_names += [
            "price_guide",
            "wheelbase",
            "electric_range",
            "safety_score",
            "max_power",
            "max_torque",
            "seats",
        ]
        matrix = np.array(
            [RecommenderService._vector_from_feature_names(row, feature_names) for row in rows], dtype=float
        )

        numeric_start = len(brands) + len(fuels)
        numeric = matrix[:, numeric_start:]
        if numeric.size:
            mins = numeric.min(axis=0)
            maxs = numeric.max(axis=0)
            denom = np.where(maxs - mins == 0, 1, maxs - mins)
            matrix[:, numeric_start:] = (numeric - mins) / denom
        return matrix, feature_names

    @staticmethod
    def _vector_from_feature_names(row: dict, feature_names: list[str]):
        vector = []
        for name in feature_names:
            if name.startswith("brand::"):
                vector.append(1.0 if row.get("brand", "") == name.split("::", 1)[1] else 0.0)
            elif name.startswith("fuel_type::"):
                vector.append(1.0 if row.get("fuel_type", "") == name.split("::", 1)[1] else 0.0)
            else:
                vector.append(float(row.get(name, 0) or 0))
        return np.array(vector, dtype=float)

    @staticmethod
    def _cosine(profile: np.ndarray, matrix: np.ndarray):
        profile_norm = np.linalg.norm(profile)
        matrix_norm = np.linalg.norm(matrix, axis=1)
        denom = np.where(profile_norm * matrix_norm == 0, 1, profile_norm * matrix_norm)
        return np.dot(matrix, profile) / denom

    @staticmethod
    def _hot_recommendations(top_n: int, user: User | None = None):
        hot_rows = HotCar.query.order_by(HotCar.rank_score.desc()).limit(top_n * 3).all()

        cars = (
            Car.query.options(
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
                    Car.drive_type,
                    Car.image_url,
                )
            )
            .filter(Car.id.in_([row.id for row in hot_rows]))
            .all()
            if hot_rows
            else []
        )

        if not cars:
            cars = (
                Car.query.options(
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
                        Car.drive_type,
                        Car.image_url,
                    )
                )
                .order_by(Car.id.desc())
                .limit(top_n * 3)
                .all()
            )
            allowed_ids = RecommenderService._allowed_car_ids(user, cars) if user is not None else {car.id for car in cars}
            filtered = [car for car in cars if car.id in allowed_ids][:top_n]
            return [
                {"car_id": car.id, "score": 0.0, "reason": "热门车型推荐", "car_info": RecommenderService._car_to_dict(car)}
                for car in filtered
            ]

        car_map = {car.id: car for car in cars}
        allowed_ids = RecommenderService._allowed_car_ids(user, cars) if user is not None else set(car_map.keys())

        rows = []
        for row in hot_rows:
            car = car_map.get(row.id)
            if not car or car.id not in allowed_ids:
                continue
            rows.append(
                {
                    "car_id": row.id,
                    "score": float(row.rank_score),
                    "reason": "新用户热门推荐",
                    "car_info": RecommenderService._car_to_dict(car),
                }
            )
            if len(rows) >= top_n:
                break
        return rows

    @staticmethod
    def _build_response(ranked: list[tuple[int, float]], reasons: dict[int, str], cached_cars: list[Car] | None = None):
        if cached_cars is not None:
            cars = {car.id: car for car in cached_cars}
        else:
            cars = {
                car.id: car
                for car in Car.query.options(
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
                        Car.drive_type,
                        Car.image_url,
                    )
                ).filter(Car.id.in_([car_id for car_id, _ in ranked])).all()
            }

        return [
            {
                "car_id": car_id,
                "score": round(score, 4),
                "reason": reasons.get(car_id, "综合偏好推荐"),
                "car_info": RecommenderService._car_to_dict(cars[car_id]),
            }
            for car_id, score in ranked
            if car_id in cars
        ]

    @staticmethod
    def _car_to_dict(car: Car):
        return {
            "id": car.id,
            "brand": car.brand,
            "series": car.series,
            "model": car.model,
            "price_guide": float(car.price_guide) if isinstance(car.price_guide, Decimal) else car.price_guide,
            "fuel_type": car.fuel_type,
            "electric_range": car.electric_range,
            "wheelbase": car.wheelbase,
            "gearbox": car.gearbox,
            "drive_type": car.drive_type,
            "image_url": car.image_url,
            "image_proxy_url": url_for("media.car_image", url=car.image_url or "", _external=False),
        }

    @staticmethod
    def _get_cached_car_features():
        now = time()
        if CAR_FEATURE_CACHE["matrix"] is not None and CAR_FEATURE_CACHE["expires_at"] > now:
            return CAR_FEATURE_CACHE["cars"], CAR_FEATURE_CACHE["matrix"], CAR_FEATURE_CACHE["feature_names"]

        cars = (
            Car.query.options(
                load_only(
                    Car.id,
                    Car.brand,
                    Car.series,
                    Car.model,
                    Car.price_guide,
                    Car.fuel_type,
                    Car.electric_range,
                    Car.wheelbase,
                    Car.max_power,
                    Car.max_torque,
                    Car.seats,
                    Car.safety_score,
                    Car.gearbox,
                    Car.drive_type,
                    Car.image_url,
                )
            )
            .all()
        )
        matrix, feature_names = RecommenderService._build_car_matrix(cars)
        CAR_FEATURE_CACHE["cars"] = cars
        CAR_FEATURE_CACHE["matrix"] = matrix
        CAR_FEATURE_CACHE["feature_names"] = feature_names
        CAR_FEATURE_CACHE["expires_at"] = now + 300
        return cars, matrix, feature_names
