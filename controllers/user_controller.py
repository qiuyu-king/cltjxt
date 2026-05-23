from __future__ import annotations

from functools import wraps

from flask import Blueprint, jsonify, request
from sqlalchemy import func

from models.models import Behavior
from models.models import User
from services.user_service import UserService
from utils.common import success
from utils.jwt_utils import generate_token, verify_token


user_bp = Blueprint("user", __name__)


def require_auth(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        token = request.headers.get("Authorization", "").replace("Bearer ", "").strip()
        if not token:
            return jsonify({"code": 401, "message": "missing token"}), 401
        try:
            payload = verify_token(token)
        except Exception:
            return jsonify({"code": 401, "message": "invalid token"}), 401
        request.user_id = payload["user_id"]
        return func(*args, **kwargs)

    return wrapper


@user_bp.post("/register")
def register():
    data = request.get_json() or {}
    if not data.get("username") or not data.get("password"):
        return jsonify({"code": 400, "message": "username and password required"}), 400
    if User.query.filter_by(username=data["username"]).first():
        return jsonify({"code": 400, "message": "username exists"}), 400
    user = UserService.register(data)
    return jsonify(success(user_id=user.id))


@user_bp.post("/login")
def login():
    data = request.get_json() or {}
    user = UserService.authenticate(data.get("username", ""), data.get("password", ""))
    if not user:
        return jsonify({"code": 401, "message": "invalid credentials"}), 401
    return jsonify({"code": 200, "token": generate_token(user.id, user.username), "user_id": user.id})


@user_bp.get("/profile")
@require_auth
def get_profile():
    user = User.query.get_or_404(request.user_id)
    behavior_summary = dict(
        Behavior.query.with_entities(Behavior.behavior_type, func.count(Behavior.id))
        .filter_by(user_id=user.id)
        .group_by(Behavior.behavior_type)
        .all()
    )
    return jsonify(
        success(
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "age": user.age,
                "gender": user.gender,
                "budget_min": user.budget_min,
                "budget_max": user.budget_max,
                "preferred_fuel": user.preferred_fuel,
                "behavior_summary": behavior_summary,
            }
        )
    )


@user_bp.put("/profile")
@require_auth
def update_profile():
    user = User.query.get_or_404(request.user_id)
    UserService.update_profile(user, request.get_json() or {})
    return jsonify(success({"id": user.id}))
