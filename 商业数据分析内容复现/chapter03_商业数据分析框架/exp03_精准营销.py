# -*- coding: utf-8 -*-
"""电商平台精准营销：客户画像、交叉分析与目标客群识别。

业务背景：教材第 3 章案例 3"电商平台的精准营销"。给一张脱敏订单表（客户ID、
性别、年龄、品类、数量、支付方式、月份、年份），通过"计算列 → 分布分析 →
交叉分析 → 目标客群"的框架，把数据变成可落地的营销人群标签。

数据来源：data/精准营销_原始数据.xlsx（3926 行，每行一位客户的购买记录；
年龄 18—69 岁，8 个品类，3 种支付方式，数据期为 2023 年 1 月）。

分析目标：
  1. 计算年龄段：18-25岁 / 26-35岁 / 36-50岁 / 50岁以上（对应教材完整案例的
     "客户年龄段（计算）"列）；
  2. 分布分析：性别、年龄段、品类、支付方式的客户数与购买量结构；
  3. 交叉分析：性别×年龄段、年龄段×品类、性别×支付方式、品类×支付方式；
  4. 目标客群：按 性别×年龄段×品类 计算购买量与人均购买量，识别高价值细分。

Power BI/Excel → Python 迁移要点：
  * 教材在 Power BI 中用 DAX 新建列做年龄段划分；pandas 用 pd.cut 一次性
    生成，边界清晰（50 岁整归入 36-50岁，>50 归入 50岁以上）。
  * 交叉表在 Excel 中是数据透视表、在 Power BI 中是矩阵视觉；pandas 用
    crosstab / pivot_table 输出同样的二维表，并可直接保存为 CSV 供报告用。
  * 目标客群排序用"总购买量 × 人均购买量"双指标，避免只按人数多而选中
    低价值人群，体现"精准"而非"广撒网"。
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

SRC = HERE / "data" / "精准营销_原始数据.xlsx"
AGE_LABELS = ["18-25岁", "26-35岁", "36-50岁", "50岁以上"]
AGE_BINS = [0, 25, 35, 50, 200]


def load_and_enrich():
    """读取数据并添加年龄段计算列。"""
    section("1. 读取数据并计算年龄段")
    df = read_excel(SRC)
    df.columns = [str(c).strip() for c in df.columns]
    for col in ["年龄", "数量", "订单月份", "订单年份"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    for col in ["性别", "品类", "支付方式", "客户ID"]:
        df[col] = df[col].astype(str).str.strip()
    df = df.dropna(subset=["年龄", "数量", "性别", "品类", "支付方式"])
    df["客户年龄段"] = pd.cut(df["年龄"], bins=AGE_BINS,
                            labels=AGE_LABELS, right=True).astype(str)
    report("记录数", len(df))
    report("客户数", df["客户ID"].nunique())
    report("年龄范围", f"{int(df['年龄'].min())}—{int(df['年龄'].max())}")
    report("各年龄段人数", df["客户年龄段"].value_counts().to_dict())
    return df


def distributions(df):
    """四个单维分布：性别 / 年龄段 / 品类 / 支付方式。"""
    section("2. 单维分布分析")
    gender = (df.groupby("性别")
              .agg(客户数=("客户ID", "size"), 购买总量=("数量", "sum"))
              .reset_index())
    gender["客户占比"] = gender["客户数"] / gender["客户数"].sum()

    ageband = (df.groupby("客户年龄段")
               .agg(客户数=("客户ID", "size"), 购买总量=("数量", "sum"))
               .reindex(AGE_LABELS).reset_index())
    ageband["客户占比"] = ageband["客户数"] / ageband["客户数"].sum()

    category = (df.groupby("品类")
                .agg(客户数=("客户ID", "size"), 购买总量=("数量", "sum"),
                     人均购买量=("数量", "mean"))
                .reset_index().sort_values("购买总量", ascending=False))
    category["购买量占比"] = category["购买总量"] / category["购买总量"].sum()

    payment = (df.groupby("支付方式")
               .agg(客户数=("客户ID", "size"), 购买总量=("数量", "sum"))
               .reset_index().sort_values("客户数", ascending=False))
    payment["客户占比"] = payment["客户数"] / payment["客户数"].sum()

    report("主力性别", gender.loc[gender["客户数"].idxmax(), "性别"])
    report("最热品类", category.iloc[0]["品类"])
    report("主流支付", payment.iloc[0]["支付方式"])
    return gender, ageband, category, payment


def cross_tabs(df):
    """交叉分析：性别×年龄段、年龄段×品类、性别×支付、品类×支付。"""
    section("3. 交叉分析")
    cross_gender_age = pd.crosstab(df["性别"], df["客户年龄段"]) \
        .reindex(columns=AGE_LABELS, fill_value=0)
    cross_age_category = pd.crosstab(
        df["客户年龄段"], df["品类"], values=df["数量"],
        aggfunc="sum").reindex(AGE_LABELS).fillna(0)
    cross_gender_pay = pd.crosstab(df["性别"], df["支付方式"])
    cross_category_pay = pd.crosstab(df["品类"], df["支付方式"])

    report("性别×年龄段(最大格)", f"{cross_gender_age.stack().idxmax()}: {cross_gender_age.stack().max()}")
    return (cross_gender_age, cross_age_category,
            cross_gender_pay, cross_category_pay)


def target_segments(df):
    """按 性别×年龄段×品类 识别高价值目标客群。"""
    section("4. 目标客群识别（性别 × 年龄段 × 品类）")
    seg = (df.groupby(["性别", "客户年龄段", "品类"])
           .agg(客户数=("客户ID", "size"),
                购买总量=("数量", "sum"),
                人均购买量=("数量", "mean"))
           .reset_index())
    # 综合分：购买规模与客单深度各占一半（先做归一化再相乘取几何均值）
    seg["规模得分"] = seg["购买总量"] / seg["购买总量"].max()
    seg["深度得分"] = seg["人均购买量"] / seg["人均购买量"].max()
    seg["综合得分"] = np.sqrt(seg["规模得分"] * seg["深度得分"])
    seg = seg.sort_values("综合得分", ascending=False).reset_index(drop=True)
    seg.insert(0, "排名", seg.index + 1)
    report("Top1 目标客群", " / ".join(map(str, seg.iloc[0][["性别", "客户年龄段", "品类"]].values)))
    report("Top1 综合得分", f"{seg.iloc[0]['综合得分']:.3f}")
    return seg


def make_charts(gender, ageband, category, payment,
                cross_gender_age, cross_age_category, seg):
    """输出画像与客群图表。"""
    section("5. 绘制图表")

    # 图1：性别分布
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.pie(gender["客户数"], labels=gender["性别"], autopct="%1.1f%%",
           startangle=90)
    ax.set_title("购买客户性别分布")
    fig.tight_layout()
    save_fig(fig, "mkt_gender_pie", HERE)
    plt.close(fig)

    # 图2：年龄段客户数与购买总量
    fig, ax = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(ageband))
    ax.bar(x - 0.2, ageband["客户数"], 0.4, label="客户数", color="#377eb8")
    ax2 = ax.twinx()
    ax2.bar(x + 0.2, ageband["购买总量"], 0.4, label="购买总量", color="#ff7f00", alpha=0.8)
    ax.set_xticks(x)
    ax.set_xticklabels(ageband["客户年龄段"])
    ax.set_ylabel("客户数")
    ax2.set_ylabel("购买总量（件）")
    ax.set_title("各年龄段客户数与购买总量")
    fig.legend(loc="upper right")
    fig.tight_layout()
    save_fig(fig, "mkt_ageband", HERE)
    plt.close(fig)

    # 图3：品类购买总量
    c = category.sort_values("购买总量")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(c["品类"], c["购买总量"], color="#4daf4a")
    ax.set_xlabel("购买总量（件）")
    ax.set_title("各品类购买总量")
    for y, v in enumerate(c["购买总量"]):
        ax.text(v, y, f" {v:,}", va="center", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "mkt_category_qty", HERE)
    plt.close(fig)

    # 图4：支付方式分布
    fig, ax = plt.subplots(figsize=(6, 4.5))
    ax.pie(payment["客户数"], labels=payment["支付方式"],
           autopct="%1.1f%%", startangle=90)
    ax.set_title("支付方式客户占比")
    fig.tight_layout()
    save_fig(fig, "mkt_payment_pie", HERE)
    plt.close(fig)

    # 图5：性别 × 年龄段 堆叠柱
    fig, ax = plt.subplots(figsize=(8, 4.5))
    cross_gender_age.T.plot(kind="bar", stacked=True, ax=ax,
                            color=["#377eb8", "#e41a1c"])
    ax.set_title("性别 × 年龄段 客户数分布")
    ax.set_ylabel("客户数")
    ax.tick_params(axis="x", rotation=0)
    fig.tight_layout()
    save_fig(fig, "mkt_gender_age_stack", HERE)
    plt.close(fig)

    # 图6：年龄段 × 品类 购买量热力图
    fig, ax = plt.subplots(figsize=(10, 5))
    mat = cross_age_category
    im = ax.imshow(mat.values, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(mat.shape[1]))
    ax.set_xticklabels(mat.columns, rotation=30, ha="right", fontsize=8)
    ax.set_yticks(range(mat.shape[0]))
    ax.set_yticklabels(mat.index)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, f"{mat.values[i, j]:,}", ha="center", va="center", fontsize=7)
    ax.set_title("年龄段 × 品类 购买量（件）")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    save_fig(fig, "mkt_age_category_heatmap", HERE)
    plt.close(fig)

    # 图7：目标客群 Top10
    top = seg.head(10).iloc[::-1]
    labels = top["性别"] + " | " + top["客户年龄段"] + " | " + top["品类"]
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(labels, top["综合得分"], color="#984ea3")
    ax.set_xlabel("综合得分（规模 × 购买深度）")
    ax.set_title("目标客群 Top10（性别 × 年龄段 × 品类）")
    for y, (v, n) in enumerate(zip(top["综合得分"], top["购买总量"])):
        ax.text(v, y, f" {v:.2f} (购买{n}件)", va="center", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "mkt_target_segments", HERE)
    plt.close(fig)


def main():
    df = load_and_enrich()
    gender, ageband, category, payment = distributions(df)
    (cross_gender_age, cross_age_category,
     cross_gender_pay, cross_category_pay) = cross_tabs(df)
    seg = target_segments(df)

    section("6. 保存结果表")
    save_csv(df, "mkt_customers_with_ageband", HERE)
    save_csv(gender, "mkt_gender_dist", HERE)
    save_csv(ageband, "mkt_ageband_dist", HERE)
    save_csv(category, "mkt_category_dist", HERE)
    save_csv(payment, "mkt_payment_dist", HERE)
    save_csv(cross_gender_age.reset_index(), "mkt_cross_gender_age", HERE)
    save_csv(cross_age_category.reset_index(), "mkt_cross_age_category", HERE)
    save_csv(cross_gender_pay.reset_index(), "mkt_cross_gender_payment", HERE)
    save_csv(cross_category_pay.reset_index(), "mkt_cross_category_payment", HERE)
    save_csv(seg, "mkt_target_segments", HERE)

    make_charts(gender, ageband, category, payment,
                cross_gender_age, cross_age_category, seg)
    section("完成：精准营销分析实验")


if __name__ == "__main__":
    main()
