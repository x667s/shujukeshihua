# -*- coding: utf-8 -*-
"""同期群分析（Cohort Analysis）：按注册日/周构建同期群并计算留存率矩阵。

业务背景：产品运营需要回答"不同时间注册的新用户，后续留存表现如何"。把用户按注册日期
          （或注册周）划分为同期群，观察各同期群在注册后第 N 天的登录留存比例，
          同时观察每日新增用户与活跃用户的趋势，从而评估获客质量与产品粘性。
数据来源：data/1-4同期群分析.xlsx 的"用户登录明细"工作表
          （用户编号、注册日期、登录时点；注册日期集中在 2020-07-01 ~ 07-09）。
分析目标：① 以注册日为同期群，计算"第 N 日留存率 = 第 N 日留存用户数 / 新增用户数"，
          输出留存矩阵并用 seaborn 热力图展示；② 补充按注册周的留存矩阵；
          ③ 绘制每日新增用户数、活跃用户数趋势及新增环比增长率。
Excel/Power BI → Python 迁移要点：Power BI 中用 DATEDIFF 计算"第几日"，再用矩阵视觉对象
          （行=注册日期、列=第几日、值=去重用户数/新增用户数）得到留存表；
          Python 中用 pivot_table + seaborn.heatmap 还原矩阵，用 groupby 得到每日趋势。
"""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import seaborn as sns

from common import (setup_chinese_font, read_csv, read_excel, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()


def load_and_clean():
    """读取登录明细并清洗：日期解析、剔除无效记录、计算登录日期与留存天数。"""
    df = read_excel(HERE / "data" / "1-4同期群分析.xlsx", sheet_name="用户登录明细")
    df["注册日期"] = pd.to_datetime(df["注册日期"], errors="coerce").dt.normalize()
    df["登录日期"] = pd.to_datetime(df["登录时点"], errors="coerce").dt.normalize()
    before = len(df)
    df = df.dropna(subset=["用户编号", "注册日期", "登录日期"])
    df = df[df["登录日期"] >= df["注册日期"]]
    if len(df) < before:
        print(f"  [清洗] 剔除 {before - len(df)} 条日期缺失或登录早于注册的脏记录")
    df["注册周"] = df["注册日期"].dt.to_period("W").apply(lambda p: p.start_time)
    df["注册月"] = df["注册日期"].dt.to_period("M").dt.to_timestamp()
    df["留存天数"] = (df["登录日期"] - df["注册日期"]).dt.days
    return df


def build_retention(df, cohort_col, label):
    """构建留存矩阵：行=同期群，列=第N日，值=留存用户数/新增用户数。"""
    cohort_sizes = df.groupby(cohort_col)["用户编号"].nunique().rename("新增用户数")
    retained = (df.groupby([cohort_col, "留存天数"])["用户编号"]
                  .nunique().unstack(fill_value=0))
    retained = retained.reindex(columns=range(0, retained.columns.max() + 1), fill_value=0)
    matrix = retained.div(cohort_sizes, axis=0)  # 留存率 = 留存用户数 / 新增用户数
    matrix.index.name = label
    matrix.columns = [f"第{c}日" for c in range(matrix.shape[1])]
    counts = pd.DataFrame({"新增用户数": cohort_sizes})
    return matrix, counts


def plot_heatmap(matrix, label):
    """seaborn 热力图展示留存率矩阵。"""
    ncol = matrix.shape[1]
    fig, ax = plt.subplots(figsize=(max(12, ncol * 0.62), max(3.5, matrix.shape[0] * 0.6 + 1.5)))
    data = matrix.copy()
    data.index = [d.strftime("%Y-%m-%d") for d in data.index]
    sns.heatmap(data, annot=True, fmt=".0%", cmap="YlGnBu", vmin=0, vmax=1,
                linewidths=0.4, linecolor="white", ax=ax,
                cbar_kws={"label": "留存率"}, annot_kws={"size": 6})
    ax.set_title(f"同期群留存率矩阵（按{label}）— 第 N 日留存率")
    ax.set_xlabel("注册后第 N 日")
    ax.set_ylabel(label)
    plt.setp(ax.get_xticklabels(), rotation=45, ha="right", fontsize=7)
    ax.tick_params(axis="y", labelsize=8)
    fig.tight_layout()
    save_fig(fig, f"exp04_留存热力图_按{label}", HERE)
    plt.close(fig)


def plot_trends(new_users, active_users):
    """绘制新增用户与活跃用户趋势，以及新增用户环比增长率。"""
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    ax1.plot(new_users.index, new_users["新增用户数"], "o-", color="#2980b9",
             label="新增用户数")
    ax1.plot(active_users.index, active_users["活跃用户数"], "s-", color="#e67e22",
             label="活跃用户数")
    ax1.set_title("每日新增用户与活跃用户趋势")
    ax1.set_ylabel("用户数")
    ax1.legend()
    ax1.grid(alpha=0.3)

    growth = new_users["新增用户数"].pct_change()
    ax2.bar(growth.index, growth.values * 100, color="#16a085", alpha=0.8)
    ax2.set_title("每日新增用户环比增长率")
    ax2.set_ylabel("环比增长率 (%)")
    ax2.grid(axis="y", alpha=0.3)
    ax2.axhline(0, color="gray", lw=0.8)

    ax2.set_xlabel("日期")
    fig.autofmt_xdate(rotation=45)
    fig.tight_layout()
    save_fig(fig, "exp04_新增与活跃用户趋势", HERE)
    plt.close(fig)


def main():
    section("实验4 同期群分析")
    df = load_and_clean()
    report("有效登录记录数", len(df))
    report("注册用户数(唯一)", df["用户编号"].nunique())
    report("注册日期范围", f"{df['注册日期'].min():%Y-%m-%d} ~ {df['注册日期'].max():%Y-%m-%d}")
    report("登录日期范围", f"{df['登录日期'].min():%Y-%m-%d} ~ {df['登录日期'].max():%Y-%m-%d}")
    report("注册月份数（数据仅覆盖单月，故以日/周为主粒度）", df["注册月"].nunique())

    # 1) 主粒度：按注册日
    daily_matrix, daily_counts = build_retention(df, "注册日期", "注册日期")
    report("按注册日的同期群数", len(daily_matrix))
    report("留存观察天数", daily_matrix.shape[1])
    section("按注册日的留存矩阵（前5个同期群 × 前8日）")
    print(daily_matrix.iloc[:5, :8].to_string())

    # 2) 按注册周
    weekly_matrix, weekly_counts = build_retention(df, "注册周", "注册周")
    report("按注册周的同期群数", len(weekly_matrix))

    # 3) 每日新增 / 活跃用户趋势
    new_users = daily_counts  # 各注册日新增用户数
    active_users = (df.groupby("登录日期")["用户编号"].nunique()
                    .rename("活跃用户数").to_frame())
    new_users["环比增长"] = new_users["新增用户数"].pct_change()

    # 输出：留存率矩阵 + 留存人数矩阵 + 趋势表
    save_csv(daily_matrix.reset_index(), "exp04_按注册日留存率矩阵", HERE)
    retained_cnt = (df.groupby(["注册日期", "留存天数"])["用户编号"].nunique()
                    .unstack(fill_value=0)
                    .reindex(columns=range(0, daily_matrix.shape[1]), fill_value=0))
    retained_cnt.columns = [f"第{c}日" for c in range(retained_cnt.shape[1])]
    save_csv(retained_cnt.reset_index(), "exp04_按注册日留存人数矩阵", HERE)
    save_csv(weekly_matrix.reset_index(), "exp04_按注册周留存率矩阵", HERE)

    trend = new_users.join(active_users, how="outer")
    save_csv(trend.reset_index().rename(columns={"index": "日期"}),
             "exp04_新增与活跃用户趋势", HERE)

    plot_heatmap(daily_matrix, "注册日期")
    plot_trends(new_users, active_users)
    print("\n实验4 完成。")


if __name__ == "__main__":
    main()
