from __future__ import annotations

from flask import Blueprint, jsonify, request

from services.recommender import RecommenderService


recommend_bp = Blueprint("recommend", __name__)


@recommend_bp.get("")
def recommend():
    user_id = request.args.get("user_id", type=int)
    n = request.args.get("n", 10, type=int)
    if not user_id:
        return jsonify({"recommendations": RecommenderService._hot_recommendations(n)})
    return jsonify({"recommendations": RecommenderService.get_recommendations(user_id, n)})
