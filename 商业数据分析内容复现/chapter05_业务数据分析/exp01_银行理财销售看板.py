# -*- coding: utf-8 -*-
"""银行理财销售业务看板：目标达成、客群画像、收益结构与获客原因一站透视。

业务背景：某分支行本月理财产品销售目标 2500 万元。数据为当月 29 日时点
    （本月共 31 天）的 440 笔销售记录。上级分支行每日汇总销售时点数据下发，
    机构负责人需在月底前依据当前完成情况调整运营策略；客户经理则需要快速
    理解"同类客群"的购买倾向性，以便开展差异化营销。
数据来源：data/银行理财销售数据.xlsx，含"业务描述""风险偏好说明表"（S1 低
    风险低收益 / S2 中风险中收益 / S3 高风险高收益）、"品类说明表"（c01..c10）、
    "学历说明表"（g01..g06）、"销售数据"（440 行 × 11 列）五个工作表。
分析目标：(1) 计算销售达成率并与时间进度（29/31）对比，评估达成风险与日均
    缺口；(2) 按风险偏好、品类、学历、年龄、性别刻画销售额与笔数分布；
    (3) 收益分析（负收益占比、平均收益率）；(4) "选择本行的原因"词频；
    (5) 关键客群交叉表（风险×品类、年龄×性别、家庭年收入×风险），供客户经理
    定位高价值客群。
Power BI/WPS → Python 迁移要点：Power BI 度量值（DAX SUM / CALCULATE /
    DIVIDE）→ pandas groupby/agg；切片器联动 → 统一 DataFrame 过滤后重绘；
    看板多视觉对象 → matplotlib GridSpec 多面板；透视表 → pivot_table；
    词频 → value_counts。
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
from matplotlib.gridspec import GridSpec

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report, DATA)

setup_chinese_font()

# 业务口径常量（来自"业务描述"工作表）
TARGET_AMOUNT = 25_000_000   # 本月销售目标：2500 万元
DAYS_IN_MONTH = 31           # 本月总天数
CURRENT_DAY = 29             # 数据时点：当月 29 日

# 维度顺序（业务上有自然顺序的字段）
AGE_ORDER = ["18-30岁", "31-40岁", "41-50岁", "50-60岁", "61岁以上"]
INCOME_ORDER = ["5万以下", "5万-10万", "10万-20万", "20万-50万",
                "50万-100万", "100万以上"]
EDU_ORDER = ["初中及初中以下", "高中", "大学专科", "大学本科", "硕士", "博士及以上"]


def load_data():
    """读取并清洗数据，返回 (业务描述文本, 销售明细 DataFrame)。"""
    path = HERE / "data" / "银行理财销售数据.xlsx"

    # 业务描述表的正文被写在表头行里，header=None 读取后拼成一段文本
    desc_raw = read_excel(path, sheet_name="业务描述", header=None)
    business_text = " ".join(
        str(v) for v in desc_raw.values.flatten() if pd.notna(v) and str(v).strip()
    )

    risk = read_excel(path, sheet_name="风险偏好说明表")
    category = read_excel(path, sheet_name="品类说明表")
    edu = read_excel(path, sheet_name="学历说明表")
    sales = read_excel(path, sheet_name="销售数据")

    # ---- 清洗脏数据 ----
    text_cols = ["风险编号", "购买目的", "家庭年收入", "品类编号", "年龄", "性别",
                 "选择本行的原因", "学历编号"]
    for col in text_cols:
        sales[col] = sales[col].astype(str).str.strip().replace({"nan": np.nan})
    sales["购买金额"] = pd.to_numeric(sales["购买金额"], errors="coerce")
    sales["收益"] = pd.to_numeric(sales["收益"], errors="coerce")
    sales["期限"] = pd.to_numeric(sales["期限"], errors="coerce")
    # 金额类缺失按 0 处理（并记录），维度类缺失归入"未知"
    n_amount_bad = int(sales["购买金额"].isna().sum() + sales["收益"].isna().sum())
    sales[["购买金额", "收益"]] = sales[["购买金额", "收益"]].fillna(0)
    for col in ["风险编号", "品类编号", "学历编号", "年龄", "性别",
                "选择本行的原因", "购买目的", "家庭年收入"]:
        sales[col] = sales[col].fillna("未知")
    if n_amount_bad:
        print(f"  [清洗] 金额/收益异常值 {n_amount_bad} 个，已按 0 处理")

    # 关联维表中文名称（模拟 Power BI 的关系建模）
    sales = sales.merge(risk.rename(columns={"风险说明": "风险偏好"}),
                        on="风险编号", how="left")
    sales = sales.merge(category.rename(columns={"品类名称": "品类"}),
                        on="品类编号", how="left")
    sales = sales.merge(edu.rename(columns={"学历名称": "学历"}),
                        on="学历编号", how="left")
    for col in ["风险偏好", "品类", "学历"]:
        sales[col] = sales[col].fillna("未知")

    # 派生：单笔收益率（收益 / 购买金额，金额为 0 时记 0）
    sales["单笔收益率"] = np.where(
        sales["购买金额"] > 0, sales["收益"] / sales["购买金额"], 0.0
    )
    return business_text, sales


def ordered_series(df, col, order):
    """按给定业务顺序统计各取值出现次数，未列出的取值追加在末尾。"""
    counts = df[col].value_counts()
    idx = [k for k in order if k in counts.index]
    idx += [k for k in counts.index if k not in idx]
    return counts.reindex(idx)


def dimension_summary(df, col, order=None):
    """统计某维度的销售额、笔数及占比（模拟 DAX 度量值）。"""
    g = (df.groupby(col, dropna=False)
           .agg(销售额=("购买金额", "sum"), 笔数=("购买金额", "size"))
           .reset_index())
    g = g.rename(columns={col: "类别"})
    if order:
        g["_ord"] = g["类别"].map({v: i for i, v in enumerate(order)})
        g = g.sort_values(["_ord", "类别"]).drop(columns="_ord")
    else:
        g = g.sort_values("销售额", ascending=False)
    total_amt = g["销售额"].sum()
    total_cnt = g["笔数"].sum()
    g["销售额占比"] = g["销售额"] / total_amt if total_amt else 0
    g["笔数占比"] = g["笔数"] / total_cnt if total_cnt else 0
    g.insert(0, "维度", col)
    return g.reset_index(drop=True)


def add_labels(ax, bars, fmt="{:,.0f}", fontsize=8):
    """在柱形上标注数值。"""
    for b in bars:
        h = b.get_height()
        ax.annotate(fmt.format(h), (b.get_x() + b.get_width() / 2, h),
                    xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=fontsize)


def panel_value_bar(ax, summary, title, color, value_key="销售额"):
    """通用竖向柱形面板：柱为销售额，标注笔数。"""
    ax.bar(summary["类别"].astype(str), summary[value_key], color=color,
           alpha=0.85, edgecolor="white")
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.tick_params(axis="x", labelrotation=35, labelsize=8)
    ax.tick_params(axis="y", labelsize=8)
    ax.grid(axis="y", linestyle="--", alpha=0.3)
    ax.set_ylabel(value_key, fontsize=8)
    for i, (_, r) in enumerate(summary.iterrows()):
        ax.annotate(f"{r[value_key]/10000:,.1f}万\n({int(r['笔数'])}笔)",
                    (i, r[value_key]), xytext=(0, 2), textcoords="offset points",
                    ha="center", va="bottom", fontsize=7)
    ax.set_ylim(0, summary[value_key].max() * 1.25)


def panel_hbar(ax, summary, title, color, top=None):
    """通用横向条形面板（按销售额降序）。"""
    s = summary.sort_values("销售额", ascending=False)
    if top:
        s = s.head(top)
    ax.barh(s["类别"].astype(str), s["销售额"], color=color, alpha=0.85)
    ax.invert_yaxis()
    ax.set_title(title, fontsize=11, fontweight="bold")
    ax.tick_params(labelsize=8)
    ax.grid(axis="x", linestyle="--", alpha=0.3)
    for i, (_, r) in enumerate(s.iterrows()):
        ax.annotate(f"{r['销售额']/10000:,.1f}万 / {int(r['笔数'])}笔",
                    (r["销售额"], i), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=7)
    ax.set_xlim(0, s["销售额"].max() * 1.35)


def draw_dashboard(sales, kpi):
    """绘制 3×3 多面板业务看板。"""
    fig = plt.figure(figsize=(21, 15))
    fig.suptitle("银行理财销售业务看板（当月 29 日时点 · 目标 2500 万）",
                 fontsize=17, fontweight="bold")
    gs = GridSpec(3, 3, figure=fig, hspace=0.42, wspace=0.32)

    # ---- (0,0) 销售达成率 vs 时间进度 ----
    ax = fig.add_subplot(gs[0, 0])
    bars = ax.barh(["销售达成率", "时间进度"],
                   [kpi["销售达成率"] * 100, kpi["时间进度"] * 100],
                   color=["#2E86AB", "#F4A261"], alpha=0.9, height=0.55)
    ax.axvline(100, color="grey", linestyle="--", linewidth=1)
    ax.set_xlim(0, 115)
    ax.set_xlabel("百分比 (%)", fontsize=9)
    ax.set_title("销售达成率 vs 时间进度", fontsize=11, fontweight="bold")
    for b, v in zip(bars, [kpi["销售达成率"] * 100, kpi["时间进度"] * 100]):
        ax.annotate(f"{v:.2f}%", (v, b.get_y() + b.get_height() / 2),
                    xytext=(4, 0), textcoords="offset points", va="center",
                    fontsize=10, fontweight="bold")
    ax.text(0.5, -0.32,
            f"已销 {kpi['总销售额']/10000:,.1f}万 / 目标 2500万\n"
            f"缺口 {kpi['目标缺口']/10000:,.1f}万，剩余 {kpi['剩余天数']} 天，"
            f"需日均 {kpi['所需日均']/10000:,.1f}万\n"
            f"（当前日均 {kpi['当前日均']/10000:,.1f}万）",
            transform=ax.transAxes, ha="center", fontsize=8,
            bbox=dict(boxstyle="round", fc="#FFF3E0", ec="#F4A261"))

    # ---- (0,1) 风险偏好分布 ----
    ax = fig.add_subplot(gs[0, 1])
    panel_value_bar(ax, kpi["风险偏好"], "按风险偏好：销售额与笔数", "#2E86AB")

    # ---- (0,2) 品类分布（横向） ----
    ax = fig.add_subplot(gs[0, 2])
    panel_hbar(ax, kpi["品类"], "按品类：销售额（笔数）", "#5B8E7D")

    # ---- (1,0) 学历分布 ----
    ax = fig.add_subplot(gs[1, 0])
    panel_value_bar(ax, kpi["学历"], "按学历：销售额与笔数", "#8E6E9E")

    # ---- (1,1) 年龄分布 ----
    ax = fig.add_subplot(gs[1, 1])
    panel_value_bar(ax, kpi["年龄"], "按年龄：销售额与笔数", "#D1495B")

    # ---- (1,2) 性别分布（饼图） ----
    ax = fig.add_subplot(gs[1, 2])
    gender = kpi["性别"].set_index("类别")["销售额"]
    ax.pie(gender, labels=gender.index, autopct="%1.1f%%", startangle=90,
           colors=["#66A5AD", "#F4A261"], textprops={"fontsize": 9})
    ax.set_title("按性别：销售额占比", fontsize=11, fontweight="bold")

    # ---- (2,0) 选择本行原因词频 ----
    ax = fig.add_subplot(gs[2, 0])
    reason = kpi["选择本行原因"].sort_values("笔数", ascending=False)
    ax.barh(reason["类别"].astype(str), reason["笔数"], color="#3D5A80", alpha=0.88)
    ax.invert_yaxis()
    ax.set_title("选择本行的原因词频（笔数）", fontsize=11, fontweight="bold")
    ax.tick_params(labelsize=8)
    for i, (_, r) in enumerate(reason.iterrows()):
        ax.annotate(f"{int(r['笔数'])}笔 / {r['销售额占比']*100:.1f}%额",
                    (r["笔数"], i), xytext=(3, 0), textcoords="offset points",
                    va="center", fontsize=8)
    ax.set_xlim(0, reason["笔数"].max() * 1.3)

    # ---- (2,1) 收益分析 ----
    ax = fig.add_subplot(gs[2, 1])
    neg = kpi["负收益笔数"]
    pos = len(sales) - neg
    ax.pie([pos, neg], labels=["正收益", "负收益"],
           autopct=lambda p: f"{p:.1f}%", startangle=90,
           colors=["#5B8E7D", "#D1495B"], textprops={"fontsize": 9})
    ax.set_title("收益结构：负收益占比", fontsize=11, fontweight="bold")
    ax.text(0, -1.45,
            f"负收益占比 {kpi['负收益占比']*100:.2f}% | "
            f"平均收益率(总额法) {kpi['平均收益率_总额']*100:.2f}%\n"
            f"平均单笔收益率 {kpi['平均单笔收益率']*100:.2f}% | "
            f"总收益 {kpi['总收益']/10000:,.1f}万",
            ha="center", fontsize=8,
            bbox=dict(boxstyle="round", fc="#F7F7F7", ec="#BBBBBB"))

    # ---- (2,2) 风险×品类 销售额热力图 ----
    ax = fig.add_subplot(gs[2, 2])
    cross = kpi["风险品类交叉"]
    mat = cross.values.astype(float)
    im = ax.imshow(mat, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(cross.columns)))
    ax.set_xticklabels([str(c) for c in cross.columns], rotation=45,
                       ha="right", fontsize=7)
    ax.set_yticks(range(len(cross.index)))
    ax.set_yticklabels([str(i) for i in cross.index], fontsize=8)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, f"{mat[i, j]/10000:,.1f}", ha="center", va="center",
                    fontsize=7,
                    color="white" if mat[i, j] > mat.max() * 0.6 else "black")
    ax.set_title("客群交叉：风险偏好 × 品类（销售额/万）",
                 fontsize=11, fontweight="bold")
    fig.colorbar(im, ax=ax, shrink=0.8, label="销售额(元)")

    save_fig(fig, "银行理财销售看板", HERE)
    plt.close(fig)


def main():
    section("1. 读取业务描述与数据")
    business_text, sales = load_data()
    report("业务描述", business_text)
    report("销售记录数", f"{len(sales)} 笔")
    report("数据列", ", ".join(sales.columns))

    section("2. 关键指标（KPI）计算")
    total_sales = float(sales["购买金额"].sum())
    total_return = float(sales["收益"].sum())
    achievement = total_sales / TARGET_AMOUNT
    time_progress = CURRENT_DAY / DAYS_IN_MONTH
    gap = TARGET_AMOUNT - total_sales
    remaining_days = DAYS_IN_MONTH - CURRENT_DAY
    kpi_scalar = {
        "销售目标": TARGET_AMOUNT,
        "总销售额": total_sales,
        "销售达成率": achievement,
        "时间进度": time_progress,
        "达成率-时间进度差": achievement - time_progress,
        "目标缺口": gap,
        "剩余天数": remaining_days,
        "所需日均": gap / remaining_days if remaining_days > 0 else 0,
        "当前日均": total_sales / CURRENT_DAY,
        "总收益": total_return,
        "负收益笔数": int((sales["收益"] < 0).sum()),
        "负收益占比": float((sales["收益"] < 0).mean()),
        "平均收益率_总额": total_return / total_sales if total_sales else 0,
        "平均单笔收益率": float(sales["单笔收益率"].mean()),
    }
    for k, v in kpi_scalar.items():
        report(k, round(v, 4) if isinstance(v, float) else v)
    # 业务解读：达成率 94.34% 略高于时间进度 93.55%，整体进度基本正常，但仍有
    # 约 141 万缺口需在最后 2 天补齐，所需日均（约 70.8 万）低于当前日均（约 81.3 万），
    # 按当前节奏大概率可达标；客户经理应重点维护高价值客群以冲刺缺口。
    print("  [业务解读] 达成率略领先时间进度，按当前日均节奏大概率达标，"
          "但需关注最后两天的冲刺，并向高价值客群倾斜营销资源。")

    section("3. 各维度销售额与笔数分布")
    dist_specs = {
        "风险偏好": (dimension_summary(sales, "风险偏好"), None),
        "品类": (dimension_summary(sales, "品类"), None),
        "学历": (dimension_summary(sales, "学历", EDU_ORDER), EDU_ORDER),
        "年龄": (dimension_summary(sales, "年龄", AGE_ORDER), AGE_ORDER),
        "性别": (dimension_summary(sales, "性别"), None),
        "选择本行原因": (dimension_summary(sales, "选择本行的原因"), None),
        "购买目的": (dimension_summary(sales, "购买目的"), None),
        "家庭年收入": (dimension_summary(sales, "家庭年收入", INCOME_ORDER), INCOME_ORDER),
    }
    kpi = dict(kpi_scalar)
    for name, (tbl, _) in dist_specs.items():
        kpi[name] = tbl
    all_dist = pd.concat([t.assign(维度=n) for n, (t, _) in dist_specs.items()],
                         ignore_index=True)
    all_dist = all_dist[["维度", "类别", "销售额", "笔数", "销售额占比", "笔数占比"]]

    section("4. 关键客群交叉表")
    cross_risk_cat = pd.pivot_table(sales, index="风险偏好", columns="品类",
                                    values="购买金额", aggfunc="sum", fill_value=0)
    cross_age_gender = pd.pivot_table(sales, index="年龄", columns="性别",
                                      values="购买金额", aggfunc="size", fill_value=0)
    cross_income_risk = pd.pivot_table(sales, index="家庭年收入", columns="风险偏好",
                                       values="购买金额", aggfunc="size", fill_value=0)
    kpi["风险品类交叉"] = cross_risk_cat

    section("5. 输出 CSV")
    def unit_of(key):
        if key == "剩余天数":
            return "天"
        if key.endswith("笔数"):
            return "笔"
        if any(s in key for s in ("率", "进度", "占比", "差")):
            return "比例"
        return "元"

    summary_df = pd.DataFrame(
        [{"指标": k, "值": v, "单位": unit_of(k)} for k, v in kpi_scalar.items()]
    )
    save_csv(summary_df, "看板关键指标", HERE)
    save_csv(all_dist, "客群各维度销售额与笔数分布", HERE)
    save_csv(cross_risk_cat.reset_index(), "交叉表_风险偏好_品类_销售额", HERE)
    save_csv(cross_age_gender.reset_index(), "交叉表_年龄_性别_笔数", HERE)
    save_csv(cross_income_risk.reset_index(), "交叉表_家庭年收入_风险_笔数", HERE)

    section("6. 绘制多面板看板")
    draw_dashboard(sales, kpi)
    print("\n全部完成：银行理财销售看板已生成。")


if __name__ == "__main__":
    main()
