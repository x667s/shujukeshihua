# -*- coding: utf-8 -*-
"""第3章 实验1：动态柱形图（数值调节钮控件）。

Excel 原理：'1 动态柱形图' 用数值调节钮改变 J3（1~6），B13=B4:B9 的 INDEX
取值得到“当前月份”，C13:H13 用 VLOOKUP(月份, 源数据, COLUMNS()) 取出该月在
6 个区域的销量，柱形图随之切换。默认 J3=5（5月）。

Python 迁移：
  * viz_data.bar_source() 读取源数据；
  * render(k) 复现 INDEX/VLOOKUP 逻辑，取第 k 个月的数据并绘制；
  * 依次渲染 k=1..6 合成 GIF，模拟拖动调节钮时的动态切换。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import bar_source, bar_control, REGIONS, MONTHS

vs.setup()
OUT = HERE / "outputs"
SRC = bar_source()


def render(k):
    """复现 INDEX(...,J3) + VLOOKUP：返回第 k 月各区域销量并绘图。"""
    month = MONTHS[k - 1]
    values = SRC.loc[month].values.astype(float)   # VLOOKUP 结果行
    fig = vs.new_fig(8.6, 5.4)
    vs.add_titles(fig, f"{month}各区域销量动态柱形图",
                  "拖动数值调节钮切换月份 —— 柱形图实时联动（Excel J3 控件 → Python render(k)）",
                  "*注：数据源 '1 动态柱形图'!B4:H9；控件单元格 J3 取值 1~6")
    ax = vs.add_axes(fig, rect=(0.09, 0.15, 0.86, 0.68))
    xs = np.arange(len(REGIONS))
    cols = [vs.color(i) for i in range(len(REGIONS))]
    vs.grad_bars(ax, xs, values, 0.62, "#0E2A6B", cols[0])
    # 用各分类色绘制柱体（渐变打底 + 半透明覆盖）
    for x, v, c in zip(xs, values, cols):
        ax.bar(x, v, width=0.62, color=c, alpha=0.92, zorder=4)
    ax.set_xticks(xs); ax.set_xticklabels(REGIONS, fontsize=10)
    ax.set_ylim(0, max(values) * 1.18)
    vs.style_axes(ax)
    vs.value_labels(ax, xs, values, [f"{int(v)}" for v in values], fs=9)
    ax.text(0.99, 1.02, f"控件值 J3 = {k}  →  {month}", transform=ax.transAxes,
            ha="right", color=vs.ACCENT, fontsize=10)
    return fig


def main():
    default = bar_control()
    print(f"Excel 默认控件值 J3 = {default}（{MONTHS[default-1]}）")
    vs.save(render(default), OUT, "ch03_01_动态柱形图_默认")
    frames = [render(k) for k in range(1, 7)]
    vs.save_gif(frames, str(OUT / "ch03_01_动态柱形图_动态切换.gif"), duration=850)
    print("第3章实验1完成")


if __name__ == "__main__":
    main()
