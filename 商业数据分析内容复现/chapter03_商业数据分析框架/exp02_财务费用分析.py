# -*- coding: utf-8 -*-
"""财务费用分析：总费用 → 三大期间费用 → 管理费用明细的层层归因。

业务背景：教材第 3 章案例 2 的"总—类—项"归因框架。面对总费用只增长 5%
的表象，不能停留在"费用涨了"，而要沿"总费用 → 类别 → 明细项"逐级拆解：
先看是哪一类费用拉动增长，再看该类别中哪个明细项是主因。

数据来源：data/财务费用_原始数据.xlsx，含三张表：
  总费用数据（2020 年 6/7 月总费用）、财务三大期间费用数据（管理费用/
  销售费用/财务费用）、管理费用数据（8 个明细项 × 6/7 月）。

分析目标：
  1. 结构分析：三大期间费用在 6 月、7 月的金额与占比；
  2. 环比分析：总费用、类别、明细项的月度变动额与变动率；
  3. 归因分析：计算各类别、各明细项对"总费用增量"的贡献率，定位主因；
  4. 验证勾稽关系：Σ类别变动 = 总费用变动；Σ管理费用明细变动 = 管理费用变动。

Power BI/Excel → Python 迁移要点：
  * 教材在 Excel 中分别做三张透视表，再用公式算环比与贡献率；pandas 用
    groupby / pivot 与向量化运算一次完成，且能直接校验上下层数据是否勾稽。
  * 原始数据存在脏数据：期间费用项带前导空格、整行空白、明细表月份列名为
    "份"。读取后统一 strip、dropna、重命名，再参与计算。
  * 贡献率用"增量 ÷ 上一层增量"逐层分解（ waterfall 思路），比单纯占比
    更能回答"为什么涨"。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
from common import (setup_chinese_font, read_csv, read_excel, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()

SRC = HERE / "data" / "财务费用_原始数据.xlsx"


def _clean(df, cols):
    """去掉全空行、规范列名、把指定列转为数值、字符串列去空格。"""
    df = df.copy()
    df.columns = [str(c).strip() for c in df.columns]
    df = df.dropna(how="all")
    for col in cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].astype(str).str.strip()
    return df.dropna(subset=cols)


def load_data():
    """读取并清洗三张费用表。"""
    section("1. 读取三张费用表（总 → 类 → 项）")
    total = _clean(read_excel(SRC, sheet_name="总费用数据"),
                   ["年份", "月份", "金额"])
    category = _clean(
        read_excel(SRC, sheet_name="财务三大期间费用数据").iloc[:, :4],
        ["年份", "月份", "金额"])
    item = _clean(read_excel(SRC, sheet_name="管理费用数据"),
                  ["年份", "份", "金额"])
    item = item.rename(columns={"份": "月份"})
    for name, df in [("总费用", total), ("三大期间费用", category),
                     ("管理费用明细", item)]:
        report(name, f"{len(df)} 行有效数据")
    return total, category, item


def analyze(total, category, item):
    """结构、环比、贡献率与勾稽校验。"""
    section("2. 结构分析与总—类—项归因")
    months = sorted(total["月份"].unique())
    m0, m1 = int(months[0]), int(months[-1])

    # ---- 总费用 ----
    tot = total.groupby("月份")["金额"].sum().sort_index()
    t0, t1 = float(tot[m0]), float(tot[m1])
    delta_total = t1 - t0
    total_df = pd.DataFrame({
        "月份": [m0, m1],
        "总费用": [t0, t1],
        "环比变动额": [np.nan, delta_total],
        "环比增长率": [np.nan, delta_total / t0],
    })

    # ---- 三大期间费用：结构 + 变动贡献 ----
    cat = (category.groupby(["期间费用项", "月份"])["金额"].sum()
           .unstack("月份").fillna(0))
    for m in [m0, m1]:
        if m not in cat.columns:
            cat[m] = 0.0
    cat = cat.rename(columns={m0: f"{m0}月金额", m1: f"{m1}月金额"})
    cat["结构占比_6月"] = cat[f"{m0}月金额"] / cat[f"{m0}月金额"].sum()
    cat["结构占比_7月"] = cat[f"{m1}月金额"] / cat[f"{m1}月金额"].sum()
    cat["变动额"] = cat[f"{m1}月金额"] - cat[f"{m0}月金额"]
    cat["变动率"] = cat["变动额"] / cat[f"{m0}月金额"]
    cat["对总费用增长贡献率"] = cat["变动额"] / delta_total
    cat = cat.reset_index().sort_values(f"{m1}月金额", ascending=False)

    # 勾稽：Σ类别变动 == 总费用变动
    assert np.isclose(cat["变动额"].sum(), delta_total), "三大费用变动与总费用变动不勾稽"

    # ---- 管理费用明细：结构 + 对管理费用/总费用的贡献 ----
    it = (item.groupby(["管理费用项", "月份"])["金额"].sum()
          .unstack("月份").fillna(0))
    for m in [m0, m1]:
        if m not in it.columns:
            it[m] = 0.0
    it = it.rename(columns={m0: f"{m0}月金额", m1: f"{m1}月金额"})
    mgmt_delta = it[f"{m1}月金额"].sum() - it[f"{m0}月金额"].sum()
    it["变动额"] = it[f"{m1}月金额"] - it[f"{m0}月金额"]
    it["变动率"] = it["变动额"] / it[f"{m0}月金额"].replace(0, np.nan)
    it["占管理费用比重_7月"] = it[f"{m1}月金额"] / it[f"{m1}月金额"].sum()
    it["对管理费用增长贡献率"] = it["变动额"] / mgmt_delta
    it["对总费用增长贡献率"] = it["变动额"] / delta_total
    it = it.reset_index().sort_values("变动额", ascending=False)
    assert np.isclose(it["变动额"].sum(), mgmt_delta), "管理费用明细与类别不勾稽"

    # ---- 完整归因链：每一项对总费用增量的贡献 ----
    other = cat[cat["期间费用项"] != "管理费用"][["期间费用项", "变动额"]].copy()
    chain = pd.concat([
        it[["管理费用项", "变动额", "对总费用增长贡献率"]]
        .rename(columns={"管理费用项": "费用项"}),
        other.assign(对总费用增长贡献率=other["变动额"] / delta_total)
        .rename(columns={"期间费用项": "费用项"}),
    ], ignore_index=True).sort_values("变动额", ascending=False)
    chain["层级"] = np.where(chain["费用项"].isin(it["管理费用项"]),
                           "管理费用明细", "三大期间费用-其他")
    assert np.isclose(chain["变动额"].sum(), delta_total), "完整归因链不勾稽"

    report(f"总费用 {m0}→{m1}", f"{t0:,.0f} → {t1:,.0f}（+{delta_total:,.0f}, {delta_total/t0:.2%}）")
    report("增长主因(类别)", cat.loc[cat["变动额"].idxmax(), "期间费用项"])
    report("增长主因(明细)", chain.iloc[0]["费用项"])
    report("勾稽校验", "通过（Σ明细 = Σ类别 = 总费用增量）")
    return total_df, cat, it, chain, (m0, m1, delta_total)


def make_charts(total_df, cat, it, chain, meta):
    """输出结构与归因图表。"""
    section("3. 绘制图表")
    m0, m1, delta_total = meta

    # 图1：总费用对比
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    bars = ax.bar([f"{m0}月", f"{m1}月"], total_df["总费用"] / 1e4,
                  color=["#377eb8", "#e41a1c"], width=0.5)
    for bar, v in zip(bars, total_df["总费用"] / 1e4):
        ax.text(bar.get_x() + bar.get_width() / 2, v, f" {v:.1f}万",
                ha="center", va="bottom")
    ax.set_ylabel("总费用（万元）")
    ax.set_title(f"总费用月度对比（增加 {delta_total/1e4:.2f} 万元，+{delta_total/total_df['总费用'].iloc[0]:.1%}）")
    fig.tight_layout()
    save_fig(fig, "fin_total_expense", HERE)
    plt.close(fig)

    # 图2：三大期间费用结构（堆叠）
    fig, ax = plt.subplots(figsize=(7, 4.5))
    c = cat.set_index("期间费用项")
    bottom0 = np.zeros(len(c))
    bottom1 = np.zeros(len(c))
    colors = ["#377eb8", "#4daf4a", "#ff7f00", "#984ea3"]
    for i, (name, row) in enumerate(c.iterrows()):
        v0, v1 = row[f"{m0}月金额"] / 1e4, row[f"{m1}月金额"] / 1e4
        ax.bar([f"{m0}月", f"{m1}月"], [v0, v1], bottom=[bottom0[i], bottom1[i]],
               color=colors[i % len(colors)], label=name)
        bottom0[i] += v0
        bottom1[i] += v1
    ax.set_ylabel("金额（万元）")
    ax.set_title("三大期间费用结构对比")
    ax.legend()
    fig.tight_layout()
    save_fig(fig, "fin_category_structure", HERE)
    plt.close(fig)

    # 图3：总费用增量瀑布图
    fig, ax = plt.subplots(figsize=(9, 5))
    labels = [f"{m0}月总费用"] + cat["期间费用项"].tolist() + [f"{m1}月总费用"]
    running = t0 = float(total_df["总费用"].iloc[0])
    deltas = cat["变动额"].values
    starts, heights, colors = [0], [t0], ["#377eb8"]
    running = t0
    for d in deltas:
        start = running if d >= 0 else running + d
        starts.append(start)
        heights.append(abs(d))
        colors.append("#4daf4a" if d >= 0 else "#e41a1c")
        running += d
    starts.append(0)
    heights.append(running)
    colors.append("#984ea3")
    for i, (s, h, col) in enumerate(zip(starts, heights, colors)):
        ax.bar(i, h / 1e4, bottom=s / 1e4, color=col)
        ax.text(i, (s + h) / 1e4, f"{h/1e4:.1f}", ha="center", va="bottom", fontsize=8)
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.set_ylabel("金额（万元）")
    ax.set_title("总费用增长归因瀑布图（按三大期间费用拆解）")
    fig.tight_layout()
    save_fig(fig, "fin_waterfall", HERE)
    plt.close(fig)

    # 图4：管理费用明细变动
    ch = it.sort_values("变动额")
    fig, ax = plt.subplots(figsize=(9, 5))
    colors = ["#4daf4a" if v >= 0 else "#e41a1c" for v in ch["变动额"]]
    ax.barh(ch["管理费用项"], ch["变动额"] / 1e4, color=colors)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("变动额（万元，7月-6月）")
    ax.set_title("管理费用明细项月度变动（绿色=增加，红色=下降）")
    fig.tight_layout()
    save_fig(fig, "fin_item_changes", HERE)
    plt.close(fig)

    # 图5：管理费用明细占比
    fig, ax = plt.subplots(figsize=(8, 5.5))
    ax.pie(it[f"{m1}月金额"], labels=it["管理费用项"],
           autopct="%1.1f%%", startangle=90)
    ax.set_title(f"{m1}月管理费用明细结构")
    fig.tight_layout()
    save_fig(fig, "fin_item_structure", HERE)
    plt.close(fig)


def main():
    total, category, item = load_data()
    total_df, cat, it, chain, meta = analyze(total, category, item)

    section("4. 保存结果表")
    save_csv(total_df, "fin_total_trend", HERE)
    save_csv(cat, "fin_category_structure_change", HERE)
    save_csv(it, "fin_mgmt_item_detail", HERE)
    save_csv(chain, "fin_full_attribution", HERE)

    make_charts(total_df, cat, it, chain, meta)
    section("完成：财务费用归因实验")


if __name__ == "__main__":
    main()
