# -*- coding: utf-8 -*-
"""第3章「动态图表」数据访问层。

原书用 Excel 控件（数值调节钮 / 组合框 / 复选框 / 切片器 / VBA）改变“控件单元格”
的值，再用 INDEX / VLOOKUP / HLOOKUP / OFFSET 等公式重算“图表数据”区域，从而驱动
图表动态变化。迁移到 Python 后，本模块负责：

* 从 data/第三章 动态图表.xlsm 读取各 Sheet 的“源数据”与“图表数据”；
* 把控件逻辑（选月份 / 选周期 / 勾选 / 切片器筛选）实现为纯函数，

使得每个图表脚本都能以「控件取值 → 数据 → 绘图」的方式动态重现 Excel 行为。
"""
from pathlib import Path
import warnings

import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
SRC = HERE / "data" / "第三章 动态图表.xlsm"

REGIONS = ["华北", "华南", "东北", "西北", "西南", "华东"]
MONTHS = [f"{i}月" for i in range(1, 7)]


def _read(sheet, header=None, nrows=None):
    return pd.read_excel(SRC, sheet_name=sheet, engine="openpyxl",
                         header=header, nrows=nrows)


def bar_source():
    """'1 动态柱形图'!B4:H9 —— 6 区域 × 6 月份 源数据。"""
    df = _read("1 动态柱形图", header=None)
    data = df.iloc[3:9, 2:8].astype(float).values           # C4:H9
    return pd.DataFrame(data, index=MONTHS, columns=REGIONS)


def bar_control():
    """控件单元格 J3（默认 5 = 5月）。"""
    df = _read("1 动态柱形图", header=None)
    return int(df.iloc[2, 9])                                # J3


def race_source():
    """'2 动态跑道图'!B4:F9 —— 6 部门 × 4 月份。"""
    df = _read("2 动态跑道图", header=None)
    depts = [df.iloc[i, 1] for i in range(3, 9)]            # B4:B9
    data = df.iloc[3:9, 2:6].astype(float).values           # C4:F9
    return pd.DataFrame(data, index=depts, columns=[f"{i}月" for i in range(1, 5)])


def nightingale_source():
    """'3 动态南丁格尔圆环图'!B4:G5 —— 5 来源 × 2 周期（占比）。"""
    df = _read("3 动态南丁格尔圆环图", header=None)
    cats = [df.iloc[2, c] for c in range(2, 7)]             # C3:G3
    vals = df.iloc[3:5, 2:7].astype(float).values          # C4:G5
    return pd.DataFrame(vals, index=["近7天", "近30天"], columns=cats)


def combo_source():
    """'4 动态组合图'!B3:F6 —— 4 类化妆品的销售额 / 利润 / 利润率。"""
    df = _read("4 动态组合图", header=None)
    cats = [df.iloc[2, c] for c in range(2, 6)]             # C3:F3
    sales = df.iloc[3, 2:6].astype(float).values           # C4:F4
    profit = df.iloc[4, 2:6].astype(float).values          # C5:F5
    rate = profit / sales
    return pd.DataFrame({"销售额": sales, "利润": profit, "利润率": rate}, index=cats)


def hr_detail():
    """'5 人力资源明细'!A1:G1471 —— HR 明细（切片器数据源）。"""
    return _read("5 人力资源明细", header=0)


def hr_pivot_target():
    """'5 透视表切片器' 缓存结果（切片器=市场拓展 时的各学历平均月收入）。"""
    return {"本科": 6138.317, "博士": 7187.0, "高中": 5853.630,
            "硕士": 6739.012, "专科": 6908.042, "总计": 6446.495}


def jade_source():
    """'6 VBA动态玉玦图'!B4:F5 —— 4 来源 × 2 周期。"""
    df = _read("6 VBA动态玉玦图", header=None)
    cats = [df.iloc[2, c] for c in range(2, 6)]             # C3:F3
    vals = df.iloc[3:5, 2:6].astype(float).values          # C4:F5
    return pd.DataFrame(vals, index=["近7天", "近30天"], columns=cats)


def bead_source():
    """'7 动态滑珠图'!B3:H8 —— 6 区域 × 6 月份 完成率。"""
    df = _read("7 动态滑珠图", header=None)
    regions = [df.iloc[i, 1] for i in range(2, 8)]         # B3:B8
    vals = df.iloc[2:8, 2:8].astype(float).values          # C3:H8
    return pd.DataFrame(vals, index=regions, columns=MONTHS)
