from __future__ import annotations

import argparse
import json
from pathlib import Path

import pymysql


def read_jsonl(path: Path):
    with path.open("r", encoding="utf-8") as file:
        for line in file:
            line = line.strip()
            if line:
                yield json.loads(line)


def connect(args):
    return pymysql.connect(
        host=args.host,
        port=args.port,
        user=args.user,
        password=args.password,
        database=args.database,
        charset="utf8mb4",
        autocommit=False,
    )


def load_brands(cursor, path: Path) -> int:
    sql = """
    INSERT INTO brands (brand_id, brand_name, brand_url)
    VALUES (%s, %s, %s)
    ON DUPLICATE KEY UPDATE
        brand_name = VALUES(brand_name),
        brand_url = VALUES(brand_url)
    """
    count = 0
    for row in read_jsonl(path):
        cursor.execute(sql, (row["brand_id"], row["brand_name"], row["brand_url"]))
        count += 1
    return count


def load_series(cursor, path: Path) -> int:
    sql = """
    INSERT INTO series (
        series_id, brand_id, brand_name, series_name, manufacturer_name, country_name,
        level, fuel_label, is_new_energy, lowest_price, highest_price, price_text,
        photo, series_url, config_url, raw_json
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        brand_id = VALUES(brand_id),
        brand_name = VALUES(brand_name),
        series_name = VALUES(series_name),
        manufacturer_name = VALUES(manufacturer_name),
        country_name = VALUES(country_name),
        level = VALUES(level),
        fuel_label = VALUES(fuel_label),
        is_new_energy = VALUES(is_new_energy),
        lowest_price = VALUES(lowest_price),
        highest_price = VALUES(highest_price),
        price_text = VALUES(price_text),
        photo = VALUES(photo),
        series_url = VALUES(series_url),
        config_url = VALUES(config_url),
        raw_json = VALUES(raw_json)
    """
    count = 0
    for row in read_jsonl(path):
        cursor.execute(
            sql,
            (
                row["series_id"],
                row["brand_id"],
                row["brand_name"],
                row["series_name"],
                row.get("manufacturer_name"),
                row.get("country_name"),
                row.get("level"),
                row.get("fuel_label"),
                int(bool(row.get("is_new_energy"))),
                row.get("lowest_price"),
                row.get("highest_price"),
                row.get("price_text"),
                row.get("photo"),
                row.get("series_url"),
                row.get("config_url"),
                json.dumps(row.get("raw_json"), ensure_ascii=False),
            ),
        )
        count += 1
    return count


def load_models(cursor, path: Path) -> int:
    sql = """
    INSERT INTO models (
        model_id, series_id, brand_id, brand_name, series_name, model_name, serial_id, serial_name,
        official_price, price_text, photo, state, is_new_energy, is_pure_electric,
        specs_json, all_specs_json, raw_json
    )
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
    ON DUPLICATE KEY UPDATE
        series_id = VALUES(series_id),
        brand_id = VALUES(brand_id),
        brand_name = VALUES(brand_name),
        series_name = VALUES(series_name),
        model_name = VALUES(model_name),
        serial_id = VALUES(serial_id),
        serial_name = VALUES(serial_name),
        official_price = VALUES(official_price),
        price_text = VALUES(price_text),
        photo = VALUES(photo),
        state = VALUES(state),
        is_new_energy = VALUES(is_new_energy),
        is_pure_electric = VALUES(is_pure_electric),
        specs_json = VALUES(specs_json),
        all_specs_json = VALUES(all_specs_json),
        raw_json = VALUES(raw_json)
    """
    count = 0
    for row in read_jsonl(path):
        cursor.execute(
            sql,
            (
                row["model_id"],
                row["series_id"],
                row["brand_id"],
                row["brand_name"],
                row["series_name"],
                row["model_name"],
                row.get("serial_id"),
                row.get("serial_name"),
                row.get("official_price"),
                row.get("price_text"),
                row.get("photo"),
                row.get("state"),
                int(bool(row.get("is_new_energy"))),
                None if row.get("is_pure_electric") is None else int(bool(row.get("is_pure_electric"))),
                json.dumps(row.get("specs"), ensure_ascii=False),
                json.dumps(row.get("all_specs"), ensure_ascii=False),
                json.dumps(row.get("raw_json"), ensure_ascii=False),
            ),
        )
        count += 1
    return count


def main() -> None:
    parser = argparse.ArgumentParser(description="将爬取结果导入 MySQL")
    parser.add_argument("--data-dir", default="data/pcauto", help="JSONL 数据目录")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=3306)
    parser.add_argument("--user", required=True)
    parser.add_argument("--password", required=True)
    parser.add_argument("--database", required=True)
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    connection = connect(args)
    try:
        with connection.cursor() as cursor:
            brands = load_brands(cursor, data_dir / "brands.jsonl")
            series = load_series(cursor, data_dir / "series.jsonl")
            models = load_models(cursor, data_dir / "models.jsonl")
        connection.commit()
        print(json.dumps({"brands": brands, "series": series, "models": models}, ensure_ascii=False))
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


if __name__ == "__main__":
    main()
