# -*- coding: utf-8 -*-
"""第3章 实验5：透视表 + 切片器联动（部门切片 → 各学历平均月收入）。

Excel 原理：'5 人力资源明细' 是 1470 行明细；'5 透视表切片器' 用“部门”切片器
筛选明细，透视表按“学历”求月收入平均值。缓存结果对应切片器=市场拓展：
本科6138 / 博士7187 / 高中5854 / 硕士6739 / 专科6908，总计6446.495。

Python 迁移：
  * render(dept) 用 pandas 先按部门筛选（模拟切片器），再 groupby('学历').mean()
    （模拟透视表的“平均值项”），柱形图联动；dept=None 表示“全部”。
  * 依次渲染全部 + 6 个部门合成 GIF，模拟点击切片器。
"""
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import hr_detail, hr_pivot_target

vs.setup()
OUT = HERE / "outputs"
HR = hr_detail()
DEPTS = sorted(HR["部门"].dropna().unique())
ORDER = ["高中", "专科", "本科", "硕士", "博士"]


def pivot(dept=None):
    """模拟透视表：按部门切片后，各学历平均月收入。"""
    sub = HR if dept is None else HR[HR["部门"] == dept]
    g = sub.groupby("学历")["月收入"].mean()
    g = g.reindex([o for o in ORDER if o in g.index])
    return g, sub["月收入"].mean()


def render(dept=None):
    g, overall = pivot(dept)
    label = dept or "全部部门"
    fig = vs.new_fig(8.6, 5.4)
    vs.add_titles(fig, f"{label} · 各学历平均月收入",
                  "点击部门切片器 —— 透视表与柱形图联动重算（Excel 切片器 → pandas groupby）",
                  "*注：数据源 '5 人力资源明细'（1470 行）；平均值项 = 月收入")
    ax = vs.add_axes(fig, rect=(0.10, 0.14, 0.86, 0.68))
    xs = np.arange(len(g))
    vals = g.values.astype(float)
    bars = ax.bar(xs, vals, width=0.6, color=[vs.color(i) for i in range(len(g))], zorder=3)
    ax.set_xticks(xs); ax.set_xticklabels(g.index, fontsize=10)
    ax.set_ylim(0, max(vals) * 1.20)
    vs.style_axes(ax)
    vs.value_labels(ax, xs, vals, [f"{v:.0f}" for v in vals], fs=9)
    ax.axhline(overall, color=vs.ACCENT, ls="--", lw=1.2, alpha=0.8)
    ax.text(0.98, 0.92, f"总体平均 {overall:.1f}", transform=ax.transAxes,
            ha="right", color=vs.ACCENT, fontsize=9)
    return fig


def main():
    target = hr_pivot_target()
    g, overall = pivot("市场拓展")
    print("核对 Excel 缓存（切片器=市场拓展）：")
    for k, v in target.items():
        got = overall if k == "总计" else g.get(k, float("nan"))
        print(f"   {k}: Excel={v:.3f}  Python={got:.3f}  差={abs(got-v):.4f}")
    vs.save(render("市场拓展"), OUT, "ch03_05_切片器透视表_市场拓展")
    seq = [None] + DEPTS
    frames = [render(d) for d in seq]
    vs.save_gif(frames, str(OUT / "ch03_05_切片器联动_动态切换.gif"), duration=850)
    print("第3章实验5完成")


if __name__ == "__main__":
    main()
