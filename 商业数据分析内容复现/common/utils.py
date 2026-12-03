# -*- coding: utf-8 -*-
"""公共工具函数：路径、字体、数据读取、图表与结果保存。"""

import os
import sys
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")  # 无界面后端，保证脚本在无显示器环境也能运行
import matplotlib.pyplot as plt

# ---------- 路径配置 ----------
ROOT = Path(__file__).resolve().parent.parent          # 仓库根目录
DATA = ROOT / "data"                                   # 共享数据目录
FIG_DIR = ROOT / "outputs"                             # 汇总输出目录
FIG_DIR.mkdir(parents=True, exist_ok=True)


def setup_chinese_font():
    """设置 matplotlib 中文字体，优先使用系统中常见中文字体。"""
    candidates = [
        "Microsoft YaHei", "SimHei", "Microsoft JhengHei",
        "PingFang SC", "WenQuanYi Micro Hei", "Noto Sans CJK SC",
        "SimSun",
    ]
    available = {f.name for f in matplotlib.font_manager.fontManager.ttflist}
    font = next((c for c in candidates if c in available), "DejaVu Sans")
    plt.rcParams["font.sans-serif"] = [font]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 110
    plt.rcParams["savefig.dpi"] = 130
    return font


def _detect_encoding(path, default="utf-8"):
    """探测文本文件编码（兼容教材中的 GBK 与 UTF-8 文件）。"""
    for enc in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            with open(path, "r", encoding=enc) as f:
                f.read(4096)
            return enc
        except (UnicodeDecodeError, LookupError):
            continue
    return default


def read_csv(path, **kwargs):
    """智能读取 CSV：自动尝试 utf-8-sig/gbk/gb18030 编码。"""
    path = Path(path)
    enc = kwargs.pop("encoding", None) or _detect_encoding(path)
    return pd.read_csv(path, encoding=enc, **kwargs)


def read_excel(path, **kwargs):
    """读取 Excel 文件。"""
    return pd.read_excel(Path(path), engine="openpyxl", **kwargs)


def save_fig(fig, filename, chapter_dir=None):
    """保存图形到指定章节的 outputs 目录（或汇总 outputs）。"""
    target_dir = Path(chapter_dir) / "outputs" if chapter_dir else FIG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / (filename if filename.endswith(".png") else filename + ".png")
    fig.savefig(path, bbox_inches="tight", facecolor="white")
    print(f"  [图表] 已保存: {path.relative_to(ROOT)}")
    return path


def save_csv(df, filename, chapter_dir=None, index=False):
    """保存 DataFrame 为 utf-8-sig 编码的 CSV（Excel 可直接打开不乱码）。"""
    target_dir = Path(chapter_dir) / "outputs" if chapter_dir else FIG_DIR
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / (filename if filename.endswith(".csv") else filename + ".csv")
    df.to_csv(path, index=index, encoding="utf-8-sig")
    print(f"  [数据] 已保存: {path.relative_to(ROOT)}")
    return path


def section(title):
    """打印分隔标题，便于查看运行日志。"""
    line = "=" * 64
    print(f"\n{line}\n  {title}\n{line}")


def report(name, value):
    """打印关键指标。"""
    print(f"  {name}: {value}")


def close_all():
    plt.close("all")
