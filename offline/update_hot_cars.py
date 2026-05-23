from datetime import datetime

from app_factory import create_app
from extensions import db
from models.models import HotCar
from services.behavior_service import BehaviorService


app = create_app()

with app.app_context():
    # 热门榜按最近 7 天行为重算一次，用于新用户和冷启动场景。
    scores = BehaviorService.recent_hot_scores(days=7)
    HotCar.query.delete()
    for car_id, rank_score in scores:
        db.session.add(HotCar(id=car_id, rank_score=float(rank_score), updated_at=datetime.utcnow()))
    db.session.commit()
    print({"hot_car_count": len(scores)})
