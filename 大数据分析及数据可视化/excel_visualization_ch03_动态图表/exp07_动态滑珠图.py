# -*- coding: utf-8 -*-
"""第3章 实验7：动态滑珠图（双控件：选项 + 组合框，滑珠/哑铃图）。

Excel 原理：'7 动态滑珠图' 有两个控件：J2 选项输入(1/2)、K3 组合框输入(1~6)。
B15:C20 用 IF($K$2=1,按“区域”查, 按“月份”查) 决定 X 轴字段；D15:D20 是完成率，
E15=1-D 未完成率，F 列(1,3,5,7,9,11)是辅助 Y 坐标。图表用堆叠条+散点做出
“滑珠/哑铃”：横条显示完成率，圆点定位，随组合框切换月份而滑动。

Python 迁移：
  * render(kind, idx) 复现 IF 双分支：
      kind='region'(K2=1)：固定月份 idx，展示 6 区域完成率；
      kind='month'(K2=2)：固定区域 idx，展示 6 月份完成率。
  * 用水平条 + 散点圆点还原滑珠图；合成 GIF 模拟拖动组合框。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import bead_source

vs.setup()
OUT = HERE / "outputs"
SRC = bead_source()


def render(kind, idx):
    if kind == "region":
        month = SRC.columns[idx]
        labels = list(SRC.index)
        vals = SRC[month].values.astype(float)
        title = f"{month}各区域目标完成率 · 动态滑珠图"
    else:
        region = SRC.index[idx]
        labels = list(SRC.columns)
        vals = SRC.loc[region].values.astype(float)
        title = f"{region}各月目标完成率 · 动态滑珠图"
    fig = vs.new_fig(8.6, 5.4)
    vs.add_titles(fig, title,
                  "双控件：选项(区域/月份) + 组合框(序号) —— 滑珠随切换在轴上滑动",
                  "*注：数据源 '7 动态滑珠图'!B3:H8；D列=完成率, E列=1-D, F列=辅助Y坐标")
    ax = vs.add_axes(fig, rect=(0.12, 0.14, 0.80, 0.68))
    ys = np.arange(len(labels))[::-1]
    ax.barh(ys, vals, height=0.34, color=vs.color(0), alpha=0.55, zorder=3)
    ax.barh(ys, np.ones(len(ys)), height=0.34, color=vs.PANEL, alpha=0.35, zorder=2)
    ax.scatter(vals, ys, s=110, color=vs.color(4), edgecolor=vs.FG, lw=0.8, zorder=5)
    for y, v in zip(ys, vals):
        ax.text(v + 0.02, y, f"{v:.1%}", va="center", color=vs.FG, fontsize=9)
    ax.set_yticks(ys); ax.set_yticklabels(labels, fontsize=10)
    ax.set_xlim(0, 1.05)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    vs.style_axes(ax, ygrid=False, xgrid=True)
    return fig


def main():
    vs.save(render("region", 0), OUT, "ch03_07_动态滑珠图_1月各区域")
    frames = [render("region", i) for i in range(len(SRC.columns))]
    frames += [render("month", i) for i in range(len(SRC.index))]
    vs.save_gif(frames, str(OUT / "ch03_07_动态滑珠图_动态切换.gif"), duration=800)
    print("第3章实验7完成")


if __name__ == "__main__":
    main()
