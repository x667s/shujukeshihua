# -*- coding: utf-8 -*-
"""第4章 实验2：销售数据大屏（11 图表 + 5 KPI，月份控件联动）。

Excel 原看板：'第四章 销售看板参考.xlsx' 的“数据大屏”工作表上，悬浮 11 个图表：
  ①-④ 成本4类别占比圆环(推广/其他/人工/产品)  ⑤ 快递公司销量  ⑥ 区域销量
  ⑦ 销量环比  ⑧ 各月销售额(万)面积图  ⑨ 产品类别销量圆环
  ⑩ 商品销售额Top3  ⑪ 利润额占销售额圆环
所有数据来自“统计数据”表围绕控件 D2（月份，默认 9月）的大量 SUMIFS/COUNTIFS/RANK。

Python 迁移：
  * viz_data.sale_metrics(sale, cost, month) 复现全部聚合；
  * render(month) 用 16:9 大屏 GridSpec 搭建同版式看板；
  * 默认渲染 9月并与 Excel 缓存核对；再渲染 1~12 月合成 GIF，模拟切换月份控件。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec
from common import viz_style as vs
from viz_data import (sale_detail, cost_detail, sale_metrics, MONTHS,
                      SALE_EXPECT_9)

vs.setup()
OUT = HERE / "outputs"
SALE = sale_detail()
COST = cost_detail()


def check(M):
    print(f"核对 Excel 缓存（控件月份 = {M['month']}）：")
    for k, exp in SALE_EXPECT_9.items():
        got = M[k]
        print(f"   {k}: Excel={exp:.5f}  Python={got:.5f}  差={abs(got-exp):.6f}")


def line_header(fig, M):
    fig.text(0.5, 0.965, "销售数据可视化大屏", ha="center", color=vs.FG,
             fontsize=23, fontweight="bold")
    fig.text(0.5, 0.932, f"2021年 {M['month']} · 销售额 / 成本 / 利润 / 区域 / 商品 多维洞察",
             ha="center", color=vs.FG_DIM, fontsize=11)
    kpis = [("销售额(万)", M["销售额"], vs.color(0)),
            ("成本(万)", M["成本"], vs.color(4)),
            ("利润额(万)", M["利润额"], vs.color(2)),
            ("利润率", M["利润率"], vs.color(3)),
            ("销量(单)", M["销量"], vs.color(1))]
    for i, (k, v, c) in enumerate(kpis):
        x = 0.035 + i * 0.19
        fig.add_artist(plt.Rectangle((x, 0.815), 0.175, 0.085, transform=fig.transFigure,
                                     facecolor=vs.PANEL, edgecolor=c, lw=1.5))
        txt = f"{v:.1%}" if k == "利润率" else (f"{v:.1f}" if isinstance(v, float) else str(v))
        fig.text(x + 0.0875, 0.869, txt, ha="center", color=c, fontsize=16, fontweight="bold")
        fig.text(x + 0.0875, 0.830, k, ha="center", color=vs.FG_DIM, fontsize=8.5)


def style_panel(ax, title):
    ax.set_facecolor(vs.PANEL)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, color=vs.FG, fontsize=10.5, fontweight="bold", pad=5)
    ax.tick_params(colors=vs.FG_DIM, labelsize=8.5, length=0)


def render(month):
    M = sale_metrics(SALE, COST, month)
    fig = vs.dashboard_fig(16, 9)
    line_header(fig, M)
    gs = GridSpec(2, 6, left=0.035, right=0.975, top=0.79, bottom=0.06,
                  wspace=0.55, hspace=0.5, figure=fig)

    # ①-④ 成本 4 类别占比圆环（占左上四个小格）
    cost_items = [("推广", vs.color(0)), ("其他", vs.color(1)),
                  ("人工", vs.color(3)), ("产品", vs.color(4))]
    shares = M["成本占比"]
    for i, (name, c) in enumerate(cost_items):
        ax = fig.add_subplot(gs[0, i])
        style_panel(ax, f"成本·{name}")
        ax.set_facecolor(vs.BG)
        ax.set_aspect("equal")
        v = float(shares.get(name, 0))
        ax.pie([v, 1 - v], colors=[c, vs.PANEL], startangle=90, counterclock=False,
               wedgeprops=dict(width=0.38, edgecolor=vs.BG))
        ax.text(0, 0, f"{v:.0%}", ha="center", va="center", color=vs.FG,
                fontsize=11, fontweight="bold")
        ax.set_axis_off()

    # ⑤ 快递公司销量
    ax = fig.add_subplot(gs[0, 4]); style_panel(ax, "快递公司销量")
    s = M["快递销量"]; x = np.arange(len(s))
    ax.bar(x, s.values, color=[vs.color(i) for i in range(len(s))], zorder=3)
    ax.set_xticks(x); ax.set_xticklabels(s.index, fontsize=8, rotation=20, ha="right")
    ax.set_ylim(0, max(s.values) * 1.15); ax.grid(axis="y", color=vs.GRID, alpha=0.3, ls="--")

    # ⑥ 区域销量
    ax = fig.add_subplot(gs[0, 5]); style_panel(ax, "区域销量")
    s = M["区域销量"]; x = np.arange(len(s))
    ax.bar(x, s.values, color=[vs.color(i) for i in range(len(s))], zorder=3)
    ax.set_xticks(x); ax.set_xticklabels(s.index, fontsize=8, rotation=20, ha="right")
    ax.set_ylim(0, max(s.values) * 1.15); ax.grid(axis="y", color=vs.GRID, alpha=0.3, ls="--")

    # ⑦ 销量环比
    ax = fig.add_subplot(gs[1, 0]); style_panel(ax, "销量环比")
    q = M["环比"]; labels = ["上月", "本月"]; vals = [q["上月"], q["本月"]]
    b = ax.bar(labels, vals, color=[vs.PANEL, vs.color(0)], edgecolor=[vs.GRID, vs.color(0)], zorder=3)
    ax.set_ylim(0, max(vals + [1]) * 1.2); ax.grid(axis="y", color=vs.GRID, alpha=0.3, ls="--")
    ax.text(0.5, 0.92, f"环比 {q['环比']:+.1%}", transform=ax.transAxes,
            ha="center", color=vs.color(2), fontsize=10)
    for r, v in zip(b, vals):
        ax.text(r.get_x() + r.get_width() / 2, v, str(int(v)), ha="center",
                va="bottom", color=vs.FG, fontsize=9)

    # ⑧ 各月销售额面积图
    ax = fig.add_subplot(gs[1, 1:3]); style_panel(ax, "各月销售额(万)")
    s = M["各月销售额"]; x = np.arange(len(s))
    ax.fill_between(x, s.values, color=vs.color(0), alpha=0.28)
    ax.plot(x, s.values, color=vs.color(0), lw=2, marker="o", ms=3)
    ax.set_xticks(x); ax.set_xticklabels([m.replace("月", "") for m in s.index], fontsize=8)
    ax.grid(axis="y", color=vs.GRID, alpha=0.3, ls="--")
    ax.axvline(MONTHS.index(month), color=vs.color(4), ls="--", lw=1.2, alpha=0.8)

    # ⑨ 产品类别销量圆环
    ax = fig.add_subplot(gs[1, 3]); style_panel(ax, "产品类别销量")
    s = M["类别销量"]
    vs.donut(ax, s.values.astype(float), colors=[vs.color(i) for i in range(len(s))],
             donut_ratio=0.55, pct_distance=0.78)
    ax.set_axis_off()
    vs.legend(ax, list(s.index), [vs.color(i) for i in range(len(s))],
              loc="lower center", fontsize=7.5, ncol=1)

    # ⑩ 商品销售额 Top3
    ax = fig.add_subplot(gs[1, 4]); style_panel(ax, "商品销售额Top3(万)")
    s = M["Top3商品"]
    y = np.arange(len(s))[::-1]
    ax.barh(y, s.values, color=[vs.color(i) for i in range(len(s))], height=0.55, zorder=3)
    ax.set_yticks(y); ax.set_yticklabels([t[:14] for t in s.index], fontsize=7.5)
    ax.set_xlim(0, max(s.values) * 1.25); ax.grid(axis="x", color=vs.GRID, alpha=0.3, ls="--")
    for yy, v in zip(y, s.values):
        ax.text(v, yy, f"{v:.1f}", va="center", color=vs.FG, fontsize=8)

    # ⑪ 利润额占销售额圆环
    ax = fig.add_subplot(gs[1, 5]); style_panel(ax, "利润额占销售额")
    r = M["利润率"]
    ax.pie([r, 1 - r], colors=[vs.color(2), vs.PANEL], startangle=90, counterclock=False,
           wedgeprops=dict(width=0.38, edgecolor=vs.BG))
    ax.text(0, 0, f"{r:.1%}", ha="center", va="center", color=vs.FG,
            fontsize=12, fontweight="bold")
    ax.set_aspect("equal"); ax.set_axis_off()

    fig.text(0.975, 0.02, "*数据源：第四章 销售看板参考.xlsx / 销售明细 + 成本明细",
             ha="right", color=vs.FG_DIM, fontsize=8)
    return fig


def main():
    check(sale_metrics(SALE, COST, "9月"))
    vs.save(render("9月"), OUT, "ch04_02_销售数据大屏_9月")
    frames = [render(m) for m in MONTHS]
    vs.save_gif(frames, str(OUT / "ch04_02_销售数据大屏_月份切换.gif"), duration=900)
    print("第4章实验2完成")


if __name__ == "__main__":
    main()
