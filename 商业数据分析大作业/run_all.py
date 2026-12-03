# -*- coding: utf-8 -*-
"""run_all.py — 一键复现入口。

按顺序执行：
  00_download.py → 01_load.py → 02_clean.py → 03_analysis.py
  → 04_visuals.py → 07_build_paper.py

大屏为交互式应用，需单独运行：
  streamlit run scripts/05_dashboard.py
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STEPS = [
    "00_download.py",
    "01_load.py",
    "02_clean.py",
    "03_analysis.py",
    "04_visuals.py",
    "07_build_paper.py",
]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--skip-download", action="store_true", help="跳过下载（已有原始 CSV 时）")
    ap.add_argument("--no-paper", action="store_true", help="跳过论文生成")
    args = ap.parse_args()
    steps = STEPS[:-1] if args.no_paper else STEPS
    if args.skip_download:
        steps = [s for s in steps if s != "00_download.py"]

    t0 = time.time()
    for step in steps:
        print("\n" + "=" * 72)
        print(f"[{steps.index(step)+1}/{len(steps)}] {step}")
        print("=" * 72)
        r = subprocess.run([sys.executable, str(ROOT / "scripts" / step)], cwd=ROOT)
        if r.returncode != 0:
            sys.exit(f"[中止] {step} 失败，退出码 {r.returncode}")
    print(f"\n全部完成，用时 {time.time()-t0:.0f}s。")
    print("论文：docs/Olist电商高价值一次客分层、留存与GMV预测.docx")
    print("图表：outputs/figures/")
    print("大屏：streamlit run scripts/05_dashboard.py")


if __name__ == "__main__":
    main()
