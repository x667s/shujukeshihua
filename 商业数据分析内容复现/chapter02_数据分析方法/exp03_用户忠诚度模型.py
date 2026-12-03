# -*- coding: utf-8 -*-
"""用户忠诚度模型：潜在/易流失用户识别 + 基于四分位数的客户价值分层。

业务背景：零售企业以 2021-01-01 为分析时点，把最近 13 周（起点 2020-10-02）作为观察窗口：
          "潜在用户"= 窗口前从未消费、窗口内仅消费 1 次的新客，需重点培育；
          "易流失用户"= 窗口内无任何消费的老客，需召回干预。
          对其余活跃用户，再按"消费次数"和"消费金额"的四分位数做客户价值分层，
          找出值得重点维护的高价值客户。
数据来源：data/1-3用户忠诚度模型.xlsx 的"销售流水表"工作表
          （订单编号、会员编号、消费日期、产品编号、消费金额）。
分析目标：识别潜在用户与易流失用户；对剩余用户按消费次数/消费金额的 Q1、Q3 切成
          低/中/高三档并映射为 9 类价值客户；输出全量会员分类 CSV、分类分布图与分层散点图。
Excel/Power BI → Python 迁移要点：Power BI 中用 CALCULATE + 时间切片统计窗口前后消费次数，
          用 PERCENTILE.INC 求 0.25/0.75 分位数作为切片阈值，再用 SWITCH 映射客户类别；
          Python 中用布尔掩码划分潜在/易流失，用 Series.quantile 求分位数并分层作图。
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

ANALYSIS_DATE = pd.Timestamp("2021-01-01")       # 教材给定的分析时点
WINDOW_START = pd.Timestamp("2020-10-02")        # 最近 13 周起点

# 消费次数等级 × 消费金额等级 → 客户价值类别（3×3 九宫格）
VALUE_MAP = {
    ("高", "高"): "重要价值客户",
    ("高", "中"): "重要成长客户",
    ("高", "低"): "重要发展客户",
    ("中", "高"): "重要保持客户",
    ("中", "中"): "一般价值客户",
    ("中", "低"): "一般发展客户",
    ("低", "高"): "一般保持客户",
    ("低", "中"): "一般挽留客户",
    ("低", "低"): "低价值客户",
}
CATEGORY_ORDER = ["潜在用户", "易流失用户"] + list(dict.fromkeys(VALUE_MAP.values()))


def load_and_clean():
    """读取销售流水表并清洗：日期解析、金额强转、去除脏数据。"""
    df = read_excel(HERE / "data" / "1-3用户忠诚度模型.xlsx", sheet_name="销售流水表")
    df["消费日期"] = pd.to_datetime(df["消费日期"], errors="coerce")
    df["消费金额"] = pd.to_numeric(df["消费金额"], errors="coerce")
    before = len(df)
    df = df.dropna(subset=["会员编号", "订单编号", "消费日期", "消费金额"])
    df = df[df["消费金额"] >= 0]
    if len(df) < before:
        print(f"  [清洗] 剔除 {before - len(df)} 条关键字段缺失或金额为负的脏记录")
    return df


def compute_member_metrics(df):
    """按会员汇总消费次数（distinct 订单编号）与消费金额（sum）。"""
    return df.groupby("会员编号").agg(
        消费次数=("订单编号", "nunique"),
        消费金额=("消费金额", "sum"),
    ).reset_index()


def identify_special_users(df, members):
    """识别潜在用户与易流失用户（与教材参考口径一致）。"""
    pre = (df[df["消费日期"] < WINDOW_START]
           .groupby("会员编号")["订单编号"].nunique()
           .reindex(members["会员编号"], fill_value=0))
    post = (df[df["消费日期"] >= WINDOW_START]
            .groupby("会员编号")["订单编号"].nunique()
            .reindex(members["会员编号"], fill_value=0))
    potential = (pre.values == 0) & (post.values == 1)
    churn = (post.values == 0)
    return potential, churn


def level_of(series, q1, q3):
    """按 Q1/Q3 把连续变量切成 低(<=Q1) / 中 / 高(>Q3) 三档。"""
    return np.where(series <= q1, "低", np.where(series > q3, "高", "中"))


def classify(df, members):
    """完成潜在/易流失识别与其余用户的价值分层，返回全量分类表与分位数。"""
    potential, churn = identify_special_users(df, members)
    members = members.copy()
    members["用户类别"] = ""
    members.loc[potential, "用户类别"] = "潜在用户"
    members.loc[churn, "用户类别"] = "易流失用户"

    rest = ~(potential | churn)
    rest_df = members.loc[rest, ["消费次数", "消费金额"]]
    cnt_q1, cnt_q3 = rest_df["消费次数"].quantile(0.25), rest_df["消费次数"].quantile(0.75)
    amt_q1, amt_q3 = rest_df["消费金额"].quantile(0.25), rest_df["消费金额"].quantile(0.75)

    cnt_level = level_of(rest_df["消费次数"], cnt_q1, cnt_q3)
    amt_level = level_of(rest_df["消费金额"], amt_q1, amt_q3)
    members.loc[rest, "消费次数等级"] = cnt_level
    members.loc[rest, "消费金额等级"] = amt_level
    members.loc[rest, "用户类别"] = [VALUE_MAP[(c, a)] for c, a in zip(cnt_level, amt_level)]

    cols = ["会员编号", "消费次数", "消费金额", "消费次数等级", "消费金额等级", "用户类别"]
    return members[cols], (cnt_q1, cnt_q3, amt_q1, amt_q3), (int(potential.sum()), int(churn.sum()), int(rest.sum()))


def plot_results(classified, counts, quartiles):
    """绘制分类分布柱状图与消费次数-消费金额分层散点图。"""
    cnt_q1, cnt_q3, amt_q1, amt_q3 = quartiles
    colors = plt.cm.tab20(np.linspace(0, 1, len(CATEGORY_ORDER)))
    cmap = dict(zip(CATEGORY_ORDER, colors))

    # 1) 分类分布柱状图
    fig1, ax = plt.subplots(figsize=(12, 5.5))
    vals = counts["会员数"].values
    bars = ax.bar(counts["用户类别"], vals, color=[cmap[c] for c in counts["用户类别"]])
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, v, str(int(v)),
                ha="center", va="bottom", fontsize=9)
    ax.set_title("用户忠诚度模型 — 各类用户数量")
    ax.set_ylabel("会员数")
    ax.tick_params(axis="x", rotation=40)
    ax.grid(axis="y", alpha=0.25)
    fig1.tight_layout()
    save_fig(fig1, "exp03_用户分类分布", HERE)
    plt.close(fig1)

    # 2) 消费次数 vs 消费金额 分层散点图
    fig2, ax = plt.subplots(figsize=(10, 6.5))
    for cat in CATEGORY_ORDER:
        sub = classified[classified["用户类别"] == cat]
        if sub.empty:
            continue
        ax.scatter(sub["消费次数"], sub["消费金额"], s=28, alpha=0.65,
                   c=[cmap[cat]], label=cat, edgecolors="none")
    ax.axvline(cnt_q1, color="gray", ls="--", lw=1)
    ax.axvline(cnt_q3, color="gray", ls="--", lw=1)
    ax.axhline(amt_q1, color="gray", ls="--", lw=1)
    ax.axhline(amt_q3, color="gray", ls="--", lw=1)
    ax.text(cnt_q1, ax.get_ylim()[1] * 0.95, f" Q1={cnt_q1:g}", color="#555", fontsize=9)
    ax.text(cnt_q3, ax.get_ylim()[1] * 0.95, f" Q3={cnt_q3:g}", color="#555", fontsize=9)
    ax.set_xlabel("消费次数（distinct 订单编号）")
    ax.set_ylabel("消费金额")
    ax.set_title("客户价值四分位数分层散点图（剔除潜在/易流失用户）")
    ax.legend(fontsize=8, loc="upper left", ncol=2, framealpha=0.9)
    ax.grid(alpha=0.25)
    fig2.tight_layout()
    save_fig(fig2, "exp03_客户价值分层散点图", HERE)
    plt.close(fig2)


def main():
    section("实验3 用户忠诚度模型")
    df = load_and_clean()
    report("有效流水数", len(df))
    report("分析时点", ANALYSIS_DATE.strftime("%Y-%m-%d"))
    report("最近13周起点", WINDOW_START.strftime("%Y-%m-%d"))

    members = compute_member_metrics(df)
    report("会员总数", len(members))
    classified, quartiles, (n_potential, n_churn, n_rest) = classify(df, members)
    cnt_q1, cnt_q3, amt_q1, amt_q3 = quartiles
    report("消费次数 Q1/Q3（参考答案 4 / 7）", f"{cnt_q1:g} / {cnt_q3:g}")
    report("消费金额 Q1/Q3（参考答案 3198 / 5724）", f"{amt_q1:g} / {amt_q3:g}")
    report("潜在用户", n_potential)
    report("易流失用户", n_churn)
    report("其余活跃用户", n_rest)

    counts = (classified["用户类别"].value_counts()
              .reindex(CATEGORY_ORDER, fill_value=0).rename("会员数")
              .reset_index().rename(columns={"index": "用户类别"}))
    section("用户分类汇总")
    print(counts.to_string(index=False))

    save_csv(classified, "exp03_用户分类结果", HERE)
    save_csv(counts, "exp03_分类统计", HERE)
    plot_results(classified, counts, quartiles)
    print("\n实验3 完成。")


if __name__ == "__main__":
    main()
