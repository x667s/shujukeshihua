# -*- coding: utf-8 -*-
"""漏斗图：用户行为/销售漏斗的各阶段转化率与总体转化率分析。

业务背景：漏斗图用于展示一个业务流程中各阶段的客户数量递减情况。"演示"表给出经典销售漏斗
          （潜在→接触→意向→明确→谈判→成交）；"练习"表给出用户行为漏斗（浏览→收藏→加购→购买）
          与用户运营 AARRR 漏斗（获取→激活→留存→收益→推荐）。通过计算相邻阶段转化率与
          相对首阶段的总体转化率，可定位流失最严重的环节，指导运营优化。
数据来源：data/2-1漏斗图.xlsx 的"演示"与"练习"两个工作表。
分析目标：解析各漏斗的阶段与用户数，计算"单阶段转化率=本阶段/上一阶段"与
          "总体转化率=本阶段/首阶段"，输出汇总 CSV，并绘制居中递减的漏斗式水平条形图。
Excel/Power BI → Python 迁移要点：Power BI 中用"漏斗图"视觉对象或堆积条形图 + 占位列
          (占位=(最大值-当前值)/2) 实现居中漏斗；Python 中用 ax.barh(left=占位) 还原同样效果，
          并用 pandas 计算两种转化率。
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

from common import (setup_chinese_font, read_csv, read_excel, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()


def parse_funnel_sheet(path, sheet):
    """通用解析：在工作表中定位含'用户数'的表头行，向下读取阶段与用户数直到空行。"""
    raw = read_excel(path, sheet_name=sheet, header=None)
    tables = []
    header_rows = [i for i in range(len(raw)) if (raw.iloc[i].astype(str) == "用户数").any()]
    for hr in header_rows:
        row = raw.iloc[hr]
        value_col = next(i for i, v in enumerate(row) if str(v).strip() == "用户数")
        stage_col = value_col - 1
        # 名称：表头行中位于阶段列之前的第一个文本（如"用户行为漏斗"）；演示表无名称则给默认
        name = None
        for i in range(stage_col):
            v = row.iloc[i]
            if isinstance(v, str) and v.strip():
                name = v.strip()
                break
        if name is None:
            name = "销售漏斗（演示）"

        stages, values = [], []
        for r in range(hr + 1, len(raw)):
            stage, value = raw.iloc[r, stage_col], raw.iloc[r, value_col]
            if pd.isna(stage) or pd.isna(value):
                break
            stages.append(str(stage).strip())
            values.append(float(value))
        if stages:
            tables.append((name, stages, values))
    return tables


def compute_funnel(name, stages, values):
    """计算单阶段转化率、总体转化率，返回明细 DataFrame。"""
    values = np.asarray(values, dtype=float)
    stage_rate = np.ones(len(values))
    stage_rate[1:] = values[1:] / np.where(values[:-1] == 0, np.nan, values[:-1])
    overall_rate = values / values[0]
    df = pd.DataFrame({
        "漏斗名称": name,
        "阶段": stages,
        "用户数": values.astype(int),
        "单阶段转化率": np.round(stage_rate, 6),
        "总体转化率": np.round(overall_rate, 6),
    })
    return df


def plot_funnel(df, name, filename):
    """绘制居中递减的漏斗式水平条形图。"""
    values = df["用户数"].values.astype(float)
    y = np.arange(len(df))[::-1]  # 顶部为第一阶段
    left = (values.max() - values) / 2  # 居中占位
    colors = plt.cm.viridis(np.linspace(0.85, 0.25, len(df)))

    fig, ax = plt.subplots(figsize=(10, max(3.2, len(df) * 0.8)))
    bars = ax.barh(y, values, left=left, height=0.68, color=colors, edgecolor="white")
    for yi, bar, row in zip(y, bars, df.itertuples()):
        ax.text(values.max() / 2, yi, f"{row.阶段}  {int(row.用户数)}人",
                ha="center", va="center", fontsize=10, color="white", fontweight="bold")
        ax.text(values.max() * 1.02, yi,
                f"阶段转化 {row.单阶段转化率:.1%} | 总体 {row.总体转化率:.1%}",
                ha="left", va="center", fontsize=9, color="#333333")

    ax.set_xlim(0, values.max() * 1.55)
    ax.set_ylim(-0.8, len(df) - 0.2)
    ax.set_yticks(y)
    ax.set_yticklabels(df["阶段"])
    ax.set_xlabel("用户数")
    ax.set_title(f"漏斗图 — {name}")
    ax.grid(axis="x", alpha=0.2)
    ax.set_axisbelow(True)
    fig.tight_layout()
    save_fig(fig, filename, HERE)
    plt.close(fig)


def main():
    section("实验5 漏斗图")
    path = HERE / "data" / "2-1漏斗图.xlsx"
    all_tables = parse_funnel_sheet(path, "演示") + parse_funnel_sheet(path, "练习")
    report("识别到的漏斗数", len(all_tables))

    frames = []
    for name, stages, values in all_tables:
        fd = compute_funnel(name, stages, values)
        frames.append(fd)
        worst_idx = int(np.nanargmin(fd["单阶段转化率"].values[1:])) + 1 if len(fd) > 1 else 0
        report(f"{name} 阶段", " → ".join(stages))
        report(f"{name} 总体转化率(末阶段)", f"{fd['总体转化率'].iloc[-1]:.2%}")
        if worst_idx > 0:
            report(f"{name} 流失最大环节", f"{stages[worst_idx-1]}→{stages[worst_idx]} "
                   f"({fd['单阶段转化率'].iloc[worst_idx]:.2%})")

    combined = pd.concat(frames, ignore_index=True)
    section("漏斗转化率汇总")
    print(combined.to_string(index=False))

    save_csv(combined, "exp05_漏斗转化率汇总", HERE)
    for i, (name, _, _) in enumerate(all_tables):
        safe = name.replace("（", "_").replace("）", "").replace("/", "_")
        plot_funnel(frames[i], name, f"exp05_漏斗图_{i+1}_{safe}")
    print("\n实验5 完成。")


if __name__ == "__main__":
    main()
