from __future__ import annotations

from datetime import datetime

from extensions import db


class User(db.Model):
    __tablename__ = "user"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(50), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(100))
    age = db.Column(db.SmallInteger)
    gender = db.Column(db.Enum("M", "F", "O", name="gender_enum"))
    budget_min = db.Column(db.Integer)
    budget_max = db.Column(db.Integer)
    preferred_fuel = db.Column(db.String(20))
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Car(db.Model):
    __tablename__ = "car"

    id = db.Column(db.Integer, primary_key=True)
    external_model_id = db.Column(db.BigInteger, unique=True, index=True)
    brand = db.Column(db.String(50), nullable=False, index=True)
    series = db.Column(db.String(80))
    model = db.Column(db.String(120), nullable=False, index=True)
    price_guide = db.Column(db.Numeric(10, 2))
    price_min = db.Column(db.Numeric(10, 2))
    fuel_type = db.Column(db.String(20), index=True)
    displacement = db.Column(db.String(50))
    max_power = db.Column(db.Integer)
    max_torque = db.Column(db.Integer)
    electric_range = db.Column(db.Integer, default=0)
    length = db.Column(db.Integer)
    width = db.Column(db.Integer)
    height = db.Column(db.Integer)
    wheelbase = db.Column(db.Integer)
    seats = db.Column(db.SmallInteger)
    level = db.Column(db.String(50))
    gearbox = db.Column(db.String(50))
    drive_type = db.Column(db.String(50))
    safety_score = db.Column(db.SmallInteger, default=7)
    image_url = db.Column(db.String(255))
    feature_json = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class Behavior(db.Model):
    __tablename__ = "behavior"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    car_id = db.Column(db.Integer, db.ForeignKey("car.id"), nullable=False, index=True)
    behavior_type = db.Column(
        db.Enum("view", "favorite", "compare", "search", name="behavior_type_enum"),
        nullable=False,
        index=True,
    )
    weight = db.Column(db.Numeric(5, 2), nullable=False, default=1.0)
    timestamp = db.Column(db.DateTime, default=datetime.utcnow, nullable=False, index=True)


class CarSimilarity(db.Model):
    __tablename__ = "car_similarity"

    id = db.Column(db.Integer, primary_key=True)
    car_id_1 = db.Column(db.Integer, db.ForeignKey("car.id"), nullable=False, index=True)
    car_id_2 = db.Column(db.Integer, db.ForeignKey("car.id"), nullable=False, index=True)
    similarity = db.Column(db.Numeric(8, 5), nullable=False, index=True)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)


class HotCar(db.Model):
    __tablename__ = "hot_cars"

    id = db.Column(db.Integer, db.ForeignKey("car.id"), primary_key=True)
    rank_score = db.Column(db.Numeric(10, 4), nullable=False)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
