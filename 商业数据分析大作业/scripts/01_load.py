# -*- coding: utf-8 -*-
"""01_load.py — 读取 Olist 九张原始表，统一字段类型并缓存中间结果。

数据来源：Kaggle Brazilian E-Commerce Public Dataset by Olist
许可：CC BY-NC-SA 4.0；仅用于课程学习与非商业研究。
运行：python scripts/01_load.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
CLEAN.mkdir(parents=True, exist_ok=True)

DATE_COLS = {
    "orders": [
        "order_purchase_timestamp",
        "order_approved_at",
        "order_delivered_carrier_date",
        "order_delivered_customer_date",
        "order_estimated_delivery_date",
    ],
    "items": ["shipping_limit_date"],
    "reviews": ["review_creation_date", "review_answer_timestamp"],
}


def read_csv(name: str, **kwargs) -> pd.DataFrame:
    path = RAW / name
    if not path.exists():
        raise FileNotFoundError(f"缺少原始文件：{path}，请先运行 scripts/00_download.py")
    return pd.read_csv(path, **kwargs)


def main() -> None:
    tables = {}
    tables["orders"] = read_csv("olist_orders_dataset.csv")
    tables["customers"] = read_csv("olist_customers_dataset.csv")
    tables["items"] = read_csv("olist_order_items_dataset.csv")
    tables["payments"] = read_csv("olist_order_payments_dataset.csv")
    tables["reviews"] = read_csv("olist_order_reviews_dataset.csv")
    tables["products"] = read_csv("olist_products_dataset.csv")
    tables["sellers"] = read_csv("olist_sellers_dataset.csv")
    tables["translation"] = read_csv("product_category_name_translation.csv")

    for key, cols in DATE_COLS.items():
        for col in cols:
            tables[key][col] = pd.to_datetime(tables[key][col], errors="coerce")

    # 金额与评分统一为数值型；评分转为可空整型，避免 0 分污染
    for col in ["price", "freight_value"]:
        tables["items"][col] = pd.to_numeric(tables["items"][col], errors="coerce")
    tables["payments"]["payment_value"] = pd.to_numeric(
        tables["payments"]["payment_value"], errors="coerce"
    )
    tables["reviews"]["review_score"] = pd.to_numeric(
        tables["reviews"]["review_score"], errors="coerce"
    )

    summary = {}
    for name, df in tables.items():
        df.to_pickle(CLEAN / f"{name}.pkl")
        summary[name] = {
            "rows": int(len(df)),
            "columns": list(df.columns),
            "missing": {k: int(v) for k, v in df.isna().sum().items() if v > 0},
            "duplicates": int(df.duplicated().sum()),
        }
        print(f"{name:12s} rows={len(df):>8,d} cols={len(df.columns):>2d}")

    # 地理表体积大且在建模中不参与主链路，单独做一次质量审计后按需读取
    geo_path = RAW / "olist_geolocation_dataset.csv"
    if geo_path.exists():
        geo = pd.read_csv(
            geo_path,
            dtype={"geolocation_zip_code_prefix": "int32"},
            usecols=[
                "geolocation_zip_code_prefix",
                "geolocation_lat",
                "geolocation_lng",
            ],
        )
        summary["geolocation"] = {
            "rows": int(len(geo)),
            "zip_unique": int(geo["geolocation_zip_code_prefix"].nunique()),
            "duplicate_zip_rows": int(
                len(geo) - geo["geolocation_zip_code_prefix"].nunique()
            ),
            "latitude_range": [float(geo["geolocation_lat"].min()), float(geo["geolocation_lat"].max())],
            "longitude_range": [float(geo["geolocation_lng"].min()), float(geo["geolocation_lng"].max())],
        }
        print(f"geolocation  rows={len(geo):>8,d} zip_unique={geo['geolocation_zip_code_prefix'].nunique():,d}")

    (CLEAN / "load_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("已写入", CLEAN)


if __name__ == "__main__":
    main()
