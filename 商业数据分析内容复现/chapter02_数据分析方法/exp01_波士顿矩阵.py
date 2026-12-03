# -*- coding: utf-8 -*-
"""波士顿矩阵：品牌销售额、市场占有率与环比增长率的四象限分析。

业务背景：某饮品企业希望对旗下各品牌产品进行组合管理，借鉴波士顿矩阵（BCG Matrix），
          以"市场增长率"和"市场占有率"两个维度把品牌划分为明星、金牛、问题、瘦狗四类，
          从而决定资源投放方向（明星加大投入、金牛维持收割、问题谨慎培育、瘦狗考虑淘汰）。
数据来源：data/1-1波士顿矩阵.xlsx 的"销售表"工作表（订单ID、销售日期、品牌、规格、单价、销量）。
分析目标：计算各品牌销售额、市场占有率与销售额环比增长率；以"总市场环比增长率"和
          "品牌平均市场占有率"为分界线，把品牌划入 BCG 四象限并绘制带标签的气泡散点图。
Excel/Power BI → Python 迁移要点：Power BI 中用 DAX 度量值计算"订单金额=单价*销量"、
          按月汇总后求环比；Python 中用 pandas groupby + pct_change 实现同样的汇总逻辑，
          并用 matplotlib 的 scatter（气泡大小=销售额）+ axvline/axhline 还原四象限图。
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


def load_and_clean():
    """读取销售表并做数据清洗：日期解析、数值字段强转、去除脏数据。"""
    df = read_excel(HERE / "data" / "1-1波士顿矩阵.xlsx", sheet_name="销售表")
    df["销售日期"] = pd.to_datetime(df["销售日期"], errors="coerce")
    for col in ("单价", "销量"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    before = len(df)
    df = df.dropna(subset=["销售日期", "品牌", "单价", "销量"])
    df = df[df["销量"] > 0]
    if len(df) < before:
        print(f"  [清洗] 剔除 {before - len(df)} 条日期/数值缺失或销量非正的脏记录")
    df["订单金额"] = df["单价"] * df["销量"]
    df["销售月"] = df["销售日期"].dt.to_period("M").dt.to_timestamp()
    return df


def compute_bcg(df):
    """计算品牌汇总指标、总市场环比增长率、品牌平均市场占有率及 BCG 象限。"""
    # 总市场：按月汇总的销售额
    monthly_total = df.groupby("销售月")["订单金额"].sum().sort_index()
    total_growth = float(monthly_total.pct_change().iloc[-1])

    # 各品牌市场份额（占全部销售额的比例）
    brand_amount = df.groupby("品牌")["订单金额"].sum().sort_values(ascending=False)
    total_amount = brand_amount.sum()
    brand_share = brand_amount / total_amount
    avg_share = float(brand_share.mean())  # 与参考答案 0.0714（=1/14）一致

    # 各品牌销售额环比增长率：最近一个月 vs 上一个月
    pivot = df.pivot_table(index="品牌", columns="销售月", values="订单金额",
                           aggfunc="sum", fill_value=0.0).sort_index(axis=1)
    months = list(pivot.columns)
    last, prev = months[-1], months[-2]
    prev_safe = pivot[prev].where(pivot[prev] > 0, np.nan)
    brand_growth = (pivot[last] - pivot[prev]) / prev_safe
    brand_growth = brand_growth.reindex(brand_amount.index)

    # BCG 四象限划分：高增长/低增长、高份额/低份额
    high_growth = brand_growth >= total_growth
    high_share = brand_share >= avg_share

    def quadrant(hg, hs):
        if hg and hs:
            return "明星"
        if (not hg) and hs:
            return "金牛"
        if hg and (not hs):
            return "问题"
        return "瘦狗"

    result = pd.DataFrame({
        "品牌": brand_share.index,
        "销售额": brand_amount.values,
        "市场占有率": brand_share.values,
        "销售额环比增长率": brand_growth.values,
    })
    result["象限"] = [quadrant(hg, hs) for hg, hs in zip(high_growth, high_share)]
    result = result.sort_values(["象限", "销售额"], ascending=[True, False]).reset_index(drop=True)
    return result, monthly_total, total_growth, avg_share


def plot_bcg(result, total_growth, avg_share):
    """绘制 BCG 气泡散点图：x=环比增长率，y=市场占有率，size=销售额。"""
    colors = {"明星": "#e74c3c", "金牛": "#f39c12", "问题": "#3498db", "瘦狗": "#95a5a6"}
    fig, ax = plt.subplots(figsize=(11, 7))
    for quad, color in colors.items():
        sub = result[result["象限"] == quad]
        if sub.empty:
            continue
        sizes = sub["销售额"] / sub["销售额"].max() * 1600 + 120
        ax.scatter(sub["销售额环比增长率"], sub["市场占有率"], s=sizes,
                   c=color, alpha=0.7, edgecolors="white", linewidths=1.2,
                   label=quad, zorder=3)
        for _, row in sub.iterrows():
            ax.annotate(row["品牌"],
                        (row["销售额环比增长率"], row["市场占有率"]),
                        textcoords="offset points", xytext=(0, 0),
                        ha="center", va="center", fontsize=10,
                        fontweight="bold", color="white", zorder=4)

    xl = result["销售额环比增长率"].min() - 0.05
    xr = result["销售额环比增长率"].max() + 0.05
    yl = 0.0
    yr = result["市场占有率"].max() * 1.2
    ax.axvline(total_growth, color="gray", ls="--", lw=1.2, zorder=1)
    ax.axhline(avg_share, color="gray", ls="--", lw=1.2, zorder=1)
    ax.text(xr - 0.005, yl + 0.008, "低份额", color="#7f8c8d", ha="right", va="bottom", fontsize=11)
    ax.text(xl + 0.005, avg_share + 0.003, "高份额", color="#c0392b", ha="left", va="bottom", fontsize=11)
    ax.annotate(f"总市场环比增长率={total_growth:.2%}", xy=(total_growth, yr * 0.55),
                xytext=(total_growth + 0.004, yr * 0.55), fontsize=9, color="#555555")
    ax.annotate(f"品牌平均占有率={avg_share:.2%}", xy=(total_growth, avg_share),
                xytext=(total_growth + 0.012, avg_share + 0.006), fontsize=9, color="#555555")

    ax.set_xlim(xl, xr)
    ax.set_ylim(yl, yr)
    ax.set_xlabel("销售额环比增长率（相对总市场增长率）")
    ax.set_ylabel("市场占有率")
    ax.set_title("波士顿矩阵（BCG）— 品牌组合分析（气泡大小=销售额）")
    ax.grid(alpha=0.25, zorder=0)
    ax.legend(title="象限", loc="upper left", framealpha=0.9)
    fig.tight_layout()
    save_fig(fig, "exp01_波士顿矩阵", HERE)
    plt.close(fig)


def main():
    section("实验1 波士顿矩阵（BCG）")
    df = load_and_clean()
    report("有效订单数", len(df))
    report("销售日期范围", f"{df['销售日期'].min():%Y-%m-%d} ~ {df['销售日期'].max():%Y-%m-%d}")

    result, monthly_total, total_growth, avg_share = compute_bcg(df)
    report("总市场环比增长率（参考答案≈0.0217）", f"{total_growth:.6f}")
    report("品牌平均市场占有率（参考答案≈0.0714）", f"{avg_share:.6f}")
    report("品牌数量", len(result))
    section("各品牌 BCG 分类结果")
    print(result.to_string(index=False))

    save_csv(result, "exp01_品牌BCG分类结果", HERE)
    save_csv(monthly_total.rename("总销售额").reset_index()
             .assign(销售月=lambda d: d["销售月"].dt.strftime("%Y-%m")),
             "exp01_月度总销售额", HERE)
    plot_bcg(result, total_growth, avg_share)
    print("\n实验1 完成。")


if __name__ == "__main__":
    main()
