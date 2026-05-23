from __future__ import annotations

import numpy as np

from extensions import db
from models.models import Behavior, Car, CarSimilarity
from services.behavior_service import DEFAULT_WEIGHTS


class SimilarityService:
    @staticmethod
    def rebuild_similarity(min_similarity: float = 0.1):
        behaviors = Behavior.query.all()
        cars = Car.query.all()
        if not behaviors or not cars:
            return 0

        user_ids = sorted({row.user_id for row in behaviors})
        car_ids = sorted({car.id for car in cars})
        user_index = {user_id: idx for idx, user_id in enumerate(user_ids)}
        car_index = {car_id: idx for idx, car_id in enumerate(car_ids)}

        matrix = np.zeros((len(user_ids), len(car_ids)))
        totals = {user_id: 0.0 for user_id in user_ids}
        for row in behaviors:
            score = float(row.weight or DEFAULT_WEIGHTS.get(row.behavior_type, 1.0))
            matrix[user_index[row.user_id], car_index[row.car_id]] += score
            totals[row.user_id] += score

        # 先按用户维度归一化，减弱重度活跃用户对相似度的影响。
        for user_id, total in totals.items():
            if total > 0:
                matrix[user_index[user_id], :] /= total

        # 转成“车型 x 用户”矩阵后做余弦相似度，得到车型两两相似关系。
        item_user = matrix.T
        norms = np.linalg.norm(item_user, axis=1, keepdims=True)
        safe_norms = np.where(norms == 0, 1, norms)
        normalized = item_user / safe_norms
        similarity_matrix = np.dot(normalized, normalized.T)

        CarSimilarity.query.delete()
        inserted = 0
        for i, car_id_1 in enumerate(car_ids):
            for j, car_id_2 in enumerate(car_ids):
                if i == j:
                    continue
                value = float(similarity_matrix[i, j])
                if value <= min_similarity:
                    continue
                db.session.add(CarSimilarity(car_id_1=car_id_1, car_id_2=car_id_2, similarity=value))
                inserted += 1
        db.session.commit()
        return inserted
