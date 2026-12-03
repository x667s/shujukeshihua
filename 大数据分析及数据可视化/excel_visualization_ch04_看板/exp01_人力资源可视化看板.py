# -*- coding: utf-8 -*-
"""第4章 实验1：人力资源可视化看板（6 图表 + 总人数卡片图）。

Excel 原看板：'第四章 人力资源可视化看板.xlsx' 的“202203人员基础信息”工作表上，
悬浮 6 个图表对象 + 若干“卡片图”文本框：
  年龄(圆环)、婚姻状况(圆环)、性别(圆环)、学历(柱形)、部门(柱形)、入转调(柱形)，
  数据全部来自 J10:N29 辅助区的 COUNTIFS 公式，卡片显示“总人数：1470”。

Python 迁移：
  * viz_data.hr_metrics() 用 pandas value_counts 复现全部 COUNTIFS；
  * 用 16:9 大屏画布 + GridSpec 搭建看板版式，还原原书深色大屏风格；
  * 逐项与 Excel 缓存值核对，输出核对结果与指标 CSV。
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
from viz_data import hr_metrics, HR_EXPECT, AGE_ORDER, EDU_ORDER, DEPT_ORDER

vs.setup()
OUT = HERE / "outputs"
M = hr_metrics()


def check():
    print("核对 Excel 缓存值：")
    ok = True
    for key, exp in HR_EXPECT.items():
        if isinstance(exp, dict):
            got = M[key].to_dict()
            for k, v in exp.items():
                if int(got.get(k, -1)) != v:
                    ok = False
                    print(f"   [差异] {key}/{k}: Excel={v} Python={got.get(k)}")
            print(f"   {key}: 全部一致 ({len(exp)} 项)")
        else:
            same = M[key] == exp
            ok &= same
            print(f"   {key}: Excel={exp} Python={M[key]} {'一致' if same else '差异'}")
    return ok


def donut_panel(fig, gs_pos, title, series, colors):
    ax = fig.add_subplot(gs_pos)
    ax.set_facecolor(vs.PANEL)
    ax.set_title(title, color=vs.FG, fontsize=11, fontweight="bold", pad=6)
    vals = series.values.astype(float)
    vs.donut(ax, vals, colors=colors, donut_ratio=0.62, pct_distance=0.75)
    ax.set_axis_off()
    vs.legend(ax, list(series.index), colors=colors, loc="center left",
              bbox_to_anchor=(0.98, 0.5), fontsize=8.5)
    return ax


def bar_panel(fig, gs_pos, title, series, colors, horizontal=False):
    ax = fig.add_subplot(gs_pos)
    ax.set_facecolor(vs.PANEL)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_title(title, color=vs.FG, fontsize=11, fontweight="bold", pad=6)
    labels = list(series.index); vals = series.values.astype(float)
    if horizontal:
        y = np.arange(len(labels))[::-1]
        ax.barh(y, vals, color=colors, height=0.6, zorder=3)
        ax.set_yticks(y); ax.set_yticklabels(labels, fontsize=9)
        ax.set_xlim(0, max(vals) * 1.18)
        ax.grid(axis="x", color=vs.GRID, alpha=0.3, ls="--")
        for yy, v in zip(y, vals):
            ax.text(v + max(vals) * 0.01, yy, str(int(v)), va="center", color=vs.FG, fontsize=8.5)
    else:
        x = np.arange(len(labels))
        ax.bar(x, vals, color=colors, width=0.6, zorder=3)
        ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=8.5, rotation=20, ha="right")
        ax.set_ylim(0, max(vals) * 1.18)
        ax.grid(axis="y", color=vs.GRID, alpha=0.3, ls="--")
        for xx, v in zip(x, vals):
            ax.text(xx, v + max(vals) * 0.01, str(int(v)), ha="center", color=vs.FG, fontsize=8.5)
    ax.tick_params(colors=vs.FG_DIM, labelsize=9, length=0)
    return ax


def main():
    check()
    fig = vs.dashboard_fig(16, 9)
    fig.text(0.5, 0.955, "人力资源数据可视化看板", ha="center", color=vs.FG,
             fontsize=22, fontweight="bold")
    fig.text(0.5, 0.915, "2022年03月 · 人员结构多维分析（数据：1470 名员工）",
             ha="center", color=vs.FG_DIM, fontsize=11)

    # 顶部 KPI 卡片
    kpis = [("总人数", M["总人数"]), ("男 / 女", f'{M["性别"]["男"]} / {M["性别"]["女"]}'),
            ("本月入职", int(M["入转调"]["入职"])), ("部门数", len(M["部门"]))]
    for i, (k, v) in enumerate(kpis):
        x = 0.045 + i * 0.235
        fig.add_artist(plt.Rectangle((x, 0.80), 0.21, 0.085, transform=fig.transFigure,
                                     facecolor=vs.PANEL, edgecolor=vs.color(i), lw=1.5))
        fig.text(x + 0.105, 0.855, str(v), ha="center", color=vs.color(i),
                 fontsize=18, fontweight="bold")
        fig.text(x + 0.105, 0.815, k, ha="center", color=vs.FG_DIM, fontsize=9)

    gs = GridSpec(2, 3, left=0.045, right=0.975, top=0.775, bottom=0.06,
                  wspace=0.42, hspace=0.42, figure=fig)
    donut_panel(fig, gs[0, 0], "年龄结构", M["年龄"], [vs.color(i) for i in range(5)])
    donut_panel(fig, gs[0, 1], "婚姻状况", M["婚姻状况"], [vs.color(i) for i in range(3)])
    donut_panel(fig, gs[0, 2], "性别比例", M["性别"], [vs.color(0), vs.color(5)])
    bar_panel(fig, gs[1, 0], "学历分布", M["学历"], [vs.color(i) for i in range(5)])
    bar_panel(fig, gs[1, 1], "部门人数", M["部门"], [vs.color(i) for i in range(6)], horizontal=True)
    bar_panel(fig, gs[1, 2], "本月入转调", M["入转调"], [vs.color(i) for i in range(3)])

    fig.text(0.975, 0.02, "*数据源：第四章 人力资源可视化看板.xlsx / 202203人员基础信息",
             ha="right", color=vs.FG_DIM, fontsize=8)
    vs.save(fig, OUT, "ch04_01_人力资源可视化看板")

    import pandas as pd
    rows = []
    for key in ["年龄", "性别", "学历", "婚姻状况", "部门", "入转调"]:
        for label, value in M[key].items():
            rows.append({"维度": key, "分类": label, "人数": int(value)})
    pd.DataFrame(rows).to_csv(OUT / "ch04_01_人力资源看板_指标.csv", index=False, encoding="utf-8-sig")
    print("第4章实验1完成")


if __name__ == "__main__":
    main()
