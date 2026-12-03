# -*- coding: utf-8 -*-
"""第3章 实验2：动态跑道图（组合框选月份 + 多重环形）。

Excel 原理：'2 动态跑道图' 用组合框选择月份（G17/I3），I4:I9 用
VLOOKUP(部门,源数据,MATCH(月份,表头)) 取该月各部门人数；J4:J9 是“占位”
= SUM(I4:I9)*0.5 - I_i，使每个部门成为一个同心圆环：真实值 + 占位各占半环，
形成仪表“跑道”效果。切换月份时 6 个圆环同步变化。

Python 迁移：
  * render(month) 复现 VLOOKUP+MATCH；
  * 每个部门用两段 Wedge（真实值弧 + 占位弧）画成同心半环跑道。
"""
import sys
from pathlib import Path

import numpy as np
from matplotlib.patches import Wedge

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import race_source

vs.setup()
OUT = HERE / "outputs"
SRC = race_source()
MONTHS = list(SRC.columns)


def render(month):
    vals = SRC[month].values.astype(float)          # I4:I9
    total = vals.sum()
    place = total * 0.5 - vals                      # J4:J9 占位 = 总和*0.5 - 自身
    fig = vs.new_fig(8.6, 6.0)
    vs.add_titles(fig, f"{month}各部门人数动态跑道图",
                  "组合框切换月份 —— 每个部门一个同心半环（真实值弧 + 占位弧）",
                  "*注：数据源 '2 动态跑道图'!B4:F9；占位列 J = SUM(I4:I9)*0.5 - 本部门值")
    ax = fig.add_axes([0.10, 0.07, 0.58, 0.78])
    ax.set_xlim(-1.05, 1.05); ax.set_ylim(-1.05, 1.05)
    ax.set_aspect("equal"); ax.axis("off")
    ax.set_facecolor(vs.BG)
    n = len(vals)
    for i, (v, p) in enumerate(zip(vals, place)):
        r_out = 1.0 - i * 0.135
        r_in = r_out - 0.105
        frac = v / (v + p) if (v + p) > 0 else 0
        # 真实值弧（顺时针自顶部起），占位弧补齐半环
        span = 360 * frac
        c = vs.color(i)
        ax.add_patch(Wedge((0, 0), r_out, 90 - span, 90, width=r_out - r_in,
                           facecolor=c, edgecolor=vs.BG, lw=0.8))
        ax.add_patch(Wedge((0, 0), r_out, -90, 90 - span, width=r_out - r_in,
                           facecolor=vs.PANEL, edgecolor=vs.BG, lw=0.8))
        ax.text(-1.02, r_out - 0.05, f"{SRC.index[i]}  {int(v)}人",
                ha="left", va="center", color=c, fontsize=9)
    ax.plot(0, 0, "o", color=vs.FG, ms=5)
    ax.text(0, 0.06, f"{month}", ha="center", color=vs.FG, fontsize=11, fontweight="bold")
    ax.text(0, -0.12, f"总{int(total)}人", ha="center", color=vs.FG_DIM, fontsize=8)
    return fig


def main():
    frames = []
    for m in MONTHS:
        f = render(m)
        frames.append(f)
    vs.save(frames[0], OUT, "ch03_02_动态跑道图_1月")
    vs.save_gif(frames, str(OUT / "ch03_02_动态跑道图_动态切换.gif"), duration=850)
    print("第3章实验2完成")


if __name__ == "__main__":
    main()
