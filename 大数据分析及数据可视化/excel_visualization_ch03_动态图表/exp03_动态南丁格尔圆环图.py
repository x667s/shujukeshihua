# -*- coding: utf-8 -*-
"""第3章 实验3：动态南丁格尔圆环图（控件选周期 + 多层圆环玫瑰）。

Excel 原理：'3 动态南丁格尔圆环图' 用控件 I3(1/2) 选择“近7天/近30天”，
B13:G13 用 HLOOKUP(类别, 源数据区域, I3+1) 取出对应周期 5 个来源的占比；
图表叠加 6 个相同的数据系列、逐层缩小圆环并设无填充，形成南丁格尔玫瑰/圆环。

Python 迁移：
  * render(period) 复现 HLOOKUP；
  * 用 6 层同心环形rose（极坐标柱形）还原逐层递减的玫瑰圆环效果。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import nightingale_source

vs.setup()
OUT = HERE / "outputs"
SRC = nightingale_source()
PERIODS = list(SRC.index)


def render(period):
    vals = SRC.loc[period].values.astype(float)   # HLOOKUP 结果行（占比）
    cats = list(SRC.columns)
    fig = vs.new_fig(8.4, 6.0)
    vs.add_titles(fig, f"{period}用户来源占比 · 动态南丁格尔圆环图",
                  "控件切换周期 —— 6 层同心圆环逐层递减（玫瑰图效果）",
                  "*注：数据源 '3 动态南丁格尔圆环图'!B4:G5；控件 I3=1/2")
    ax = fig.add_axes([0.10, 0.12, 0.62, 0.78], projection="polar")
    ax.set_facecolor(vs.BG)
    ax.set_theta_direction(-1)
    ax.set_theta_offset(np.pi / 2)
    n = len(vals)
    width = 2 * np.pi / n
    theta = np.arange(n) * width
    # 6 层：从外到内半径递减，透明度渐变，模拟圆环堆叠
    layers = 6
    for L in range(layers):
        r_base = 0.30 + L * 0.11
        scale = 1.0 - L * 0.055
        ax.bar(theta, vals * scale + 0.04, width=width * 0.96, bottom=r_base,
               color=[vs.color(i) for i in range(n)], alpha=0.80 - L * 0.07,
               edgecolor=vs.BG, linewidth=0.6)
    ax.set_ylim(0, 1.15)
    ax.set_xticks(theta)
    ax.set_xticklabels(cats, fontsize=9.5, color=vs.FG_DIM)
    ax.set_yticks([])
    ax.grid(color=vs.GRID, alpha=0.25)
    ax.set_title(f"控件 I3 = {PERIODS.index(period)+1}  →  {period}",
                 color=vs.ACCENT, fontsize=10, pad=14)
    # 右侧占比图例
    for i, (c, v) in enumerate(zip(cats, vals)):
        fig.text(0.76, 0.72 - i * 0.085, f"● {c}  {v:.0%}",
                 color=vs.color(i), fontsize=10, ha="left")
    return fig


def main():
    frames = [render(p) for p in PERIODS]
    vs.save(frames[0], OUT, "ch03_03_动态南丁格尔圆环图_近7天")
    vs.save(frames[1], OUT, "ch03_03_动态南丁格尔圆环图_近30天")
    vs.save_gif(frames, str(OUT / "ch03_03_动态南丁格尔圆环图_动态切换.gif"), duration=900)
    print("第3章实验3完成")


if __name__ == "__main__":
    main()
