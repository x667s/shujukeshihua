# -*- coding: utf-8 -*-
"""RFM 模型：基于最近消费、消费频率与消费金额的客户价值八分类。

业务背景：零售企业希望识别高价值客户并针对性运营。RFM 模型用三个指标刻画客户：
          R（Recency，最近一次消费距分析时点的天数，越小越近越好）、
          F（Frequency，消费次数，即不同流水号数）、M（Monetary，消费金额合计）。
          每个指标按"是否高于均值"二分，共组合出 8 类客户（重要/一般 × 价值/发展/保持/挽留）。
数据来源：data/1-2RFM模型.xlsx 的"原始数据"工作表
          （流水号、用户编号、一级品类、二级品类、产品描述、会员创建日期、销售日期、销售金额）。
分析目标：以 2019-08-03 为分析时点，计算每个用户的 R/F/M，按均值打"高/低"标签，
          映射为 8 类客户，输出用户级 RFM 明细、分群人数统计、分群柱状图与占比饼图。
Excel/Power BI → Python 迁移要点：Power BI 中用 DAX 建立"分析时点"参数表并计算
          R=分析时点-最大销售日期、F=distinctcount(流水号)、M=sum(销售金额)，再用 IF 与 SWITCH
          映射 8 类；Python 中用 groupby.agg 完成汇总，用布尔组合完成 8 类映射，用 matplotlib 作图。
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

from common import (setup_chinese_font, read_csv, read_excel, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()

ANALYSIS_DATE = pd.Timestamp("2019-08-03")  # 教材业务背景中给定的分析时点

# R程度(是否近期消费) / F程度 / M程度 → 用户类别（与教材"业务背景"表一致）
SEGMENT_MAP = {
    ("高", "高", "高"): "重要价值用户",
    ("高", "低", "高"): "重要发展用户",
    ("低", "高", "高"): "重要保持用户",
    ("低", "低", "高"): "重要挽留用户",
    ("高", "高", "低"): "一般价值用户",
    ("高", "低", "低"): "一般发展用户",
    ("低", "高", "低"): "一般保持用户",
    ("低", "低", "低"): "一般挽留用户",
}
SEGMENT_ORDER = [
    "重要价值用户", "重要发展用户", "重要保持用户", "重要挽留用户",
    "一般价值用户", "一般发展用户", "一般保持用户", "一般挽留用户",
]


def load_and_clean():
    """读取原始流水并清洗：日期解析、金额强转、剔除无效记录。"""
    df = read_excel(HERE / "data" / "1-2RFM模型.xlsx", sheet_name="原始数据")
    df["销售日期"] = pd.to_datetime(df["销售日期"], errors="coerce")
    df["销售金额"] = pd.to_numeric(df["销售金额"], errors="coerce")
    before = len(df)
    df = df.dropna(subset=["用户编号", "流水号", "销售日期", "销售金额"])
    df = df[df["销售金额"] >= 0]
    if len(df) < before:
        print(f"  [清洗] 剔除 {before - len(df)} 条关键字段缺失或金额为负的脏记录")
    return df


def compute_rfm(df):
    """计算每个用户的 R/F/M，按均值打高低标签并映射到 8 类客户。"""
    rfm = df.groupby("用户编号").agg(
        R=("销售日期", lambda s: (ANALYSIS_DATE - s.max()).days),
        F=("流水号", "nunique"),
        M=("销售金额", "sum"),
    )
    rfm = rfm.reset_index()

    r_mean, f_mean, m_mean = rfm["R"].mean(), rfm["F"].mean(), rfm["M"].mean()
    # R 是"距今天数"，越小越好：R 小于均值代表最近有消费，记为"高"（近期度高）
    rfm["R程度"] = np.where(rfm["R"] < r_mean, "高", "低")
    rfm["F程度"] = np.where(rfm["F"] > f_mean, "高", "低")
    rfm["M程度"] = np.where(rfm["M"] > m_mean, "高", "低")
    rfm["用户类别"] = [
        SEGMENT_MAP[(r, f, m)]
        for r, f, m in zip(rfm["R程度"], rfm["F程度"], rfm["M程度"])
    ]
    rfm = rfm[["用户编号", "R", "F", "M", "R程度", "F程度", "M程度", "用户类别"]]
    return rfm, (r_mean, f_mean, m_mean)


def plot_segments(counts):
    """绘制分群人数柱状图与占比饼图。"""
    colors = plt.cm.tab10(np.linspace(0, 1, len(SEGMENT_ORDER)))

    fig1, ax = plt.subplots(figsize=(11, 5.5))
    bars = ax.bar(counts["用户类别"], counts["用户数"], color=colors)
    for b, v in zip(bars, counts["用户数"]):
        ax.text(b.get_x() + b.get_width() / 2, v, str(int(v)),
                ha="center", va="bottom", fontsize=10)
    ax.set_title("RFM 客户八分类 — 各分群用户数")
    ax.set_ylabel("用户数")
    ax.tick_params(axis="x", rotation=30)
    ax.grid(axis="y", alpha=0.25)
    fig1.tight_layout()
    save_fig(fig1, "exp02_RFM分群柱状图", HERE)
    plt.close(fig1)

    fig2, ax = plt.subplots(figsize=(8, 8))
    ax.pie(counts["用户数"], labels=counts["用户类别"], autopct="%1.1f%%",
           colors=colors, startangle=90,
           wedgeprops={"edgecolor": "white", "linewidth": 1.2})
    ax.set_title("RFM 客户八分类 — 分群占比")
    fig2.tight_layout()
    save_fig(fig2, "exp02_RFM分群占比饼图", HERE)
    plt.close(fig2)


def main():
    section("实验2 RFM 模型")
    df = load_and_clean()
    report("有效流水数", len(df))
    report("用户数", df["用户编号"].nunique())
    report("分析时点", ANALYSIS_DATE.strftime("%Y-%m-%d"))

    rfm, (r_mean, f_mean, m_mean) = compute_rfm(df)
    report("R均值（参考答案≈82.74）", f"{r_mean:.4f}")
    report("F均值（参考答案≈3.72）", f"{f_mean:.4f}")
    report("M均值（参考答案≈743.4）", f"{m_mean:.4f}")

    counts = (rfm["用户类别"].value_counts()
              .reindex(SEGMENT_ORDER, fill_value=0).rename("用户数")
              .reset_index().rename(columns={"index": "用户类别"}))
    counts["占比"] = counts["用户数"] / counts["用户数"].sum()
    section("RFM 八类客户分布")
    print(counts.to_string(index=False))

    save_csv(rfm, "exp02_用户RFM明细", HERE)
    save_csv(counts, "exp02_RFM分群统计", HERE)
    plot_segments(counts)
    print("\n实验2 完成。")


if __name__ == "__main__":
    main()
