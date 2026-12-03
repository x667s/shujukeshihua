# -*- coding: utf-8 -*-
"""00_download.py — 通过 Kaggle 官方 API 下载 Olist 数据集（非爬虫）。

用法：
    python scripts/00_download.py
    python scripts/00_download.py --force   # 已存在也重新下载

数据许可：CC BY-NC-SA 4.0；仅用于课程学习与非商业研究。
"""
from __future__ import annotations

import argparse
import os
import ssl
import time
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
URL = "https://www.kaggle.com/api/v1/datasets/download/olistbr/brazilian-ecommerce"
FILES = [
    "olist_customers_dataset.csv",
    "olist_geolocation_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_order_payments_dataset.csv",
    "olist_order_reviews_dataset.csv",
    "olist_orders_dataset.csv",
    "olist_products_dataset.csv",
    "olist_sellers_dataset.csv",
    "product_category_name_translation.csv",
]
PARTS = 8
RETRIES = 4
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def remote_size() -> int:
    req = urllib.request.Request(URL, headers={"User-Agent": "Mozilla/5.0", "Range": "bytes=0-0"})
    with urllib.request.urlopen(req, timeout=60, context=CTX) as r:
        cr = r.headers["Content-Range"]
        r.read()
        return int(cr.split("/")[-1])


def fetch(start: int, end: int, path: Path) -> None:
    for attempt in range(RETRIES):
        try:
            req = urllib.request.Request(
                URL, headers={"User-Agent": "Mozilla/5.0", "Range": f"bytes={start}-{end}"}
            )
            with urllib.request.urlopen(req, timeout=180, context=CTX) as r, open(path, "wb") as f:
                while True:
                    chunk = r.read(1024 * 128)
                    if not chunk:
                        break
                    f.write(chunk)
            if path.stat().st_size != end - start + 1:
                raise IOError(f"分片大小不符：{path}")
            return
        except Exception:
            if attempt == RETRIES - 1:
                raise
            time.sleep(2 + attempt * 3)


def download(force: bool = False) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    if not force and all((RAW / f).exists() and (RAW / f).stat().st_size > 0 for f in FILES):
        print("[跳过] 原始 CSV 已存在：", RAW)
        return
    total = remote_size()
    print(f"[下载] {total/1024/1024:.1f} MB，{PARTS} 线程分段下载 …")
    step = total // PARTS
    parts = []
    for i in range(PARTS):
        s = i * step
        e = total - 1 if i == PARTS - 1 else s + step - 1
        parts.append((s, e, RAW / f"olist.zip.p{i:02d}"))
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=PARTS) as ex:
        futs = [ex.submit(fetch, s, e, p) for s, e, p in parts]
        for k, fut in enumerate(as_completed(futs), 1):
            fut.result()
            print(f"  part {k}/{PARTS} 完成  {time.time()-t0:.0f}s")
    zip_path = RAW / "olist.zip"
    with open(zip_path, "wb") as out:
        for _, _, p in parts:
            with open(p, "rb") as f:
                while True:
                    b = f.read(1024 * 1024)
                    if not b:
                        break
                    out.write(b)
            p.unlink()
    print("[解压] …")
    with zipfile.ZipFile(zip_path) as z:
        z.extractall(RAW)
    missing = [f for f in FILES if not (RAW / f).exists()]
    if missing:
        raise RuntimeError(f"解压后缺少文件：{missing}")
    print("[完成] 九个 CSV 已就绪：", RAW)
    print("[许可] CC BY-NC-SA 4.0；请勿用于商业用途或二次识别。")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="已存在也重新下载")
    args = ap.parse_args()
    download(args.force)
