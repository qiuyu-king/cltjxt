from flask import Flask, render_template

from config import Config
from controllers.behavior_controller import behavior_bp
from controllers.car_controller import car_bp
from controllers.media_controller import media_bp
from controllers.recommend_controller import recommend_bp
from controllers.user_controller import user_bp
from extensions import cors, db


def create_app(config_class: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    db.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    app.register_blueprint(user_bp, url_prefix="/api/user")
    app.register_blueprint(car_bp, url_prefix="/api/cars")
    app.register_blueprint(behavior_bp, url_prefix="/api/behavior")
    app.register_blueprint(recommend_bp, url_prefix="/api/recommend")
    app.register_blueprint(media_bp, url_prefix="/media")

    @app.get("/")
    def home():
        return render_template("index.html")

    @app.get("/login")
    def login_page():
        return render_template("login.html")

    @app.get("/recommend")
    def recommend_page():
        return render_template("recommend.html")

    @app.get("/profile")
    def profile_page():
        return render_template("profile.html")

    @app.get("/my-actions")
    def my_actions_page():
        return render_template("my_actions.html")

    @app.get("/car/<int:car_id>")
    def car_detail_page(car_id: int):
        return render_template("car_detail.html", car_id=car_id)

    return app
