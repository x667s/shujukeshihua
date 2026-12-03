# -*- coding: utf-8 -*-
"""CDA 一级《商业数据分析》实验 —— 公共工具包。

提供统一的中文字体设置、数据读取（自动识别 GBK/UTF-8 编码）、
图表保存、结果输出等工具，供各章实验脚本复用。
"""

from .utils import (
    ROOT,
    DATA,
    FIG_DIR,
    setup_chinese_font,
    read_csv,
    read_excel,
    save_fig,
    save_csv,
    section,
    report,
)

__all__ = [
    "ROOT", "DATA", "FIG_DIR", "setup_chinese_font", "read_csv",
    "read_excel", "save_fig", "save_csv", "section", "report",
]
