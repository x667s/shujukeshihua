# -*- coding: utf-8 -*-
"""04_visuals.py — 12 张模板复现图 + 8 张业务模型图 + 1 张大屏预览。

设计约定
- 统一 200 dpi、白底、深蓝/青绿/珊瑚色系；
- 中文使用 Microsoft YaHei / SimHei，负号正常显示；
- 每张图含标题、副标题、单位、数据来源脚注；
- 模板图对照《Excel数据可视化——从图表到数据大屏》的图表类型与布局。
"""
from __future__ import annotations

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", str(Path(__file__).resolve().parents[1] / ".mplconfig"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import colors as mcolors
from matplotlib.patches import Circle, FancyArrowPatch, Rectangle, Wedge
from scipy.interpolate import make_interp_spline

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "outputs" / "tables"
FIG = ROOT / "outputs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)

# 统一色板
NAVY = "#0B3C5D"
TEAL = "#1D7874"
CORAL = "#E76F51"
GOLD = "#E9C46A"
SLATE = "#486581"
LIGHT = "#F5F7FA"
GRID = "#DCE5EE"
MUTED = "#829AB1"
PALETTE = ["#0B3C5D", "#1D7874", "#2A9D8F", "#E9C46A", "#F4A261", "#E76F51", "#6D597A", "#B56576"]
CAT_CN = {
    "health_beauty": "美妆个护",
    "watches_gifts": "手表礼品",
    "bed_bath_table": "床品家纺",
    "sports_leisure": "运动休闲",
    "computers_accessories": "电脑配件",
    "furniture_decor": "家具装饰",
    "housewares": "家居用品",
    "cool_stuff": "酷玩礼品",
    "auto": "汽车用品",
    "toys": "玩具",
    "garden_tools": "园艺工具",
    "baby": "母婴",
    "perfumery": "香水",
    "telephony": "手机通讯",
    "office_furniture": "办公家具",
    "stationery": "文具",
    "computers": "电脑",
    "pet_shop": "宠物用品",
    "musical_instruments": "乐器",
    "small_appliances": "小家电",
    "home_construction": "家装",
    "consoles_games": "游戏机",
    "audio": "音频",
    "fashion_bags_accessories": "箱包配饰",
    "food": "食品",
    "drinks": "饮料",
    "books_general_interest": "图书",
    "signaling_and_security": "安防",
    "air_conditioning": "空调",
    "household_electrics": "家电",
    "electronics": "电子",
    "construction_tools_construction": "建筑工具",
    "fashion_shoes": "鞋履",
    "fashion_male_clothing": "男装",
    "fashion_female_clothing": "女装",
}
SEG_CN = {
    "Champions": "Champions\n核心高价值",
    "Loyal": "Loyal\n忠诚复购",
    "Potential Loyalist": "Potential Loyalist\n高价值近期一次客",
    "New": "New\n低价值近期新客",
    "At Risk": "At Risk\n高价值流失",
    "Need Attention": "Need Attention\n中价值沉默",
    "Hibernating": "Hibernating\n高价值沉默一次客",
    "Lost": "Lost\n低价值沉默",
}
SEG_ORDER = ["Champions", "Loyal", "Potential Loyalist", "New", "At Risk", "Need Attention", "Hibernating", "Lost"]
SEG_COLORS = {
    "Champions": "#0B3C5D",
    "Loyal": "#1D7874",
    "Potential Loyalist": "#2A9D8F",
    "New": "#8AC6BF",
    "At Risk": "#E76F51",
    "Need Attention": "#F4A261",
    "Hibernating": "#E9C46A",
    "Lost": "#B0BEC5",
}


def cn_cat(s: str) -> str:
    return CAT_CN.get(s, str(s).replace("_", " ").title())


def style() -> None:
    plt.rcParams.update(
        {
            "font.sans-serif": ["Microsoft YaHei", "SimHei", "Noto Sans SC"],
            "font.family": "sans-serif",
            "axes.unicode_minus": False,
            "figure.facecolor": "white",
            "axes.facecolor": "white",
            "axes.edgecolor": GRID,
            "axes.labelcolor": SLATE,
            "axes.titlecolor": "#102A43",
            "xtick.color": SLATE,
            "ytick.color": SLATE,
            "text.color": "#102A43",
            "axes.grid": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "grid.alpha": 0.7,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "font.size": 11,
            "axes.titlesize": 16,
            "axes.labelsize": 11,
            "legend.fontsize": 10,
        }
    )


def footer(fig, text: str = "数据来源：Olist Brazilian E-Commerce Public Dataset（2016-09—2018-10，分析窗口 2017-01—2018-08）") -> None:
    fig.text(0.995, -0.035, text, ha="right", va="top", fontsize=7.5, color=MUTED)


def save(fig, name: str) -> None:
    footer(fig)
    fig.savefig(FIG / name, dpi=200, bbox_inches="tight", facecolor="white", pad_inches=0.12)
    plt.close(fig)
    print("saved", name)


def title(ax, main: str, sub: str | None = None) -> None:
    ax.text(0, 1.115, main, transform=ax.transAxes, fontsize=16, fontweight="bold",
            color="#102A43", ha="left", va="bottom", clip_on=False)
    if sub:
        ax.text(0, 1.035, sub, transform=ax.transAxes, fontsize=9.2, color=SLATE,
                ha="left", va="bottom", clip_on=False)


def gradient_bars(ax, x, heights, width=0.62, cmap="YlGnBu", edge=NAVY):
    cmap = plt.get_cmap(cmap)
    for xi, h in zip(x, heights):
        if h <= 0:
            continue
        grad = np.linspace(0.35, 0.95, 256).reshape(-1, 1)
        im = ax.imshow(
            grad,
            extent=[xi - width / 2, xi + width / 2, 0, h],
            origin="lower",
            aspect="auto",
            cmap=cmap,
            zorder=2,
        )
        im.set_clip_path(Rectangle((xi - width / 2, 0), width, h, transform=ax.transData))
        ax.add_patch(Rectangle((xi - width / 2, 0), width, h, fill=False, edgecolor=edge, lw=0.8, zorder=3))


def load() -> dict:
    d = {}
    d["fact"] = pd.read_csv(TABLES / "orders_fact.csv", low_memory=False, parse_dates=["purchase"])
    d["monthly"] = pd.read_csv(TABLES / "monthly.csv")
    d["user"] = pd.read_csv(TABLES / "user_rfm.csv")
    d["seg"] = pd.read_csv(TABLES / "rfm_segments.csv")
    d["state"] = pd.read_csv(TABLES / "state_summary.csv")
    d["cat"] = pd.read_csv(TABLES / "category_abc.csv")
    d["cohort"] = pd.read_csv(TABLES / "cohort_matrix.csv", index_col=0)
    d["funnel"] = pd.read_csv(TABLES / "funnel.csv")
    d["km"] = pd.read_csv(TABLES / "kmeans_clusters.csv")
    d["km_sel"] = pd.read_csv(TABLES / "kmeans_k_selection.csv")
    d["sarima_hist"] = pd.read_csv(TABLES / "sarima_history.csv")
    d["sarima_bt"] = pd.read_csv(TABLES / "sarima_backtest.csv")
    d["sarima_fc"] = pd.read_csv(TABLES / "sarima_forecast.csv")
    d["sarima_ev"] = pd.read_csv(TABLES / "sarima_forecast_event.csv")
    d["metrics"] = json.loads((TABLES / "metrics_models.json").read_text(encoding="utf-8"))
    d["clean"] = json.loads((TABLES / "metrics_clean.json").read_text(encoding="utf-8"))
    return d


# ---------------------------------------------------------------------------
# 模板复现 01—12
# ---------------------------------------------------------------------------
def fig01(d):
    st = d["state"].sort_values("orders", ascending=False).head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(9.2, 5.2), constrained_layout=True)
    x = np.arange(len(st))
    gradient_bars(ax, x, st["orders"].values, width=0.66, cmap="YlGnBu")
    ax.set_xticks(x)
    ax.set_xticklabels(st["customer_state"], fontsize=11)
    ax.set_ylabel("订单量（单）")
    ax.set_xlim(-0.6, len(st) - 0.4)
    ax.set_ylim(0, st["orders"].max() * 1.18)
    for xi, v in zip(x, st["orders"].values):
        ax.text(xi, v + st["orders"].max() * 0.02, f"{v:,.0f}", ha="center", va="bottom", fontsize=9.5, color=NAVY)
    title(ax, "各州订单量：东南部高度集中", "渐变柱形图 · 复现《Excel数据可视化》2.1.1；颜色越深订单量越大")
    ax.text(0.99, 0.92, "SP 占全国 42.0%", transform=ax.transAxes, ha="right", fontsize=10, color=CORAL, fontweight="bold")
    save(fig, "fig01_gradient_bar_states.png")


def fig02(d):
    f = d["fact"]
    f = f[f["is_delivered"]]
    g = f.groupby("main_category").agg(orders=("order_id", "nunique"), score=("review_score", "mean")).reset_index()
    g = g[g["orders"] >= 500].sort_values("orders", ascending=False).head(15)
    g["label"] = g["main_category"].map(cn_cat)
    g = g.sort_values("score")
    overall = f["review_score"].mean()
    fig, ax = plt.subplots(figsize=(9.6, 5.6), constrained_layout=True)
    colors = [CORAL if s < overall else TEAL for s in g["score"]]
    bars = ax.barh(g["label"], g["score"], color=colors, alpha=0.9, height=0.65)
    ax.axvline(overall, color=NAVY, ls="--", lw=1.4)
    ax.text(overall + 0.01, len(g) - 0.35, f"全平台均值 {overall:.2f}", fontsize=9, color=NAVY)
    for b, s, n in zip(bars, g["score"], g["orders"]):
        ax.text(s + 0.03, b.get_y() + b.get_height() / 2, f"{s:.2f}  (n={n:,})", va="center", fontsize=8.5, color=SLATE,
                bbox=dict(fc="white", ec="none", alpha=0.72, pad=0.6))
    ax.set_xlim(3.4, 4.65)
    ax.set_xlabel("平均评分（1—5 分）")
    title(ax, "品类平均评分 vs 全平台均值", "带均值柱形图 · 复现 2.1.2；红柱低于均值，绿柱高于均值")
    save(fig, "fig02_mean_bar_category_score.png")


def fig03(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    mix = f.groupby([f["purchase"].dt.to_period("M"), "main_payment_type"])["order_id"].nunique().unstack(fill_value=0)
    mix.index = mix.index.astype(str)
    share = mix.div(mix.sum(axis=1), axis=0)
    order = [c for c in ["credit_card", "boleto", "voucher", "debit_card", "other"] if c in share.columns]
    share = share[order]
    labels = {"credit_card": "信用卡", "boleto": "Boleto 票据", "voucher": "代金券", "debit_card": "借记卡", "other": "其他"}
    fig, ax = plt.subplots(figsize=(10.4, 5.2), constrained_layout=True)
    bottom = np.zeros(len(share))
    for i, c in enumerate(order):
        ax.bar(share.index, share[c], bottom=bottom, label=labels.get(c, c), color=PALETTE[i], width=0.72, edgecolor="white", linewidth=0.6)
        bottom += share[c].values
    ax.set_ylim(0, 1)
    ax.set_ylabel("订单占比")
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xticks(range(len(share.index)))
    ax.set_xticklabels([m[2:7].replace("-", "/") for m in share.index], rotation=45, ha="right", fontsize=8)
    ax.legend(ncol=1, loc="center left", bbox_to_anchor=(1.01, 0.5), frameon=False, fontsize=8.6)
    title(ax, "支付方式结构：信用卡主导，Boleto 仍有近两成", "层叠柱形图 · 复现 2.1.5；按订单数占比，2017-01—2018-08")
    save(fig, "fig03_stacked_payment_mix.png")


def fig04(d):
    st = d["state"].copy()
    st = st[st["orders"] >= 500].sort_values("aov", ascending=False).head(10)
    fig, ax = plt.subplots(figsize=(9.4, 5.2), constrained_layout=True)
    x = np.arange(len(st))
    colors = [CORAL if s in ["BA", "RJ", "ES"] else TEAL for s in st["customer_state"]]
    bars = ax.bar(x, st["aov"], color=colors, width=0.62, alpha=0.9)
    for b, v, n in zip(bars, st["aov"], st["orders"]):
        ax.text(b.get_x() + b.get_width() / 2, v + 4, f"R$ {v:.0f}\n(n={n:,})", ha="center", va="bottom", fontsize=8.5, color=SLATE)
    ax.set_xticks(x)
    ax.set_xticklabels(st["customer_state"])
    ax.set_ylabel("客单价（R$）")
    ax.set_ylim(0, st["aov"].max() * 1.28)
    ax.axhline(d["clean"]["aov"], color=NAVY, ls="--", lw=1.2, label=f"全平台均值 R$ {d['clean']['aov']:.0f}")
    ax.legend(frameon=False, loc="upper right")
    title(ax, "各州客单价：高客单州并不等于高营收", "标注柱形图 · 复现 2.1.4；仅展示订单量 ≥500 的州")
    save(fig, "fig04_labeled_bar_aov_state.png")


def fig05(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    g = f.groupby([f["purchase"].dt.year, "customer_state"])["order_id"].nunique().unstack(fill_value=0).T
    g["total"] = g.sum(axis=1)
    g = g.sort_values("total", ascending=False).head(10)
    g = g.sort_values(2018)
    fig, ax = plt.subplots(figsize=(9.6, 5.4), constrained_layout=True)
    y = np.arange(len(g))
    ax.barh(y, -g[2017], color="#9FB3C8", height=0.62, label="2017 年 1—8 月")
    ax.barh(y, g[2018], color=TEAL, height=0.62, label="2018 年 1—8 月")
    for yi, a, b in zip(y, g[2017], g[2018]):
        ax.text(-a - 200, yi, f"{a:,}", ha="right", va="center", fontsize=8.5, color=SLATE)
        ax.text(b + 200, yi, f"{b:,}", ha="left", va="center", fontsize=8.5, color=SLATE)
    ax.set_yticks(y)
    ax.set_yticklabels(g.index)
    ax.axvline(0, color=NAVY, lw=1)
    ax.set_xlabel("订单量（单）")
    ax.set_xlim(-52000, 52000)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, p: f"{abs(v)/1000:.0f}k"))
    ax.legend(ncol=2, loc="lower right", frameon=False)
    title(ax, "蝴蝶图：2017 vs 2018 同期订单量", "蝴蝶图 · 复现 2.1.6；同一口径 1—8 月，排除黑五与年末扰动")
    save(fig, "fig05_butterfly_state_yoy.png")


def fig06(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    g = f.groupby([f["purchase"].dt.year, "customer_state"])["gmv"].sum().unstack(fill_value=0).T
    g["total"] = g.sum(axis=1)
    g = g.sort_values("total", ascending=False).head(10).sort_values("total")
    g["share"] = g["total"] / f["gmv"].sum()
    g["yoy"] = g[2018] / g[2017] - 1
    fig, ax = plt.subplots(figsize=(9.8, 5.3), constrained_layout=True)
    norm = mcolors.TwoSlopeNorm(vmin=-0.15, vcenter=0, vmax=0.35)
    colors = plt.get_cmap("RdYlGn")(norm(g["yoy"].values))
    bars = ax.barh(g.index, g["share"], color=colors, height=0.62)
    for b, s, yoy in zip(bars, g["share"], g["yoy"]):
        ax.text(s + 0.006, b.get_y() + b.get_height() / 2, f"{s:.1%}  (同比 {yoy:+.1%})", va="center", fontsize=8.8, color=SLATE)
    ax.set_xlim(0, g["share"].max() * 1.35)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlabel("GMV 占全国比重")
    title(ax, "各州营收占比与同比：SP 一家独大，多数州双位数增长", "数值百分比 · 复现 2.1.8；颜色表示 2018 同期同比，红为负、绿为正")
    save(fig, "fig06_percent_bar_state_share.png")


def fig07(d):
    m = d["monthly"].copy()
    m["date"] = pd.to_datetime(m["purchase_month"] + "-01")
    x = np.arange(len(m))
    y = m["gmv"].values / 1e6
    fig, ax = plt.subplots(figsize=(10.6, 5.3), constrained_layout=True)
    ax.plot(x, y, color=NAVY, lw=1.8, marker="o", ms=3.2, label="月度 GMV", zorder=3)
    ma = m["gmv"].rolling(3, min_periods=2).mean().values / 1e6
    ax.plot(x, ma, color=CORAL, lw=2.2, ls="--", label="3 月移动平均", zorder=4)
    # 平滑曲线仅用于视觉引导，不改变原始点
    if len(x) > 6:
        xs = np.linspace(x.min(), x.max(), 300)
        ys = make_interp_spline(x, y, k=3)(xs)
        ax.plot(xs, ys, color=TEAL, lw=1.3, alpha=0.8, label="平滑趋势（样条）", zorder=2)
    peak = int(np.argmax(y))
    ax.scatter([x[peak]], [y[peak]], s=90, color=GOLD, edgecolor="white", zorder=5)
    ax.annotate(f"2017-11 黑五\nR$ {y[peak]:.2f}M", (x[peak], y[peak]), xytext=(x[peak] - 4.2, y[peak] + 0.12),
                fontsize=9, color=NAVY, arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    ax.set_xticks(x[::2])
    ax.set_xticklabels(m["purchase_month"].iloc[::2], rotation=30, ha="right", fontsize=8.5)
    ax.set_ylabel("GMV（百万 R$）")
    ax.set_ylim(0, y.max() * 1.25)
    ax.legend(frameon=False, loc="upper left")
    title(ax, "月度 GMV：增长之后进入平台期，黑五形成单月尖峰", "平滑折线图 · 复现 2.2.1；2017-01—2018-08，仅 delivered 订单")
    save(fig, "fig07_smooth_line_gmv.png")


def fig08(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    g = f.groupby([f["purchase"].dt.year, f["purchase"].dt.month])["order_id"].nunique().unstack(0)
    fig, ax = plt.subplots(figsize=(10.2, 5.2), constrained_layout=True)
    months = np.arange(1, 9)
    ax.plot(months, g.loc[months, 2017], color="#9FB3C8", lw=2.4, marker="o", ms=5, label="2017")
    ax.plot(months, g.loc[months, 2018], color=CORAL, lw=2.4, marker="o", ms=5, label="2018")
    ax.fill_between(months, g.loc[months, 2017], g.loc[months, 2018], color=CORAL, alpha=0.12)
    for mth in months:
        ax.annotate(f"{g.loc[mth, 2018]/g.loc[mth, 2017]-1:+.0%}", (mth, g.loc[mth, 2018]), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=7.8, color=CORAL)
    ax.set_xticks(months)
    ax.set_xticklabels([f"{m}月" for m in months])
    ax.set_ylabel("订单量（单）")
    ax.set_ylim(0, max(g.loc[months, 2018].max(), g.loc[months, 2017].max()) * 1.18)
    ax.legend(frameon=False, loc="lower right")
    title(ax, "同期对比：2018 年 1—8 月订单量全面高于 2017", "对比折线图 · 复现 2.2.3；标注为 2018 年同比增速")
    save(fig, "fig08_compare_line_orders.png")


def fig09(d):
    late = d["clean"]["late_rate"]
    fig, ax = plt.subplots(figsize=(6.6, 5.6), constrained_layout=True)
    sizes = [1 - late, late]
    colors = [TEAL, CORAL]
    wedges, _ = ax.pie(sizes, colors=colors, startangle=90, counterclock=False, wedgeprops=dict(width=0.34, edgecolor="white", linewidth=3))
    ax.text(0, 0.08, f"{(1-late):.1%}", ha="center", va="center", fontsize=30, fontweight="bold", color=NAVY)
    ax.text(0, -0.18, "准时交付率", ha="center", va="center", fontsize=12, color=SLATE)
    ax.text(0, -1.28, f"延迟 {late:.1%}  ·  {d['clean']['delivered_orders']-int(round(d['clean']['delivered_orders']*late)):,} 单准时",
            ha="center", fontsize=9.5, color=SLATE)
    ax.set_aspect("equal")
    title(ax, "整体准时交付率 91.9%", "单值圆环图 · 复现 2.3.1；以预计送达日期为判定基准")
    save(fig, "fig09_donut_ontime.png")


def fig10(d):
    score = d["clean"]["avg_review"]
    fig, ax = plt.subplots(figsize=(7.4, 5.2), constrained_layout=True)
    ax.set_xlim(-1.15, 1.15)
    ax.set_ylim(-0.15, 1.15)
    ax.axis("off")
    # 彩色区间：0—3 红、3—4 金、4—5 绿
    for lo, hi, c in [(0, 3, CORAL), (3, 4, GOLD), (4, 5, TEAL)]:
        t = np.linspace(np.pi * (1 - lo / 5), np.pi * (1 - hi / 5), 120)
        ax.plot(1.04 * np.cos(t), 1.04 * np.sin(t), color=c, lw=7, solid_capstyle="butt", alpha=0.9, zorder=2)
    # 半圆刻度
    for i, s in enumerate(np.linspace(0, 5, 6)):
        theta = np.pi * (1 - s / 5)
        ax.plot([0, 1.02 * np.cos(theta)], [0, 1.02 * np.sin(theta)], color=GRID, lw=1)
        ax.text(1.14 * np.cos(theta), 1.14 * np.sin(theta), f"{s:.0f}", ha="center", va="center", fontsize=9, color=SLATE)
    theta = np.pi * (1 - score / 5)
    ax.plot([0, 0.92 * np.cos(theta)], [0, 0.92 * np.sin(theta)], color=CORAL, lw=4, solid_capstyle="round", zorder=5)
    ax.add_patch(Circle((0, 0), 0.055, color=NAVY, zorder=6))
    ax.text(0, 0.30, f"{score:.2f}", ha="center", va="center", fontsize=34, fontweight="bold", color=NAVY)
    ax.text(0, 0.16, "平均评分 / 5", ha="center", va="center", fontsize=11, color=SLATE)
    ax.text(0, -0.08, "好评率（4—5 星）78.9%  ·  低分率（1—2 星）12.8%", ha="center", fontsize=9, color=SLATE)
    title(ax, "平均评分 4.16，体验呈 J 型分布", "仪表盘图 · 复现 2.3.9；半圆刻度 0—5 分")
    save(fig, "fig10_gauge_score.png")


def fig11(d):
    m = d["monthly"].copy()
    x = np.arange(len(m))
    fig, ax = plt.subplots(figsize=(10.8, 5.3), constrained_layout=True)
    colors = [NAVY if s < "2018-01" else TEAL for s in m["purchase_month"]]
    ax.bar(x, m["orders"], color=colors, width=0.68, alpha=0.9, label="订单量")
    ax.set_ylabel("订单量（单）")
    ax.set_xticks(x[::2])
    ax.set_xticklabels(m["purchase_month"].iloc[::2], rotation=30, ha="right", fontsize=8.5)
    ax2 = ax.twinx()
    ax2.plot(x, m["aov"], color=CORAL, lw=2.2, marker="o", ms=3.5, label="客单价")
    ax2.set_ylabel("客单价（R$）", color=CORAL)
    ax2.set_ylim(145, 176)
    ax2.tick_params(axis="y", colors=CORAL)
    ax2.spines["right"].set_visible(True)
    ax2.grid(False)
    h1, l1 = ax.get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False)
    title(ax, "订单量逐月抬升，客单价在 R$ 150—180 区间波动", "柱形折线图 · 复现 2.4.1；深色为 2017，青色为 2018")
    save(fig, "fig11_bar_line_orders_aov.png")


def fig12(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    g = f.groupby([f["purchase"].dt.year, "main_category"])["gmv"].sum().unstack(0).fillna(0)
    g["total"] = g.sum(axis=1)
    top = g.sort_values("total", ascending=False).head(10).index
    g = g.loc[top].copy()
    g["rank17"] = g[2017].rank(ascending=False, method="min")
    g["rank18"] = g[2018].rank(ascending=False, method="min")
    g = g.sort_values("rank18")
    fig, ax = plt.subplots(figsize=(9.8, 5.8), constrained_layout=True)
    for cat in g.index:
        r17, r18 = g.loc[cat, "rank17"], g.loc[cat, "rank18"]
        color = TEAL if r18 < r17 else (CORAL if r18 > r17 else MUTED)
        ax.plot([0, 1], [r17, r18], color=color, lw=2, alpha=0.85)
        ax.scatter([0, 1], [r17, r18], color=color, s=45, zorder=4)
        ax.text(-0.03, r17, f"{cn_cat(cat)}  {int(r17)}", ha="right", va="center", fontsize=8.2, color=SLATE)
        ax.text(1.03, r18, f"{int(r18)}  {cn_cat(cat)}", ha="left", va="center", fontsize=8.2, color=SLATE)
    ax.set_xlim(-0.55, 1.55)
    ax.set_ylim(10.6, 0.4)
    ax.set_xticks([0, 1])
    ax.set_xticklabels(["2017 年 1—8 月", "2018 年 1—8 月"], fontsize=11)
    ax.set_yticks([])
    ax.grid(False)
    ax.spines["left"].set_visible(False)
    ax.spines["bottom"].set_visible(False)
    title(ax, "品类营收排名迁移：美妆个护稳居第一，家居/汽车上升", "滑珠图 · 复现 2.4.7；线色绿=排名上升、红=下降")
    save(fig, "fig12_slope_category_rank.png")


# ---------------------------------------------------------------------------
# 业务模型图 13—20
# ---------------------------------------------------------------------------
def fig13(d):
    u = d["user"].copy()
    sample = []
    for seg in SEG_ORDER:
        part = u[u["segment"] == seg]
        n = min(len(part), 5000 if seg in ["Potential Loyalist", "Hibernating", "New", "Lost"] else 1200)
        sample.append(part.sample(n=n, random_state=42))
    s = pd.concat(sample)
    fig, ax = plt.subplots(figsize=(10.0, 6.2), constrained_layout=True)
    for seg in SEG_ORDER:
        part = s[s["segment"] == seg]
        ax.scatter(part["recency"], part["monetary"], s=np.clip(part["frequency"] * 5, 6, 45),
                   color=SEG_COLORS[seg], alpha=0.38, linewidths=0, label=seg, rasterized=True)
    ax.set_yscale("log")
    ax.set_xlabel("Recency：距末次购买天数（越左越活跃）")
    ax.set_ylabel("Monetary：累计支付金额（R$，对数轴）")
    ax.axvline(u["recency"].median(), color=NAVY, ls="--", lw=1.2)
    ax.axhline(u["monetary"].median(), color=NAVY, ls="--", lw=1.2)
    ax.text(u["recency"].median() + 6, ax.get_ylim()[1] * 0.55, f"R 中位数 {u['recency'].median():.0f} 天", fontsize=8.5, color=NAVY)
    ax.text(8, u["monetary"].median() * 1.12, f"M 中位数 R$ {u['monetary'].median():.0f}", fontsize=8.5, color=NAVY)
    # 只标注四类主力群体的中心，避免图例过密
    for seg in ["Potential Loyalist", "Hibernating", "New", "Lost", "Champions", "At Risk"]:
        part = u[u["segment"] == seg]
        if len(part) == 0:
            continue
        cx, cy = part["recency"].median(), part["monetary"].median()
        ax.scatter([cx], [cy], s=220, marker="X", color=SEG_COLORS[seg], edgecolor="white", linewidth=1.5, zorder=8)
        ax.annotate(seg, (cx, cy), xytext=(8, 8), textcoords="offset points", fontsize=8, color=SEG_COLORS[seg], fontweight="bold")
    ax.legend(ncol=2, loc="lower left", frameon=True, framealpha=0.9, fontsize=8.2, markerscale=1.4)
    title(ax, "RFM 用户分布：高价值一次客构成营收主体", "RFM 散点图 · 点大小=F，X 标记为该层 R/M 中位数；为可读性分层抽样")
    save(fig, "fig13_rfm_scatter.png")


def fig14(d):
    s = d["seg"].copy().set_index("segment").loc[SEG_ORDER]
    s = s.sort_values("gmv_share")
    fig, ax = plt.subplots(figsize=(9.8, 5.6), constrained_layout=True)
    y = np.arange(len(s))
    h = 0.36
    ax.barh(y + h / 2, s["user_share"], height=h, color="#9FB3C8", label="用户占比")
    ax.barh(y - h / 2, s["gmv_share"], height=h, color=TEAL, label="GMV 占比")
    for yi, us, gs in zip(y, s["user_share"], s["gmv_share"]):
        ax.text(us + 0.006, yi + h / 2, f"{us:.1%}", va="center", fontsize=7.8, color=SLATE)
        ax.text(gs + 0.006, yi - h / 2, f"{gs:.1%}", va="center", fontsize=7.8, color=TEAL)
    ax.set_yticks(y)
    ax.set_yticklabels([SEG_CN[x].replace("\n", " · ") for x in s.index], fontsize=8.5)
    ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.set_xlim(0, 0.45)
    ax.set_xlabel("占比")
    ax.legend(ncol=2, loc="lower right", frameon=False)
    title(ax, "RFM 八分层：用户占比与营收占比严重错位", "业务模型图 · 分层阈值：R/M 中位数、F=1/2/≥3；按 GMV 占比排序")
    save(fig, "fig14_rfm_share.png")


def fig15(d):
    m = d["cohort"].copy()
    m.index = [str(i) for i in m.index]
    data = (m * 100).astype(float).iloc[:, 1:]  # M0 恒为 100%，去掉后色阶才有分辨力
    fig, ax = plt.subplots(figsize=(9.4, 6.2), constrained_layout=True)
    sns.heatmap(data, annot=True, fmt=".1f", cmap="Blues", mask=data.isna(), linewidths=1.2, linecolor="white",
                vmin=0, vmax=1.0, cbar_kws={"label": "留存率（%）", "shrink": 0.8}, ax=ax,
                annot_kws={"fontsize": 8})
    ax.set_xlabel("首购后第 N 个月（M0=100%，未展示）")
    ax.set_ylabel("首购 cohort（月）")
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=8)
    ax.set_xticklabels([f"M{i}" for i in range(1, data.shape[1] + 1)], fontsize=9)
    title(ax, "同期群留存：首购后第 1 个月仅 0.47% 回访", "同期群热力图 · 2017-01—2018-02 共 14 个 cohort；空白为观察窗口不足")
    save(fig, "fig15_cohort_heatmap.png")


def fig16(d):
    hist = d["sarima_hist"].copy()
    bt = d["sarima_bt"].copy()
    fc = d["sarima_fc"].copy()
    ev = d["sarima_ev"].copy()
    for df in [hist, bt, fc, ev]:
        df["date"] = pd.to_datetime(df["month"] + "-01")
    fig, ax = plt.subplots(figsize=(11.2, 5.8), constrained_layout=True)
    ax.plot(hist["date"], hist["gmv"] / 1e6, color=NAVY, lw=1.8, label="历史 GMV", zorder=3)
    ax.scatter(bt["date"], bt["actual"] / 1e6, color=CORAL, s=42, zorder=6, label="测试集实际值")
    ax.plot(bt["date"], bt["pred"] / 1e6, color=TEAL, lw=2.2, ls="--", marker="o", ms=4, label="回测预测", zorder=5)
    ax.fill_between(bt["date"], bt["lower95"] / 1e6, bt["upper95"] / 1e6, color=TEAL, alpha=0.14, label="95% 置信区间")
    ax.plot(fc["date"], fc["forecast"] / 1e6, color=SLATE, lw=2.0, ls=":", marker="s", ms=4, label="基准预测", zorder=5)
    ax.fill_between(fc["date"], fc["lower95"] / 1e6, fc["upper95"] / 1e6, color=SLATE, alpha=0.10)
    ax.plot(ev["date"], ev["forecast"] / 1e6, color=GOLD, lw=1.8, ls="-.", label="黑五情景", zorder=6)
    ax.scatter(ev.loc[ev["month"] == "2018-11", "date"], ev.loc[ev["month"] == "2018-11", "forecast"] / 1e6,
               color=GOLD, s=170, marker="*", edgecolor=NAVY, linewidth=0.8, zorder=7)
    ax.errorbar(ev.loc[ev["month"] == "2018-11", "date"], ev.loc[ev["month"] == "2018-11", "forecast"] / 1e6,
                yerr=[(ev.loc[ev["month"] == "2018-11", "forecast"] - ev.loc[ev["month"] == "2018-11", "lower95"]).values / 1e6,
                      (ev.loc[ev["month"] == "2018-11", "upper95"] - ev.loc[ev["month"] == "2018-11", "forecast"]).values / 1e6],
                fmt="none", ecolor=GOLD, elinewidth=1.5, capsize=3, zorder=6)
    ax.axvline(pd.Timestamp("2018-08-01"), color=MUTED, ls="--", lw=1)
    ax.text(pd.Timestamp("2018-08-05"), 0.35, "预测起点", fontsize=8.5, color=MUTED)
    ax.set_ylabel("月度 GMV（百万 R$）")
    ax.set_ylim(0, max(hist["gmv"].max(), bt["upper95"].max()) / 1e6 * 1.18)
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
    plt.setp(ax.get_xticklabels(), rotation=30, ha="right", fontsize=8)
    ax.legend(ncol=3, loc="upper left", frameon=False, fontsize=8.2)
    s = d["metrics"]["sarima"]
    rm = next(x for x in s["rolling_candidates"] if x["model"] == s["model_name"])["mean_mape"]
    ax.text(0.99, 0.96, f"回测 MAPE {s['mape']:.2f}%  ·  RMSE R$ {s['rmse']/1e3:,.0f}k\n滚动 MAPE {rm:.2f}% vs 基线 {s['rolling_naive_mape']:.2f}%",
            transform=ax.transAxes, ha="right", va="top", fontsize=8.5, color=SLATE,
            bbox=dict(boxstyle="round,pad=0.45", fc="#F5F7FA", ec=GRID))
    title(ax, "GMV 预测：基准模型 + 黑五情景", "SARIMAX(1,1,0) · 95% 置信区间；黑五虚拟变量在 11 月取 1，仅作情景参考")
    save(fig, "fig16_sarima_forecast.png")


def fig17(d):
    c = d["cat"].head(20).copy()
    c["label"] = c["category"].map(cn_cat)
    fig, ax = plt.subplots(figsize=(10.8, 5.8), constrained_layout=True)
    colors = {"A": TEAL, "B": GOLD, "C": "#B0BEC5"}
    bars = ax.bar(range(len(c)), c["revenue"] / 1e6, color=[colors[x] for x in c["abc"]], width=0.68)
    ax.set_xticks(range(len(c)))
    ax.set_xticklabels(c["label"], rotation=38, ha="right", fontsize=8)
    ax.set_ylabel("商品成交额（百万 R$）")
    ax2 = ax.twinx()
    ax2.plot(range(len(c)), c["cum_share"], color=NAVY, lw=2, marker="o", ms=3.5)
    ax2.axhline(0.8, color=CORAL, ls="--", lw=1.2)
    ax2.text(len(c) - 0.5, 0.815, "80% 累计线", ha="right", fontsize=8.5, color=CORAL)
    ax2.set_ylim(0, 1.02)
    ax2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax2.set_ylabel("累计占比")
    ax2.grid(False)
    ax2.spines["right"].set_visible(True)
    ax.set_ylim(0, c["revenue"].max() / 1e6 * 1.12)
    ax.text(0.01, 0.95, "A 类 18 个品类贡献 81.3% 营收", transform=ax.transAxes, fontsize=9, color=TEAL, fontweight="bold")
    title(ax, "品类帕累托：A 类 18 个品类贡献八成营收", "帕累托/ABC 分类图 · 商品成交额（price，不含运费），Top 20 展示")
    save(fig, "fig17_pareto_category.png")


def fig18(d):
    f = d["funnel"].copy()
    labels = ["下单", "支付批准", "承运交接", "签收完成", "收到评价", "五星好评"]
    counts = f["orders"].astype(int).tolist()
    maxc = max(counts)
    fig, ax = plt.subplots(figsize=(9.8, 6.0), constrained_layout=True)
    ax.set_xlim(-1.1, 1.1)
    ax.set_ylim(-0.6, len(counts) - 0.4)
    ax.axis("off")
    for i, (lab, c) in enumerate(zip(labels, counts)):
        half = c / maxc * 0.55
        y0, y1 = len(counts) - 1 - i - 0.36, len(counts) - 1 - i + 0.36
        color = [NAVY, "#155E75", TEAL, "#2A9D8F", GOLD, CORAL][i]
        ax.fill_betweenx([y0, y1], [-half, -half], [half, half], color=color, alpha=0.9)
        ax.text(0, (y0 + y1) / 2, f"{c:,}", ha="center", va="center", color="white", fontsize=13, fontweight="bold")
        ax.text(-0.72, (y0 + y1) / 2, lab, ha="right", va="center", fontsize=11, color=NAVY)
        if i > 0:
            conv = c / counts[i - 1]
            ax.text(0.72, (y0 + y1) / 2, f"{conv:.1%}", ha="left", va="center", fontsize=9, color=SLATE)
    ax.text(0.72, len(counts) - 0.1, "环节转化率", ha="left", fontsize=9, color=MUTED)
    title(ax, "订单履约漏斗：签收不是瓶颈，好评才是", "漏斗转化图 · 全量订单；最后两环节以 delivered 订单为分母")
    save(fig, "fig18_funnel.png")


def fig19(d):
    sel = d["km_sel"]
    km = d["km"]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.0, 4.9), constrained_layout=True, gridspec_kw={"width_ratios": [1.15, 1]})
    ax1.plot(sel["k"], sel["silhouette"], color=TEAL, marker="o", lw=2)
    best = sel.loc[sel["silhouette"].idxmax()]
    ax1.scatter([best["k"]], [best["silhouette"]], s=150, color=CORAL, zorder=5)
    ax1.annotate(f"k={int(best['k'])}\n轮廓系数 {best['silhouette']:.3f}", (best["k"], best["silhouette"]),
                 xytext=(best["k"] + 0.4, best["silhouette"] - 0.08), fontsize=9, color=CORAL,
                 arrowprops=dict(arrowstyle="-", color=CORAL, lw=0.8))
    ax1.set_xlabel("聚类数 k")
    ax1.set_ylabel("轮廓系数")
    ax1.set_xticks(sel["k"])
    title(ax1, "K-Means：k=2 统计最优", "轮廓系数越高越好；k=2 对应“复购/非复购”")
    prof = km.sort_values("cluster")
    x = np.arange(len(prof))
    ax2.bar(x - 0.17, prof["user_share"], width=0.34, color="#9FB3C8", label="用户占比")
    ax2.bar(x + 0.17, prof["gmv_share"], width=0.34, color=TEAL, label="GMV 占比")
    for xi, us, gs, fq in zip(x, prof["user_share"], prof["gmv_share"], prof["avg_frequency"]):
        ax2.text(xi - 0.17, us / 2, f"{us:.1%}", ha="center", va="center", fontsize=8.2, color="#334E68", fontweight="bold")
        ax2.text(xi + 0.17, gs / 2, f"{gs:.1%}", ha="center", va="center", fontsize=8.2, color="white", fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"簇 {int(c)}\n均频次 {f:.2f}" for c, f in zip(prof["cluster"], prof["avg_frequency"])])
    ax2.set_ylim(0, 1.1)
    ax2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    title(ax2, "两簇画像：97.0% vs 3.0%", "浅色=用户占比，深色=GMV 占比；复购簇以 3.0% 用户贡献 5.6% GMV")
    save(fig, "fig19_kmeans_silhouette.png")


def fig20(d):
    f = d["fact"].copy()
    f["is_late"] = f["is_late"].astype(bool)
    f = f[f["review_score"].notna()]
    f["score_int"] = f["review_score"].round().astype(int)
    score = f.groupby(["is_late", "score_int"]).size().unstack(fill_value=0)
    score = score.reindex(columns=[1, 2, 3, 4, 5], fill_value=0)
    score = score.div(score.sum(axis=1), axis=0)
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.2, 4.9), constrained_layout=True, gridspec_kw={"width_ratios": [1.5, 1]})
    x = np.arange(1, 6)
    w = 0.36
    ax1.bar(x - w / 2, score.loc[False], width=w, color=TEAL, label="准时")
    ax1.bar(x + w / 2, score.loc[True], width=w, color=CORAL, label="延迟")
    ax1.set_xticks(x)
    ax1.set_xticklabels([f"{i} 星" for i in x])
    ax1.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax1.set_ylabel("订单占比")
    ax1.legend(frameon=False)
    title(ax1, "延迟订单的评分分布明显左移", "按是否延迟分组的评分分布")
    late = d["clean"]["late_stats"]
    vals = {x["is_late"]: x["low_score_rate"] for x in late}
    ax2.bar(["准时", "延迟"], [vals["准时"], vals["延迟"]], color=[TEAL, CORAL], width=0.55)
    for i, v in enumerate([vals["准时"], vals["延迟"]]):
        ax2.text(i, v + 0.02, f"{v:.1%}", ha="center", fontsize=13, fontweight="bold", color=NAVY)
    ax2.set_ylim(0, 0.65)
    ax2.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax2.set_ylabel("1—2 星低分率")
    title(ax2, "低分率相差 5.8 倍", "52.8% vs 9.1%")
    save(fig, "fig20_late_review.png")


# ---------------------------------------------------------------------------
# 大屏预览 21
# ---------------------------------------------------------------------------
def fig21(d):
    f = d["fact"]
    f = f[(f["purchase"] >= "2017-01-01") & (f["purchase"] < "2018-09-01")]
    m = d["monthly"].copy()
    m["date"] = pd.to_datetime(m["purchase_month"] + "-01")
    seg = d["seg"].set_index("segment").loc[SEG_ORDER]
    state = d["state"].head(8).iloc[::-1]
    pay = f["main_payment_type"].value_counts(normalize=True)
    pay_labels = {"credit_card": "信用卡", "boleto": "Boleto", "voucher": "代金券", "debit_card": "借记卡", "other": "其他"}

    fig = plt.figure(figsize=(16, 9), facecolor="#0B1220")
    gs = fig.add_gridspec(4, 12, left=0.035, right=0.975, top=0.90, bottom=0.05, hspace=0.55, wspace=0.55)

    fig.text(0.035, 0.955, "Olist 电商用户价值与留存分析大屏", fontsize=22, color="white", fontweight="bold")
    fig.text(0.035, 0.925, "2017.01—2018.08  ·  Brazilian E-Commerce Public Dataset  ·  全 Python 生成", fontsize=9.5, color="#8FA3B8")
    fig.text(0.975, 0.958, "● 交互版：streamlit run scripts/05_dashboard.py", fontsize=9, color="#5EEAD4", ha="right")

    yoy = f[f["purchase"].dt.year == 2018]["gmv"].sum() / f[f["purchase"].dt.year == 2017]["gmv"].sum() - 1
    kpis = [
        ("GMV", f"R$ {d['clean']['gmv_total']/1e6:.2f}M", f"2018 同期 {yoy:+.1%}"),
        ("订单量", f"{d['clean']['delivered_orders']:,}", "delivered only"),
        ("客单价", f"R$ {d['clean']['aov']:.1f}", "中位数 R$ 105.3"),
        ("复购率", f"{d['clean']['repeat_rate']:.1%}", "F≥2 用户"),
        ("准时交付", f"{1-d['clean']['late_rate']:.1%}", "延迟率 8.1%"),
    ]
    for i, (lab, val, sub) in enumerate(kpis):
        ax = fig.add_subplot(gs[0, i * 2 + 1:i * 2 + 3])
        ax.set_facecolor("#111C2E")
        ax.set_xticks([]); ax.set_yticks([])
        for s in ax.spines.values():
            s.set_color("#1F2A3A")
        ax.text(0.06, 0.72, lab, fontsize=9, color="#8FA3B8", transform=ax.transAxes)
        ax.text(0.06, 0.34, val, fontsize=19, color="white", fontweight="bold", transform=ax.transAxes)
        ax.text(0.06, 0.10, sub, fontsize=7.5, color="#5EEAD4", transform=ax.transAxes)

    # 趋势
    ax = fig.add_subplot(gs[1:3, 0:8])
    ax.set_facecolor("#0B1220")
    ax.plot(m["date"], m["gmv"] / 1e6, color="#5EEAD4", lw=2.2)
    ax.fill_between(m["date"], 0, m["gmv"] / 1e6, color="#5EEAD4", alpha=0.10)
    ax.set_title("月度 GMV 趋势（百万 R$）", loc="left", color="white", fontsize=11, pad=8)
    ax.tick_params(colors="#8FA3B8", labelsize=8)
    ax.grid(color="#1F2A3A", lw=0.7)
    for s in ax.spines.values():
        s.set_color("#1F2A3A")
    ax.xaxis.set_major_locator(mdates.MonthLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%y-%m"))

    # RFM
    ax = fig.add_subplot(gs[1, 8:12])
    ax.set_facecolor("#0B1220")
    vals = seg["gmv_share"].values
    colors = [SEG_COLORS[s] for s in seg.index]
    wedges, _ = ax.pie(vals, colors=colors, startangle=90, counterclock=False, wedgeprops=dict(width=0.38, edgecolor="#0B1220", linewidth=1.5))
    ax.text(0, 0.02, "75.3%", ha="center", va="center", color="white", fontsize=13, fontweight="bold")
    ax.set_title("RFM 分层 GMV 结构（高价值一次客 75.3%）", loc="left", color="white", fontsize=9.5, pad=4)

    # 州
    ax = fig.add_subplot(gs[2, 8:12])
    ax.set_facecolor("#0B1220")
    ax.barh(state["customer_state"], state["orders"] / 1000, color="#F4A261", height=0.62)
    ax.set_title("重点州订单量（千单）", loc="left", color="white", fontsize=10, pad=4)
    ax.tick_params(colors="#8FA3B8", labelsize=7)
    ax.grid(axis="x", color="#1F2A3A", lw=0.6)
    for s in ax.spines.values():
        s.set_color("#1F2A3A")

    # 支付
    ax = fig.add_subplot(gs[3, 0:4])
    ax.set_facecolor("#0B1220")
    pv = [pay.get(k, 0) for k in ["credit_card", "boleto", "voucher", "debit_card", "other"]]
    pl = [pay_labels[k] for k in ["credit_card", "boleto", "voucher", "debit_card", "other"]]
    ax.bar(pl, pv, color=["#5EEAD4", "#F4A261", "#E9C46A", "#B56576", "#8FA3B8"], width=0.6)
    ax.set_title("支付方式订单占比", loc="left", color="white", fontsize=10, pad=4)
    ax.tick_params(colors="#8FA3B8", labelsize=7)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.grid(axis="y", color="#1F2A3A", lw=0.6)
    for s in ax.spines.values():
        s.set_color("#1F2A3A")

    # 明细表
    ax = fig.add_subplot(gs[3, 4:12])
    ax.set_facecolor("#0B1220")
    ax.axis("off")
    ax.set_title("最新订单明细（筛选后）", loc="left", color="white", fontsize=10, pad=6)
    cols = ["order_id", "purchase_month", "customer_state", "main_category", "gmv", "review_score"]
    table = f.sort_values("purchase", ascending=False)[cols].head(6).copy()
    table["order_id"] = table["order_id"].str[:8] + "…"
    table["main_category"] = table["main_category"].fillna("未知").map(cn_cat).str[:8]
    table["gmv"] = table["gmv"].map(lambda x: f"R$ {x:,.0f}")
    table["review_score"] = table["review_score"].map(lambda x: "—" if pd.isna(x) else f"{x:.0f}")
    cell = ax.table(cellText=table.values, colLabels=["订单号", "月份", "州", "品类", "GMV", "评分"],
                    loc="center", cellLoc="left", colLoc="left", bbox=[0, 0.05, 1, 0.82])
    cell.auto_set_font_size(False)
    cell.set_fontsize(7.2)
    for (r, c), cellobj in cell.get_celld().items():
        cellobj.set_facecolor("#111C2E" if r % 2 else "#0B1220")
        cellobj.set_edgecolor("#1F2A3A")
        cellobj.set_text_props(color="white" if r else "#8FA3B8")

    fig.text(0.035, 0.012, "筛选器：时间 2017.01—2018.08 ｜ 州 Top 8 ｜ 品类 全部 ｜ RFM 分层 全部", fontsize=8, color="#8FA3B8")
    fig.text(0.975, 0.012, "静态布局预览 · 数据与 Streamlit 应用同源", fontsize=8, color="#5EEAA4", ha="right")
    fig.savefig(FIG / "fig21_dashboard.png", dpi=200, facecolor=fig.get_facecolor(), bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)
    print("saved fig21_dashboard.png")


def main():
    style()
    d = load()
    fig01(d); fig02(d); fig03(d); fig04(d); fig05(d); fig06(d)
    fig07(d); fig08(d); fig09(d); fig10(d); fig11(d); fig12(d)
    fig13(d); fig14(d); fig15(d); fig16(d); fig17(d); fig18(d); fig19(d); fig20(d)
    fig21(d)


if __name__ == "__main__":
    main()
