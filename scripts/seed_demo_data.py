from __future__ import annotations

from random import choice

from werkzeug.security import generate_password_hash

from app_factory import create_app
from extensions import db
from models.models import Behavior, Car, HotCar, User
from services.behavior_service import DEFAULT_WEIGHTS


def ensure_users():
    defaults = [
        ("alice", "纯电", 10, 20),
        ("bob", "混动", 12, 25),
        ("charlie", "汽油", 15, 30),
    ]
    users = []
    for username, fuel, budget_min, budget_max in defaults:
        user = User.query.filter_by(username=username).first()
        if not user:
            user = User(
                username=username,
                password_hash=generate_password_hash("123456"),
                preferred_fuel=fuel,
                budget_min=budget_min,
                budget_max=budget_max,
            )
            db.session.add(user)
        users.append(user)
    db.session.commit()
    return users


def seed_behaviors(users):
    cars = Car.query.order_by(Car.id.asc()).limit(90).all()
    if len(cars) < 18:
        return 0
    Behavior.query.delete()
    count = 0
    shared_pool = cars[:12]
    user_pools = {
        users[0].id: cars[12:24],
        users[1].id: cars[24:36],
        users[2].id: cars[36:48],
    }
    for index, user in enumerate(users):
        overlap = shared_pool[index:index + 6]
        personal = user_pools[user.id][:4]
        picked = overlap + personal
        for car in picked[:6]:
            db.session.add(Behavior(user_id=user.id, car_id=car.id, behavior_type="view", weight=DEFAULT_WEIGHTS["view"]))
            count += 1
        for car in picked[6:8]:
            db.session.add(Behavior(user_id=user.id, car_id=car.id, behavior_type="compare", weight=DEFAULT_WEIGHTS["compare"]))
            count += 1
        db.session.add(Behavior(user_id=user.id, car_id=picked[8].id, behavior_type="favorite", weight=DEFAULT_WEIGHTS["favorite"]))
        db.session.add(Behavior(user_id=user.id, car_id=picked[9].id, behavior_type="favorite", weight=DEFAULT_WEIGHTS["favorite"]))
        count += 1
        count += 1
    db.session.commit()
    return count


def seed_hot_cars():
    HotCar.query.delete()
    for car in Car.query.limit(10).all():
        db.session.add(HotCar(id=car.id, rank_score=choice([6.5, 7.2, 8.1, 9.0])))
    db.session.commit()


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        users = ensure_users()
        behavior_count = seed_behaviors(users)
        seed_hot_cars()
        print({"users": len(users), "behaviors": behavior_count})
