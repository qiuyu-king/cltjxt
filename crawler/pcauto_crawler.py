from __future__ import annotations

import argparse
import csv
import json
import random
import re
import subprocess
import time
from pathlib import Path
from typing import Iterable
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup


BASE_URL = "https://price.pcauto.com.cn"
DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/123.0.0.0 Safari/537.36"
    ),
    "Referer": f"{BASE_URL}/car/",
}
BRAND_HREF_RE = re.compile(r"^/car/nb\d+/?$")
SERIES_HREF_RE = re.compile(r"^/car/sg(\d+)/?$")

CORE_SPEC_FIELDS = {
    "_manufacturerId": "manufacturer",
    "_kindId": "level",
    "nylx": "energy_type",
    "productYear": "market_time",
    "engine": "engine",
    "electric": "motor",
    "gear_box#1": "gearbox",
    "HPMAX#1": "horsepower_ps",
    "yqGl#1": "max_power_kw",
    "yqNju#1": "max_torque_nm",
    "bsCl#1": "body_style",
    "cscd": "length_mm",
    "cskd": "width_mm",
    "csgd": "height_mm",
    "zj": "wheelbase_mm",
    "qdfs": "drive_type",
    "fuelJkFs#1": "fuel_supply",
    "rlxs": "fuel_grade",
    "wltcZhyh#1": "wltc_fuel_consumption_l_100km",
    "ddCltc#1": "cltc_range_km",
    "ddWltp#1": "wltp_range_km",
    "ddDclc#1": "nedc_range_km",
    "ddDccdsj_km#1": "charge_time_fast_h",
    "batteryType#1": "battery_type",
    "batteryCapacity#1": "battery_capacity_kwh",
}


def text_or_none(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = re.sub(r"\s+", " ", value).strip()
    return stripped or None


def clean_series_name(value: str | None) -> str | None:
    normalized = text_or_none(value)
    if not normalized:
        return None
    normalized = re.sub(r"\s*（.*?）\s*$", "", normalized)
    return normalized.strip() or None


def safe_sleep(min_seconds: float, max_seconds: float) -> None:
    time.sleep(random.uniform(min_seconds, max_seconds))


class PcautoCrawler:
    def __init__(self, output_dir: Path, delay: float = 0.8, timeout: int = 20) -> None:
        self.output_dir = output_dir
        self.delay = delay
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update(DEFAULT_HEADERS)
        self.node_parser = Path(__file__).resolve().parent.parent / "scripts" / "parse_pcauto_nuxt.js"

    def fetch(self, url: str) -> str:
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        response.encoding = response.apparent_encoding or "utf-8"
        safe_sleep(self.delay * 0.8, self.delay * 1.2)
        return response.text

    def parse_brand_pages(self, max_pages: int | None = None) -> list[dict]:
        brands: dict[int, dict] = {}
        page = 1
        while True:
            if max_pages is not None and page > max_pages:
                break
            suffix = "brand/" if page == 1 else f"brand/n{page}.html"
            url = f"{BASE_URL}/car/{suffix}"
            html = self.fetch(url)
            soup = BeautifulSoup(html, "html.parser")
            page_brands = 0
            for anchor in soup.find_all("a", href=True):
                href = anchor["href"].strip()
                if not BRAND_HREF_RE.match(href):
                    continue
                match = re.search(r"/car/nb(\d+)/", href)
                if match is None:
                    continue
                brand_id = int(match.group(1))
                brand_name = text_or_none(anchor.get_text(" ", strip=True))
                if not brand_name:
                    continue
                brands[brand_id] = {
                    "brand_id": brand_id,
                    "brand_name": brand_name,
                    "brand_url": urljoin(BASE_URL, href),
                }
                page_brands += 1
            pages_text = soup.select_one("span.pages-num")
            total_pages = None
            if pages_text:
                match = re.search(r"/(\d+)", pages_text.get_text(strip=True))
                if match:
                    total_pages = int(match.group(1))
            if total_pages and page >= total_pages:
                break
            if page_brands == 0:
                break
            page += 1
        return sorted(brands.values(), key=lambda item: item["brand_id"])

    def parse_series_page(self, brand: dict) -> list[dict]:
        html = self.fetch(brand["brand_url"])
        soup = BeautifulSoup(html, "html.parser")
        series_rows: dict[int, dict] = {}
        for anchor in soup.find_all("a", href=True):
            href = anchor["href"].strip()
            match = SERIES_HREF_RE.match(href)
            if match is None:
                continue
            series_id = int(match.group(1))
            if series_id in series_rows:
                continue
            title_node = anchor.find("em")
            price_text = None
            if title_node:
                price_text = text_or_none(title_node.get_text(" ", strip=True))
                title_node.extract()
            series_name = clean_series_name(anchor.get_text(" ", strip=True))
            if not series_name:
                continue
            series_rows[series_id] = {
                "brand_id": brand["brand_id"],
                "brand_name": brand["brand_name"],
                "series_id": series_id,
                "series_name": series_name,
                "price_text": price_text,
                "series_url": urljoin(BASE_URL, href),
                "config_url": f"{BASE_URL}/sg{series_id}/config.html",
            }
        return list(series_rows.values())

    def parse_config_payload(self, html: str) -> dict:
        completed = subprocess.run(
            ["node", str(self.node_parser)],
            input=html,
            text=True,
            capture_output=True,
            check=True,
            encoding="utf-8",
        )
        return json.loads(completed.stdout)

    def extract_series_and_models(self, payload: dict, fallback: dict) -> tuple[dict, list[dict]]:
        data = payload.get("data", {})
        series_blob = next((value for value in data.values() if isinstance(value, dict) and value.get("serialGroupInfoVO")), {})
        model_list = next(
            (
                value
                for value in data.values()
                if isinstance(value, list) and value and isinstance(value[0], dict) and value[0].get("modelName")
            ),
            [],
        )
        fields_meta = next(
            (
                value
                for value in data.values()
                if isinstance(value, list) and value and isinstance(value[0], dict) and value[0].get("key")
            ),
            [],
        )
        field_name_map = {item["key"]: item.get("text", item["key"]) for item in fields_meta if isinstance(item, dict) and item.get("key")}

        sg_info = series_blob.get("serialGroupInfoVO", {})
        series_record = {
            "brand_id": fallback["brand_id"],
            "brand_name": sg_info.get("brandName") or fallback["brand_name"],
            "series_id": fallback["series_id"],
            "series_name": sg_info.get("serialGroupName") or fallback["series_name"],
            "manufacturer_name": sg_info.get("manufacturerName"),
            "country_name": sg_info.get("countryName"),
            "level": sg_info.get("kindName"),
            "fuel_label": sg_info.get("fuelLabel"),
            "is_new_energy": bool(sg_info.get("isNewPower")),
            "lowest_price": sg_info.get("lowestModelPrice"),
            "highest_price": sg_info.get("highestModelPrice"),
            "price_text": sg_info.get("sgPriceStr") or fallback.get("price_text"),
            "photo": sg_info.get("photo"),
            "series_url": fallback["series_url"],
            "config_url": fallback["config_url"],
            "raw_json": sg_info,
        }

        models: list[dict] = []
        for model in model_list:
            info = model.get("info", {})
            specs: dict[str, str | None] = {}
            all_specs: dict[str, str | None] = {}
            for key, value in info.items():
                spec_value = value.get("value") if isinstance(value, dict) else None
                normalized = text_or_none(str(spec_value)) if spec_value not in (None, "") else None
                if normalized == "-":
                    normalized = None
                field_name = field_name_map.get(key, key)
                all_specs[field_name] = normalized
                alias = CORE_SPEC_FIELDS.get(key)
                if alias:
                    specs[alias] = normalized

            models.append(
                {
                    "brand_id": model.get("brandId") or series_record["brand_id"],
                    "brand_name": model.get("brandName") or series_record["brand_name"],
                    "series_id": model.get("serialGroupId") or series_record["series_id"],
                    "series_name": model.get("serialGroupName") or series_record["series_name"],
                    "model_id": model.get("modelId"),
                    "model_name": model.get("modelName"),
                    "serial_id": model.get("serialId"),
                    "serial_name": model.get("serialName"),
                    "official_price": model.get("officialPrice"),
                    "price_text": model.get("priceStr"),
                    "photo": model.get("photo"),
                    "state": model.get("state"),
                    "is_new_energy": bool(model.get("isNewPower")),
                    "is_pure_electric": bool(model.get("isPureElectric")) if model.get("isPureElectric") is not None else None,
                    "specs": specs,
                    "all_specs": all_specs,
                    "raw_json": model,
                }
            )
        return series_record, models

    def crawl(
        self,
        max_brand_pages: int | None = None,
        max_brands: int | None = None,
        max_series: int | None = None,
        series_per_brand: int | None = None,
    ) -> tuple[list[dict], list[dict], list[dict]]:
        brands = self.parse_brand_pages(max_pages=max_brand_pages)
        if max_brands is not None:
            brands = brands[:max_brands]

        series_rows: list[dict] = []
        model_rows: list[dict] = []
        series_counter = 0

        for brand in brands:
            try:
                brand_series = self.parse_series_page(brand)
            except Exception as error:
                print(f"[WARN] brand failed: {brand['brand_name']} {error}")
                continue
            if series_per_brand is not None:
                brand_series = brand_series[:series_per_brand]
            for series in brand_series:
                if max_series is not None and series_counter >= max_series:
                    return brands, series_rows, model_rows
                try:
                    html = self.fetch(series["config_url"])
                    payload = self.parse_config_payload(html)
                    series_record, models = self.extract_series_and_models(payload, series)
                    series_rows.append(series_record)
                    model_rows.extend(models)
                    series_counter += 1
                    print(f"[OK] {series_record['series_name']} -> {len(models)} models")
                except Exception as error:
                    print(f"[WARN] series failed: {series['series_name']} {error}")
        return brands, series_rows, model_rows

    def export(self, brands: list[dict], series_rows: list[dict], model_rows: list[dict]) -> None:
        self.output_dir.mkdir(parents=True, exist_ok=True)

        brands_path = self.output_dir / "brands.jsonl"
        series_path = self.output_dir / "series.jsonl"
        models_path = self.output_dir / "models.jsonl"
        models_csv_path = self.output_dir / "models.csv"

        self.write_jsonl(brands_path, brands)
        self.write_jsonl(series_path, series_rows)
        self.write_jsonl(models_path, model_rows)
        self.write_models_csv(models_csv_path, model_rows)

    @staticmethod
    def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
        with path.open("w", encoding="utf-8") as file:
            for row in rows:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")

    @staticmethod
    def write_models_csv(path: Path, rows: list[dict]) -> None:
        columns = [
            "brand_id",
            "brand_name",
            "series_id",
            "series_name",
            "model_id",
            "model_name",
            "serial_id",
            "serial_name",
            "official_price",
            "price_text",
            "state",
            "is_new_energy",
            "is_pure_electric",
        ]
        columns.extend(CORE_SPEC_FIELDS.values())
        with path.open("w", encoding="utf-8-sig", newline="") as file:
            writer = csv.DictWriter(file, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                flat_row = {column: row.get(column) for column in columns}
                flat_row.update(row.get("specs", {}))
                writer.writerow(flat_row)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="抓取太平洋汽车车型和参数数据")
    parser.add_argument("--output-dir", default="data/pcauto", help="输出目录")
    parser.add_argument("--delay", type=float, default=0.8, help="请求间隔基准秒数")
    parser.add_argument("--timeout", type=int, default=20, help="请求超时秒数")
    parser.add_argument("--max-brand-pages", type=int, default=None, help="最多抓取品牌分页数")
    parser.add_argument("--max-brands", type=int, default=None, help="最多抓取品牌数量")
    parser.add_argument("--max-series", type=int, default=None, help="最多抓取车系数量")
    parser.add_argument("--series-per-brand", type=int, default=None, help="每个品牌最多抓取多少个车系")
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    crawler = PcautoCrawler(
        output_dir=Path(args.output_dir),
        delay=args.delay,
        timeout=args.timeout,
    )
    brands, series_rows, model_rows = crawler.crawl(
        max_brand_pages=args.max_brand_pages,
        max_brands=args.max_brands,
        max_series=args.max_series,
        series_per_brand=args.series_per_brand,
    )
    crawler.export(brands, series_rows, model_rows)
    print(
        json.dumps(
            {
                "brands": len(brands),
                "series": len(series_rows),
                "models": len(model_rows),
                "output_dir": str(Path(args.output_dir).resolve()),
            },
            ensure_ascii=False,
        )
    )


if __name__ == "__main__":
    main()
