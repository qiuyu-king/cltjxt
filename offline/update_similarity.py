from app_factory import create_app
from services.similarity import SimilarityService


app = create_app()

with app.app_context():
    # 这个脚本负责重建离线车型相似度表，供在线推荐直接查询。
    print({"inserted_similarity_rows": SimilarityService.rebuild_similarity(min_similarity=0.1)})
