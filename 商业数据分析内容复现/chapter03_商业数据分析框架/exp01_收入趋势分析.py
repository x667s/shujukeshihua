# -*- coding: utf-8 -*-
"""收入趋势分析：搭建分析基础，逐层计算同比/环比/季节性/省份贡献。

业务背景：教材第 3 章"商业数据分析框架"案例 1。面对一张按 年份×月份×省份
汇总的销售额流水，分析框架强调"先搭基础、再做对比、最后归因"：先把原始数据
聚合成可复用的年度/月度/省级分析底表，再计算增长、季节性结构与贡献度。

数据来源：data/收入趋势_原始数据.xlsx（订单年份、订单月份、销售省份、销售额，
1187 行，覆盖 2017—2020 年、31 个省份）。

分析目标：
  1. 分析基础：年度、月度、省份三张汇总底表；
  2. 增长分析：年度同比(YoY)、月度环比(MoM)、同月同比；
  3. 季节性：各月平均销售额与季节指数（识别淡旺季）；
  4. 省份贡献：Top 省份、帕累托累计占比、对 2017→2020 总增长的贡献。

Power BI/Excel → Python 迁移要点：
  * 教材在 Excel"准备区"用数据透视表生成年度/月度汇总，再在报表界面做折线图；
    pandas 用 groupby + pct_change 直接生成同样的底表，逻辑可复用、可自动化。
  * 同比(与去年同月比)和环比(与上月比)在 Power BI 需用 DATEADD / SAMEPERIODLASTYEAR
    时间智能函数；pandas 中显式按 (年份,月份) 对齐，口径更透明。
  * 省份贡献用"增量占比"而非"存量占比"，回应框架中"找驱动因素"的归因思想。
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

SRC = HERE / "data" / "收入趋势_原始数据.xlsx"


def load_data():
    """读取并校验原始销售流水。"""
    section("1. 读取原始数据并搭建分析基础")
    df = read_excel(SRC)
    df.columns = [str(c).strip() for c in df.columns]
    for col in ["订单年份", "订单月份", "销售额"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["销售省份"] = df["销售省份"].astype(str).str.strip()
    df = df.dropna(subset=["订单年份", "订单月份", "销售额"])
    df["订单年份"] = df["订单年份"].astype(int)
    df["订单月份"] = df["订单月份"].astype(int)
    df["年月"] = (df["订单年份"].astype(str) + "-" +
                 df["订单月份"].astype(str).str.zfill(2))
    report("原始行数", len(df))
    report("年份范围", f"{df['订单年份'].min()}—{df['订单年份'].max()}")
    report("省份数", df["销售省份"].nunique())
    report("销售额合计", f"{df['销售额'].sum():,.0f}")
    return df


def build_foundations(df):
    """年度 / 月度 / 省份 三张分析底表。"""
    section("2. 分析基础：年度、月度、省份汇总底表")
    yearly = (df.groupby("订单年份")
              .agg(销售额=("销售额", "sum"), 订单行数=("销售额", "size"))
              .reset_index().sort_values("订单年份"))
    yearly["同比增速"] = yearly["销售额"].pct_change()
    yearly["占比"] = yearly["销售额"] / yearly["销售额"].sum()

    monthly = (df.groupby(["年月", "订单年份", "订单月份"])
               .agg(销售额=("销售额", "sum"))
               .reset_index().sort_values("年月").reset_index(drop=True))
    monthly["环比增速"] = monthly["销售额"].pct_change()
    # 同月同比：与上一年同月对齐
    prev_year = monthly[["订单年份", "订单月份", "销售额"]].copy()
    prev_year["订单年份"] = prev_year["订单年份"] + 1
    prev_year = prev_year.rename(columns={"销售额": "去年同月销售额"})
    monthly = monthly.merge(prev_year, on=["订单年份", "订单月份"], how="left")
    monthly["同比增速"] = monthly["销售额"] / monthly["去年同月销售额"] - 1
    monthly["12月移动平均"] = monthly["销售额"].rolling(12, min_periods=6).mean()

    province = (df.groupby("销售省份")
                .agg(销售额=("销售额", "sum"), 订单行数=("销售额", "size"))
                .reset_index().sort_values("销售额", ascending=False))
    province["占比"] = province["销售额"] / province["销售额"].sum()
    province["累计占比"] = province["占比"].cumsum()

    report("年度销售额", yearly.set_index("订单年份")["销售额"].to_dict())
    return yearly, monthly, province


def seasonality(df):
    """按月份计算季节性指数：各月均值 / 全部月份均值。"""
    section("3. 季节性分析（淡旺季识别）")
    month_avg = (df.groupby("订单月份")["销售额"].mean()
                 .rename("月均销售额").reset_index())
    overall = df["销售额"].mean()
    month_avg["季节指数"] = month_avg["月均销售额"] / overall
    month_avg["旺季标记"] = np.where(month_avg["季节指数"] >= 1, "旺季", "淡季")
    report("最强旺季(月份)", int(month_avg.loc[month_avg["季节指数"].idxmax(), "订单月份"]))
    report("最淡月份", int(month_avg.loc[month_avg["季节指数"].idxmin(), "订单月份"]))
    return month_avg


def province_contribution(df, yearly):
    """省份对 2017→2020 总增长的贡献（增量口径）。"""
    section("4. 省份增长贡献归因")
    first_year, last_year = int(yearly["订单年份"].min()), int(yearly["订单年份"].max())
    pv = (df.pivot_table(index="销售省份", columns="订单年份",
                         values="销售额", aggfunc="sum", fill_value=0))
    for y in [first_year, last_year]:
        if y not in pv.columns:
            pv[y] = 0
    contrib = pd.DataFrame({
        "销售省份": pv.index,
        f"{first_year}年销售额": pv[first_year].values,
        f"{last_year}年销售额": pv[last_year].values,
    })
    contrib["销售额增量"] = (contrib[f"{last_year}年销售额"] -
                            contrib[f"{first_year}年销售额"])
    total_delta = contrib["销售额增量"].sum()
    contrib["增长贡献率"] = contrib["销售额增量"] / total_delta
    contrib = contrib.sort_values("销售额增量", ascending=False).reset_index(drop=True)
    report("总增长额", f"{total_delta:,.0f}")
    report("贡献最大省份", contrib.iloc[0]["销售省份"])
    return contrib


def make_charts(yearly, monthly, province, month_avg, contrib):
    """输出趋势与结构图表。"""
    section("5. 绘制图表")

    # 图1：年度销售额 + 同比增速
    fig, ax1 = plt.subplots(figsize=(8.5, 5))
    ax1.bar(yearly["订单年份"].astype(str), yearly["销售额"] / 1e4,
            color="#377eb8", alpha=0.85, label="销售额(万元)")
    ax1.set_ylabel("销售额（万元）")
    ax2 = ax1.twinx()
    ax2.plot(yearly["订单年份"].astype(str), yearly["同比增速"] * 100,
             "o-", color="#e41a1c", label="同比增速(%)")
    ax2.set_ylabel("同比增速（%）")
    ax1.set_title("年度销售额与同比增速")
    fig.legend(loc="upper left")
    fig.tight_layout()
    save_fig(fig, "rev_yearly_yoy", HERE)
    plt.close(fig)

    # 图2：月度销售额时间序列 + 12 月移动平均
    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(monthly["年月"], monthly["销售额"] / 1e4,
            color="#377eb8", lw=1.2, label="月度销售额")
    ax.plot(monthly["年月"], monthly["12月移动平均"] / 1e4,
            color="#e41a1c", lw=2, label="12月移动平均")
    ax.set_ylabel("销售额（万元）")
    ax.set_title("月度销售额趋势")
    ax.tick_params(axis="x", rotation=60, labelsize=8)
    ax.legend()
    fig.tight_layout()
    save_fig(fig, "rev_monthly_trend", HERE)
    plt.close(fig)

    # 图3：季节指数
    fig, ax = plt.subplots(figsize=(9, 4.5))
    colors = ["#4daf4a" if v >= 1 else "#984ea3" for v in month_avg["季节指数"]]
    ax.bar(month_avg["订单月份"], month_avg["季节指数"], color=colors)
    ax.axhline(1.0, color="gray", ls="--", lw=1)
    ax.set_xticks(month_avg["订单月份"])
    ax.set_xlabel("月份")
    ax.set_ylabel("季节指数（1=全年月均）")
    ax.set_title("月度季节性指数（绿色=旺季，紫色=淡季）")
    fig.tight_layout()
    save_fig(fig, "rev_seasonality", HERE)
    plt.close(fig)

    # 图4：省份销售额 Top10 + 帕累托累计占比
    top = province.head(10).sort_values("销售额")
    fig, ax1 = plt.subplots(figsize=(9.5, 5))
    ax1.barh(top["销售省份"], top["销售额"] / 1e4, color="#377eb8")
    ax1.set_xlabel("销售额（万元）")
    ax2 = ax1.twiny()
    ax2.plot(province.head(10)["累计占比"], province.head(10)["销售省份"],
             "o-", color="#e41a1c")
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    ax1.set_title("销售额 Top10 省份与累计占比（帕累托）")
    fig.tight_layout()
    save_fig(fig, "rev_province_pareto", HERE)
    plt.close(fig)

    # 图5：省份对总增长的贡献 Top/Bottom
    c = pd.concat([contrib.head(8), contrib.tail(5)]).drop_duplicates()
    c = c.sort_values("销售额增量")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    colors = ["#4daf4a" if v >= 0 else "#e41a1c" for v in c["销售额增量"]]
    ax.barh(c["销售省份"], c["销售额增量"] / 1e4, color=colors)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("销售额增量（万元，正=增长 负=下滑）")
    ax.set_title("省份对总增长的贡献（2017→2020）")
    fig.tight_layout()
    save_fig(fig, "rev_province_contribution", HERE)
    plt.close(fig)


def main():
    df = load_data()
    yearly, monthly, province = build_foundations(df)
    month_avg = seasonality(df)
    contrib = province_contribution(df, yearly)

    section("6. 保存结果表")
    save_csv(yearly, "rev_yearly_summary", HERE)
    save_csv(monthly, "rev_monthly_summary", HERE)
    save_csv(province, "rev_province_summary", HERE)
    save_csv(month_avg, "rev_seasonality", HERE)
    save_csv(contrib, "rev_province_contribution", HERE)

    make_charts(yearly, monthly, province, month_avg, contrib)
    section("完成：收入趋势分析实验")


if __name__ == "__main__":
    main()
