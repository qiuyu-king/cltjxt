from __future__ import annotations

import json
from pathlib import Path

from app_factory import create_app
from extensions import db
from models.models import Car
from utils.common import extract_number


def normalize_fuel(value: str | None):
    if not value:
        return None
    if "纯电" in value:
        return "纯电"
    if "插电" in value or "混动" in value:
        return "混动"
    if "汽油" in value:
        return "汽油"
    if "柴油" in value:
        return "柴油"
    return value


def import_file(path: Path):
    count = 0
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            row = json.loads(line)
            specs = row.get("specs", {})
            feature_json = {
                "serial_name": row.get("serial_name"),
                "level": specs.get("level"),
                "gearbox": specs.get("gearbox"),
                "drive_type": specs.get("drive_type"),
                "engine": specs.get("engine"),
                "motor": specs.get("motor"),
                "raw_specs": row.get("all_specs", {}),
            }
            car = Car.query.filter_by(external_model_id=row["model_id"]).first()
            if not car:
                car = Car(external_model_id=row["model_id"])
                db.session.add(car)
            car.brand = row.get("brand_name")
            car.series = row.get("series_name")
            car.model = row.get("model_name")
            car.price_guide = row.get("official_price")
            car.price_min = row.get("official_price")
            car.fuel_type = normalize_fuel(specs.get("energy_type"))
            car.displacement = specs.get("engine")
            car.max_power = extract_number(specs.get("max_power_kw"))
            car.max_torque = extract_number(specs.get("max_torque_nm"))
            car.electric_range = extract_number(specs.get("cltc_range_km")) or 0
            car.length = extract_number(specs.get("length_mm"))
            car.width = extract_number(specs.get("width_mm"))
            car.height = extract_number(specs.get("height_mm"))
            car.wheelbase = extract_number(specs.get("wheelbase_mm"))
            car.seats = extract_number(specs.get("seats")) or 5
            car.level = specs.get("level")
            car.gearbox = specs.get("gearbox")
            car.drive_type = specs.get("drive_type")
            car.image_url = row.get("photo")
            car.feature_json = feature_json
            count += 1
    db.session.commit()
    return count


if __name__ == "__main__":
    app = create_app()
    data_path = Path("../data/pcauto_1000_multi_brand_v2/models.jsonl")
    with app.app_context():
        total = import_file(data_path)
        print({"imported": total, "path": str(data_path.resolve())})
