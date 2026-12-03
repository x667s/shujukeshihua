# -*- coding: utf-8 -*-
"""第3章 实验6：VBA 动态玉玦图（VBA 改控件单元格 → 多重半环）。

Excel 原理：'6 VBA动态玉玦图' 用 VBA 修改 H3（近7天/近30天），B11:F11 用
VLOOKUP 取该周期数据，B12:F12 是占位 = 50% - 本值。每个来源是一个半环（玉玦）：
真实值弧 + 占位弧各占 50% 区域，4 个来源同心堆叠成玉玦图。VBA 定时切换周期，
图表动态变化。

Python 迁移：
  * render(period) 复现 VLOOKUP 与占位逻辑；
  * 用 Wedge 画同心半环（真实值弧用主题色，占位弧用深色），
    合成 GIF 模拟 VBA 定时切换。
"""
import sys
from pathlib import Path

from matplotlib.patches import Wedge

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import jade_source

vs.setup()
OUT = HERE / "outputs"
SRC = jade_source()
PERIODS = list(SRC.index)


def render(period):
    vals = SRC.loc[period].values.astype(float)
    cats = list(SRC.columns)
    fig = vs.new_fig(8.4, 6.0)
    vs.add_titles(fig, f"{period}用户来源 · 动态玉玦图",
                  "VBA 定时切换周期 —— 每个来源一个同心半环（玉玦），占位=50%-本值",
                  "*注：数据源 '6 VBA动态玉玦图'!B4:F5；控件 H3 由 VBA 修改")
    ax = fig.add_axes([0.10, 0.07, 0.58, 0.78])
    ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05)
    ax.set_aspect("equal"); ax.axis("off"); ax.set_facecolor(vs.BG)
    for i, v in enumerate(vals):
        r_out = 1.0 - i * 0.17
        r_in = r_out - 0.13
        span = 180 * (v / 0.5) if v <= 0.5 else 180
        ax.add_patch(Wedge((0, 0), r_out, 90 - span, 90, width=r_out - r_in,
                           facecolor=vs.color(i), edgecolor=vs.BG, lw=0.8))
        ax.add_patch(Wedge((0, 0), r_out, -90, 90 - span, width=r_out - r_in,
                           facecolor=vs.PANEL, edgecolor=vs.BG, lw=0.8))
        ax.text(-1.02, r_out - 0.06, f"{cats[i]}  {v:.0%}",
                ha="left", va="center", color=vs.color(i), fontsize=9)
    ax.text(0, -0.05, period, ha="center", color=vs.FG, fontsize=12, fontweight="bold")
    for i, v in enumerate(vals):
        fig.text(0.76, 0.70 - i * 0.09, f"● {cats[i]}  {v:.0%}",
                 color=vs.color(i), fontsize=10)
    return fig


def main():
    frames = [render(p) for p in PERIODS]
    vs.save(frames[0], OUT, "ch03_06_VBA动态玉玦图_近7天")
    vs.save(frames[1], OUT, "ch03_06_VBA动态玉玦图_近30天")
    vs.save_gif(frames, str(OUT / "ch03_06_VBA动态玉玦图_自动切换.gif"), duration=900)
    print("第3章实验6完成")


if __name__ == "__main__":
    main()
