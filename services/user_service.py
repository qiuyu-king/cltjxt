from __future__ import annotations

from werkzeug.security import check_password_hash, generate_password_hash

from dao.db import commit
from extensions import db
from models.models import User


class UserService:
    @staticmethod
    def register(data: dict) -> User:
        user = User(
            username=data["username"],
            password_hash=generate_password_hash(data["password"]),
            email=data.get("email"),
            age=data.get("age"),
            gender=data.get("gender"),
            budget_min=data.get("budget_min"),
            budget_max=data.get("budget_max"),
            preferred_fuel=data.get("preferred_fuel"),
        )
        db.session.add(user)
        commit()
        return user

    @staticmethod
    def authenticate(username: str, password: str) -> User | None:
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            return user
        return None

    @staticmethod
    def update_profile(user: User, data: dict) -> User:
        for field in ("email", "age", "gender", "budget_min", "budget_max", "preferred_fuel"):
            if field in data:
                setattr(user, field, data[field])
        commit()
        return user

