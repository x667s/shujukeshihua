# -*- coding: utf-8 -*-
"""第3章 实验4：动态组合图（复选框控制系列显示 / 隐藏）。

Excel 原理：'4 动态组合图' 的 C13/D13/E13 是 3 个复选框，C18:F20 用
IF($C$13, C4, -100) 等公式：勾选时显示真实值，取消时把数据压到图外的 -100
（利润率 -2），从而“动态显示/隐藏”系列。图表是 柱形(销售额,利润)+折线(利润率)
的组合图，利润率走次坐标轴。

Python 迁移：
  * render(flags) 复现 IF 逻辑（未勾选系列直接不绘制，而非压到图外）；
  * 柱形用主坐标轴，利润率折线用次坐标轴，还原组合图。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))

from common import viz_style as vs
from viz_data import combo_source

vs.setup()
OUT = HERE / "outputs"
SRC = combo_source()
CATS = list(SRC.index)


def render(flags, label=""):
    """flags: dict(sales=bool, profit=bool, rate=bool)。"""
    fig = vs.new_fig(8.6, 5.6)
    vs.add_titles(fig, "2022年化妆品销售情况 · 动态组合图",
                  "复选框控制系列显示：勾选=真实值，取消=IF 压到图外隐藏（此处直接不绘制）",
                  "*注：数据源 '4 动态组合图'!B3:F6；复选框 C13/D13/E13")
    ax = vs.add_axes(fig, rect=(0.10, 0.15, 0.78, 0.66))
    xs = range(len(CATS))
    width = 0.36
    shown = []
    if flags["sales"]:
        b1 = ax.bar([x - width / 2 for x in xs], SRC["销售额"], width,
                    color=vs.color(0), label="销售额", zorder=3)
        shown.append(b1)
    if flags["profit"]:
        b2 = ax.bar([x + width / 2 for x in xs], SRC["利润"], width,
                    color=vs.color(1), label="利润", zorder=3)
        shown.append(b2)
    ax.set_xticks(list(xs)); ax.set_xticklabels(CATS, fontsize=10)
    ax.set_ylim(0, 3200)
    vs.style_axes(ax)
    ax2 = ax.twinx()
    if flags["rate"]:
        ln = ax2.plot(list(xs), SRC["利润率"], color=vs.color(4), marker="o",
                      lw=2.2, ms=6, label="利润率")
        shown.append(ln[0])
        for x, v in zip(xs, SRC["利润率"]):
            ax2.text(x, v + 0.02, f"{v:.0%}", ha="center", color=vs.color(4), fontsize=8)
        ax2.set_ylim(0, 1.0)
        ax2.tick_params(colors=vs.FG_DIM, labelsize=9, length=0)
        ax2.set_ylabel("利润率", color=vs.FG_DIM)
        for s in ax2.spines.values():
            s.set_visible(False)
    state = " / ".join(k for k, v in flags.items() if v) or "（全部隐藏）"
    ax.text(0.02, 1.02, f"复选框状态：{state}", transform=ax.transAxes,
            color=vs.ACCENT, fontsize=10)
    if shown:
        ax.legend(shown, [s.get_label() for s in shown], frameon=False,
                  loc="upper right", labelcolor=vs.FG_DIM, fontsize=9)
    return fig


def main():
    states = [
        ({"sales": True, "profit": True, "rate": True}, "全选"),
        ({"sales": True, "profit": True, "rate": False}, "只看柱形"),
        ({"sales": True, "profit": False, "rate": True}, "销售额+利润率"),
        ({"sales": False, "profit": True, "rate": True}, "利润+利润率"),
        ({"sales": True, "profit": False, "rate": False}, "只看销售额"),
        ({"sales": False, "profit": False, "rate": True}, "只看利润率"),
    ]
    vs.save(render(states[0][0]), OUT, "ch03_04_动态组合图_全选")
    frames = [render(f) for f, _ in states]
    vs.save_gif(frames, str(OUT / "ch03_04_动态组合图_复选框切换.gif"), duration=800)
    print("第3章实验4完成")


if __name__ == "__main__":
    main()
