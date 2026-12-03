# -*- coding: utf-8 -*-
"""统计制图原理：按分析目的选图，并剖析"双轴图"反例。

业务背景：同样一组"年份×市场×销售额×利润"数据，选对图能一眼看出结论，选错图会误导决策。
          教材特意给出"不恰当的双轴图"作为反例：把销售额与利润画在同一张图的左右两个
          纵轴上，由于两轴刻度可被任意缩放/截断，两条线看起来"此消彼长"，制造虚假结论。
数据来源：chapter02_数据分析方法/data/sale制图.csv（GBK，year/market/sale/profit）。
分析目标：演示"比较→柱形、构成→饼/堆叠、趋势→折线、关系→散点、分布→箱线"的选图原则，
          复现误导性双轴图，并给出两种修正方案。
Excel/Power BI → Python 迁移要点：
          1) Excel 图表类型对应 matplotlib 的 bar/pie/plot/scatter/boxplot；
          2) 次坐标轴对应 ax.twinx()——它正是"双轴陷阱"的根源，因为右轴范围可任意设定；
          3) 修正思路：① 两轴均从 0 起且刻度成比例；② 改用"利润率"单轴图 / 小多图，
             把不可直接比较的绝对量转化为可比较的相对量。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import (setup_chinese_font, read_csv, save_fig, save_csv,
                    section, report)

setup_chinese_font()

COLORS = ["#4C72B0", "#DD8452", "#55A868", "#C44E52"]


def load_data():
    """读取销售数据并派生"利润率"指标。"""
    df = read_csv(HERE / "data" / "sale制图.csv")
    df["利润率"] = df["profit"] / df["sale"]
    return df


def chart_selection_panel(df):
    """按分析目的选图的 2×3 面板。"""
    by_market = df.groupby("market", as_index=False).agg(销售额=("sale", "sum"), 利润=("profit", "sum"))
    by_year = df.groupby("year", as_index=False).agg(销售额=("sale", "sum"), 利润=("profit", "sum"))

    fig, axes = plt.subplots(2, 3, figsize=(16, 9))
    fig.suptitle("统计制图原理：按分析目的选择合适的图形", fontsize=16, fontweight="bold")

    # ① 比较：柱形图（比较不同市场的销售额）
    ax = axes[0, 0]
    ax.bar(by_market["market"], by_market["销售额"], color=COLORS[:len(by_market)])
    ax.set_title("① 比较 → 柱形图：各市场销售额")
    ax.set_ylabel("销售额")

    # ② 构成：饼图（各市场销售额占比）
    ax = axes[0, 1]
    ax.pie(by_market["销售额"], labels=by_market["market"], autopct="%1.1f%%",
           startangle=90, colors=COLORS[:len(by_market)])
    ax.set_title("② 构成 → 饼图：销售额占比")

    # ③ 趋势：折线图（销售额随年份变化）
    ax = axes[0, 2]
    ax.plot(by_year["year"].astype(str), by_year["销售额"], marker="o", lw=2,
            color=COLORS[0], label="销售额")
    ax.plot(by_year["year"].astype(str), by_year["利润"], marker="s", lw=2,
            color=COLORS[1], label="利润")
    ax.set_title("③ 趋势 → 折线图：销售额/利润逐年变化")
    ax.legend(fontsize=8)

    # ④ 关系：散点图（销售额 vs 利润）
    ax = axes[1, 0]
    ax.scatter(df["sale"], df["profit"], c=COLORS[2], s=60, alpha=.8)
    ax.set_title("④ 关系 → 散点图：销售额 vs 利润")
    ax.set_xlabel("销售额")
    ax.set_ylabel("利润")

    # ⑤ 分布：箱线图（各市场销售额分布）
    ax = axes[1, 1]
    data_box = [df.loc[df["market"] == m, "sale"].values for m in by_market["market"]]
    ax.boxplot(data_box, patch_artist=True, boxprops=dict(facecolor="#9ecae1"))
    ax.set_xticks(range(1, len(by_market) + 1))
    ax.set_xticklabels(by_market["market"].tolist())
    ax.set_title("⑤ 分布 → 箱线图：各市场销售额分布")

    # ⑥ 构成（随时间）：堆叠柱形图
    ax = axes[1, 2]
    pivot = df.pivot_table(index="year", columns="market", values="sale", aggfunc="sum")
    pivot.plot(kind="bar", stacked=True, ax=ax, color=COLORS[:len(pivot.columns)])
    ax.set_title("⑥ 构成 → 堆叠柱形图：各年市场构成")
    ax.set_ylabel("销售额")
    ax.legend(fontsize=8)

    fig.tight_layout(rect=[0, 0, 1, .96])
    save_fig(fig, "exp08_选图原则_面板", HERE)
    plt.close(fig)
    return by_market, by_year


def bad_dual_axis(df):
    """反例：左右两轴刻度被刻意设置成不同范围，制造"虚假反向关系"。"""
    by_year = df.groupby("year", as_index=False).agg(销售额=("sale", "sum"), 利润=("profit", "sum"))
    fig, ax1 = plt.subplots(figsize=(9, 5))
    color1, color2 = "#4C72B0", "#C44E52"

    l1 = ax1.plot(by_year["year"].astype(str), by_year["销售额"], marker="o",
                  lw=2.5, color=color1, label="销售额（左轴）")
    ax1.set_ylabel("销售额", color=color1)
    ax1.set_ylim(90000, 110000)  # 左轴范围较窄，放大波动
    ax1.tick_params(axis="y", labelcolor=color1)

    ax2 = ax1.twinx()
    l2 = ax2.plot(by_year["year"].astype(str), by_year["利润"], marker="s",
                  lw=2.5, color=color2, label="利润（右轴）")
    ax2.set_ylabel("利润", color=color2)
    ax2.set_ylim(0, 40000)   # 右轴从 0 起且范围大，利润线被压平
    ax2.invert_yaxis()       # 更恶劣：右轴反向，使利润看起来"反向变化"
    ax2.tick_params(axis="y", labelcolor=color2)

    ax1.set_title("反例：不恰当的双轴图（刻意错位/反转刻度 → 制造虚假结论）", color="#8B0000")
    lines = l1 + l2
    ax1.legend(lines, [ln.get_label() for ln in lines], loc="upper left", fontsize=9)
    save_fig(fig, "exp08_反例_双轴图", HERE)
    plt.close(fig)


def corrected_dual_axis(df):
    """修正：① 两轴都从 0 起且刻度成比例；② 更推荐用利润率单轴图。"""
    by_year = df.groupby("year", as_index=False).agg(
        销售额=("sale", "sum"), 利润=("profit", "sum"))
    by_year["利润率"] = by_year["利润"] / by_year["销售额"]

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))

    # 修正方案 A：对齐刻度（两轴均从 0 起，且右轴上限 = 左轴上限 × 0.3，比例固定）
    ax1 = axes[0]
    color1, color2 = "#4C72B0", "#C44E52"
    l1 = ax1.plot(by_year["year"].astype(str), by_year["销售额"], marker="o",
                  lw=2.5, color=color1, label="销售额（左轴）")
    ax1.set_ylim(0, 120000)
    ax1.set_ylabel("销售额", color=color1)
    ax2 = ax1.twinx()
    l2 = ax2.plot(by_year["year"].astype(str), by_year["利润"], marker="s",
                  lw=2.5, color=color2, label="利润（右轴）")
    ax2.set_ylim(0, 36000)  # 120000 × 0.3：与左轴成固定比例，不反转、不截断
    ax2.set_ylabel("利润", color=color2)
    ax1.set_title("修正 A：双轴从 0 起且刻度成比例（不误导）")
    ax1.legend(l1 + l2, [ln.get_label() for ln in l1 + l2], loc="upper left", fontsize=9)

    # 修正方案 B（最佳）：转为可比的相对指标——利润率，单轴折线图
    ax = axes[1]
    ax.plot(by_year["year"].astype(str), by_year["利润率"], marker="o",
            lw=2.5, color="#55A868")
    ax.set_ylim(0, max(by_year["利润率"]) * 1.2)
    ax.set_title("修正 B（推荐）：单轴看利润率，避免绝对量不可比")
    ax.set_ylabel("利润率")

    fig.tight_layout()
    save_fig(fig, "exp08_修正_双轴图", HERE)
    plt.close(fig)
    return by_year


def main():
    section("1. 读取数据并派生利润率")
    df = load_data()
    report("记录数", len(df))
    report("年份", sorted(df["year"].unique().tolist()))
    report("市场", sorted(df["market"].unique().tolist()))
    save_csv(df, "exp08_销售利润明细_含利润率", HERE)

    section("2. 按分析目的选图（比较/构成/趋势/关系/分布）")
    by_market, by_year = chart_selection_panel(df)
    save_csv(by_market, "exp08_各市场汇总", HERE)
    print(by_market.to_string(index=False))

    section("3. 反例：不恰当的双轴图")
    print("  双轴陷阱：左右轴刻度可任意缩放/截断/反转，使两条本不相关的曲线")
    print("  看起来'此消彼长'；销售额与利润单位/量级不同，绝对值本不该直接比较。")
    bad_dual_axis(df)

    section("4. 修正：对齐刻度 + 利润率单轴图")
    fixed = corrected_dual_axis(df)
    save_csv(fixed, "exp08_各年份汇总_含利润率", HERE)
    print(fixed.round(4).to_string(index=False))

    section("完成")
    print("  已输出选图面板、双轴反例、修正对比图及 3 份 CSV。")


if __name__ == "__main__":
    main()
