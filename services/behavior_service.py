from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import case, func

from dao.db import commit
from extensions import db
from models.models import Behavior


# 这些权重不是“绝对真理”，只是表达兴趣强弱的一个简单规则。
DEFAULT_WEIGHTS = {"view": 0.5, "favorite": 2.0, "compare": 1.0, "search": 0.3}


class BehaviorService:
    @staticmethod
    def record(user_id: int, car_id: int, behavior_type: str, weight: float | None = None) -> Behavior:
        behavior = Behavior(
            user_id=user_id,
            car_id=car_id,
            behavior_type=behavior_type,
            weight=weight if weight is not None else DEFAULT_WEIGHTS.get(behavior_type, 1.0),
        )
        db.session.add(behavior)
        commit()
        return behavior

    @staticmethod
    def get_history(user_id: int):
        return Behavior.query.filter_by(user_id=user_id).order_by(Behavior.timestamp.desc()).all()

    @staticmethod
    def get_history_page(user_id: int, page: int = 1, limit: int = 10, behavior_type: str | None = None):
        query = Behavior.query.filter_by(user_id=user_id)
        if behavior_type:
            query = query.filter_by(behavior_type=behavior_type)

        total = query.count()
        items = (
            query.order_by(Behavior.timestamp.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )
        return items, total

    @staticmethod
    def recent_hot_scores(days: int = 7):
        since = datetime.utcnow() - timedelta(days=days)
        score_expr = func.sum(
            case(
                # 热门榜更偏向“近期明显兴趣”，所以收藏权重大于浏览。
                (Behavior.behavior_type == "view", Behavior.weight * 0.3),
                (Behavior.behavior_type == "favorite", Behavior.weight * 1.5),
                (Behavior.behavior_type == "compare", Behavior.weight * 0.8),
                else_=Behavior.weight,
            )
        )
        return (
            db.session.query(Behavior.car_id, score_expr.label("rank_score"))
            .filter(Behavior.timestamp >= since)
            .group_by(Behavior.car_id)
            .all()
        )
