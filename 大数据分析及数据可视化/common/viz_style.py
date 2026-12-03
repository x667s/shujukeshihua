# -*- coding: utf-8 -*-
"""《Excel数据可视化——从图表到数据大屏》第3、4章专用绘图样式模块。

延续第二章 30 例的深色「大屏」风格（#1A1E43 背景 + 白字 + 微软雅黑），
并补充本专题所需的工具：

* 统一的画布 / 标题 / 坐标轴 / 图例修饰；
* 环形图、渐变、数值标签等常用绘制助手；
* 将多帧 matplotlib 图形合成为 GIF，用于在静态环境里还原 Excel 控件
  （数值调节钮 / 组合框 / 复选框 / 切片器 / VBA）驱动的「动态图表」效果。

所有脚本 from common import viz_style 后调用 viz_style.setup() 即可。
"""
import io
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
from matplotlib.patches import Wedge
import numpy as np

# ---------- 主题常量（还原原书深色大屏风格） ----------
BG      = "#1A1E43"   # 图表背景（深藏蓝）
PANEL   = "#232A5C"   # 面板底色（略亮）
FG      = "#FFFFFF"   # 主文字
FG_DIM  = "#D9D9D9"   # 次文字
GRID    = "#3A4378"   # 网格线
ACCENT  = "#00E5FF"   # 强调色（青）

# 深色背景上协调的一组分类配色（蓝→青→绿→黄→橙→粉→紫）
PALETTE = [
    "#4E79FF", "#00C2FF", "#00D6A3", "#F2C14E",
    "#FF8A5B", "#FF6B9A", "#A98BFF", "#5AD6E8",
    "#7CD992", "#FFD166", "#EF7D7D", "#B39DDB",
]


def setup():
    """设置中文字体与统一 rcParams；可重复调用。"""
    plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "SimSun"]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = 120
    plt.rcParams["savefig.dpi"] = 140
    plt.rcParams["text.color"] = FG
    plt.rcParams["axes.labelcolor"] = FG_DIM
    plt.rcParams["xtick.color"] = FG_DIM
    plt.rcParams["ytick.color"] = FG_DIM


def color(i):
    """按索引返回配色（自动循环）。"""
    return PALETTE[i % len(PALETTE)]


def new_fig(w=8.0, h=5.4):
    fig = plt.figure(figsize=(w, h), dpi=140)
    fig.patch.set_facecolor(BG)
    return fig


def dashboard_fig(w=16.0, h=9.0):
    """16:9 大屏画布。"""
    fig = plt.figure(figsize=(w, h), dpi=140)
    fig.patch.set_facecolor(BG)
    return fig


def add_titles(fig, title=None, subtitle=None, footnote=None):
    """还原原书图表的 一级标题 / 二级说明 / 脚注 文本框布局。"""
    if title:
        fig.text(0.04, 0.955, title, color=FG, fontsize=16, fontweight="bold", va="top")
    if subtitle:
        fig.text(0.04, 0.905, subtitle, color=FG_DIM, fontsize=10.5, va="top")
    if footnote:
        fig.text(0.045, 0.022, footnote, color=FG_DIM, fontsize=8, va="bottom")


def panel(ax, face=PANEL, border=False):
    """给子图设置面板底色；默认隐藏全部边框。"""
    ax.set_facecolor(face)
    for s in ax.spines.values():
        s.set_visible(border)
        if border:
            s.set_color(GRID)
    ax.tick_params(colors=FG_DIM, labelsize=9, length=0)


def style_axes(ax, ygrid=True, xgrid=False):
    panel(ax)
    ax.set_axisbelow(True)
    if ygrid:
        ax.grid(axis="y", color=FG, alpha=0.13, ls=(0, (4, 3)), lw=0.8)
    if xgrid:
        ax.grid(axis="x", color=FG, alpha=0.13, ls=(0, (4, 3)), lw=0.8)


def add_axes(fig, rect=(0.10, 0.14, 0.86, 0.70)):
    ax = fig.add_axes(rect)
    panel(ax, face=BG)
    return ax


def value_labels(ax, xs, ys, texts, color=FG, fs=9, dy=None, **kw):
    span = ax.get_ylim()[1] - ax.get_ylim()[0] if ax.get_ylim()[1] > ax.get_ylim()[0] else 1
    off = dy if dy is not None else span * 0.02
    for x, y, t in zip(xs, ys, texts):
        ax.text(x, y + off, t, ha="center", va="bottom", color=color, fontsize=fs, **kw)


def donut(ax, values, labels=None, colors=None, donut_ratio=0.58,
          startangle=90, show_pct=True, pct_distance=0.78, text_color=FG,
          wedgeprops=None, **pie_kw):
    """绘制环形图并返回 (wedges, texts)。values 可以含用于占位的 0 值。"""
    values = np.asarray(values, float)
    if colors is None:
        colors = [color(i) for i in range(len(values))]
    if wedgeprops is None:
        wedgeprops = dict(width=1 - donut_ratio, edgecolor=BG, linewidth=1.5)
    kw = dict(startangle=startangle, colors=colors, wedgeprops=wedgeprops,
              counterclock=False)
    kw.update(pie_kw)
    wedges, texts = ax.pie(values, labels=None, **kw)
    total = values.sum()
    if show_pct and total > 0:
        autotexts = []
        for w, v in zip(wedges, values):
            if v <= 0:
                autotexts.append(None)
                continue
            ang = np.deg2rad((w.theta1 + w.theta2) / 2)
            s = f"{v / total:.0%}" if v / total >= 0.001 else ""
            t = ax.text(pct_distance * np.cos(ang), pct_distance * np.sin(ang),
                        s, ha="center", va="center", color=text_color, fontsize=8.5)
            autotexts.append(t)
        return wedges, autotexts
    return wedges, texts


def legend(ax, labels, colors=None, ncol=1, loc="best", fontsize=9, **kw):
    from matplotlib.patches import Patch
    if colors is None:
        colors = [color(i) for i in range(len(labels))]
    handles = [Patch(facecolor=c) for c in colors]
    leg = ax.legend(handles, labels, ncol=ncol, loc=loc, fontsize=fontsize,
                    frameon=False, labelcolor=FG, **kw)
    for t in leg.get_texts():
        t.set_color(FG_DIM)
    return leg


def grad_bars(ax, xs, ys, width, c_bottom, c_top, zorder=3):
    """垂直渐变柱。"""
    cmap = mcolors.LinearSegmentedColormap.from_list("g", [c_bottom, c_top])
    grad = np.linspace(0, 1, 256).reshape(-1, 1)
    top = max(ys) if len(ys) else 1
    for x, y in zip(xs, ys):
        if y <= 0:
            continue
        ax.imshow(grad, extent=[x - width / 2, x + width / 2, 0, y], origin="lower",
                  aspect="auto", cmap=cmap, vmin=0, vmax=1, zorder=zorder)
    ax.update_datalim([[min(xs) - 1, 0], [max(xs) + 1, top * 1.15]])
    ax.autoscale_view()


def _fig_to_image(fig):
    """把 matplotlib 图形转换为 PIL.Image。

    统一走「保存为内存 PNG → PIL 读取」的路径，兼容 Agg 及任意 canvas 实现，
    避免依赖 canvas.tostring_rgb / buffer_rgba 等随版本变化的接口。
    """
    from PIL import Image
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=BG)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def save_gif(figs, outpath, duration=750, loop=0):
    """将多帧图形合成为 GIF，用于展示控件驱动的动态切换过程。

    参数
    ----
    figs : list of matplotlib.figure.Figure
    outpath : 输出 gif 的完整路径（含 .gif）
    duration : 每帧停留毫秒数
    """
    from PIL import Image
    imgs = [_fig_to_image(f) for f in figs]
    for f in figs:
        plt.close(f)
    os.makedirs(os.path.dirname(outpath), exist_ok=True)
    imgs[0].save(outpath, save_all=True, append_images=imgs[1:],
                 duration=duration, loop=loop, optimize=False)
    print("  [GIF] 已保存:", outpath)
    return outpath


def save(fig, outdir, name):
    os.makedirs(outdir, exist_ok=True)
    path = os.path.join(outdir, name + ".png")
    fig.savefig(path, facecolor=BG, bbox_inches="tight")
    plt.close(fig)
    print("  [图表] 已保存:", name + ".png")
    return path
