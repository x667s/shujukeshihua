# -*- coding: utf-8 -*-
"""第4章「可视化看板」数据访问与指标计算层。

原书第4章有两个看板案例：
  A) 人力资源可视化看板（'第四章 人力资源可视化看板.xlsx'，1470 行明细 + 6 图表 + 卡片图）；
  B) 销售数据大屏（'第四章 销售看板参考.xlsx'，8564 行销售 + 48 行成本 + 11 图表）。

Excel 中所有图表数据都来自辅助区域里的大量 COUNTIFS / SUMIFS / RANK 公式。
本模块用 pandas 复现这些透视聚合，作为 Python 看板的数据源，并可与 Excel
缓存结果逐项核对。
"""
from pathlib import Path
import warnings

import pandas as pd

warnings.filterwarnings("ignore")

HERE = Path(__file__).resolve().parent
HR_FILE = HERE / "data" / "第四章 人力资源可视化看板.xlsx"
SALE_FILE = HERE / "data" / "第四章 销售看板参考.xlsx"

MONTHS = [f"{i}月" for i in range(1, 13)]
REGION_ORDER = ["华北", "华南", "东北", "西北", "西南", "华东"]
EXPRESS_ORDER = ["顺丰", "韵达", "中通", "申通", "圆通", "EMS"]
CAT_ORDER = ["办公用品", "家具产品", "数码电子"]
AGE_ORDER = ["18-24", "25-29", "30-34", "35-39", "40=<"]
EDU_ORDER = ["专科以下", "专科", "本科", "硕士研究生", "博士研究生"]
MARRIAGE_ORDER = ["单身", "已婚", "离异"]
DEPT_ORDER = ["销售部", "研发部", "信息技术部", "行政部", "人力资源部", "财务部"]
CHANGE_ORDER = ["入职", "转入", "转出"]


def hr_raw():
    return pd.read_excel(HR_FILE, sheet_name="202203人员基础信息", engine="openpyxl")


def sale_detail():
    return pd.read_excel(SALE_FILE, sheet_name="销售明细", engine="openpyxl")


def cost_detail():
    return pd.read_excel(SALE_FILE, sheet_name="成本明细", engine="openpyxl")


# ---------------- A. 人力资源看板指标 ----------------
def hr_metrics(df=None):
    """复现 6 个图表的 COUNTIFS 聚合 + 总人数卡片。"""
    df = hr_raw() if df is None else df
    return {
        "总人数": len(df),
        "年龄": df["年龄段"].value_counts().reindex(AGE_ORDER).fillna(0).astype(int),
        "性别": df["性别"].value_counts().reindex(["男", "女"]).fillna(0).astype(int),
        "学历": df["学历"].value_counts().reindex(EDU_ORDER).fillna(0).astype(int),
        "婚姻状况": df["婚姻状况"].value_counts().reindex(MARRIAGE_ORDER).fillna(0).astype(int),
        "部门": df["部门"].value_counts().reindex(DEPT_ORDER).fillna(0).astype(int),
        "入转调": df["本月入转调"].value_counts().reindex(CHANGE_ORDER).fillna(0).astype(int),
    }


# 核对参考值。说明：原 Excel 辅助区 K24=COUNTIFS(学历,J25)、K25=COUNTIFS(学历,J24)
# 存在交叉引用笔误，导致原图把「专科以下/专科」两个数标反（缓存 282/170）。
# 按明细数据真实分布应为 专科以下=170、专科=282；Python 直接由明细聚合，结果正确。
HR_EXPECT = {
    "总人数": 1470,
    "年龄": {"18-24": 97, "25-29": 229, "30-34": 325, "35-39": 297, "40=<": 522},
    "性别": {"男": 882, "女": 588},
    "学历": {"专科以下": 170, "专科": 282, "本科": 572, "硕士研究生": 398, "博士研究生": 48},
    "婚姻状况": {"单身": 470, "已婚": 673, "离异": 327},
    "部门": {"销售部": 437, "研发部": 799, "信息技术部": 162, "行政部": 9, "人力资源部": 46, "财务部": 17},
    "入转调": {"入职": 40, "转入": 5, "转出": 5},
}


# ---------------- B. 销售看板指标 ----------------
def sale_metrics(sale, cost, month):
    """复现 '统计数据' 中围绕控件月份 D2 的全部 SUMIFS / COUNTIFS / RANK。

    返回 dict：KPI + 各图表所用 DataFrame/Series。
    """
    s = sale[sale["月份_销售"] == month]
    c = cost[cost["月份_成本"] == month]
    order_amt = s["订单额"].sum()
    profit_amt = s["利润额"].sum()
    cost_amt = c["成本"].sum()
    qty = len(s)
    rate = profit_amt / order_amt if order_amt else 0.0

    # 区域销量 / 快递公司销量 / 产品类别销量
    region = s["区域"].value_counts().reindex(REGION_ORDER).fillna(0).astype(int)
    express = s["快递公司"].value_counts().reindex(EXPRESS_ORDER).fillna(0).astype(int)
    category = s["产品类别"].value_counts().reindex(CAT_ORDER).fillna(0).astype(int)

    # 成本类别金额 + 占比（占比 = 金额/总成本；辅助 = 1-占比）
    cost_cat = c.groupby("类别")["成本"].sum().reindex(["推广", "其他", "人工", "产品"]).fillna(0)
    cost_share = (cost_cat / cost_amt) if cost_amt else cost_cat * 0

    # 各月销售额（全年 12 个月，用于面积图）
    month_sales = sale.groupby("月份_销售")["订单额"].sum().div(10000)
    month_sales = month_sales.reindex(MONTHS).fillna(0)

    # 商品销售额 Top3（当月，按产品名 SUMIFS 后 RANK）
    top = s.groupby("产品名称")["订单额"].sum().sort_values(ascending=False).head(3).div(10000)

    # 销量环比：本月 vs 上月
    idx = MONTHS.index(month)
    prev_month = MONTHS[idx - 1] if idx > 0 else None
    qty_now = qty
    qty_prev = int((sale["月份_销售"] == prev_month).sum()) if prev_month else 0
    qoq = (qty_now / qty_prev - 1) if qty_prev else 0.0

    return {
        "month": month,
        "成本": cost_amt, "销量": qty, "销售额": order_amt / 10000,
        "利润额": profit_amt / 10000, "利润率": rate,
        "区域销量": region, "快递销量": express, "类别销量": category,
        "成本类别": cost_cat, "成本占比": cost_share,
        "各月销售额": month_sales, "Top3商品": top,
        "环比": {"本月": qty_now, "上月": qty_prev, "标签": (
            f"{prev_month}→{month}" if prev_month else month), "环比": qoq},
    }


SALE_EXPECT_9 = {"成本": 929.246896, "销量": 751, "销售额": 134.28874355,
                 "利润额": 16.37462186, "利润率": 0.12193592}
