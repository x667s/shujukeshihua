# -*- coding: utf-8 -*-
"""商场销售星型维度模型演示：事实表 + 维度表的多维分析。

业务背景：教材第 1 章"维度模型演示"用 商场销售数据表.pbix 展示星型模型。
销售明细（事实表）记录"某日、某城市、某产品"的订单金额与数量；品牌、类别、
商铺城市、产品信息、日期则是围绕事实表的维度表。Power BI 用关系把维度字段
拖到报表做切片/聚合，Python 中用 merge 显式构建同样的星型结构。

数据来源：data/商场销售数据表.xlsx，含 品牌、类别、商铺城市、产品信息表、
产品销售数据表（约 1.3 万行）、日期表 共 6 个工作表。

分析目标：
  1. 以 产品销售数据表 为事实表，按 产品编号 / 日期 / 城市 连接各维度表，
     构建规范化的星型模型（事实 grain = 日 × 城市 × 产品 的订单行）；
  2. 计算品牌、类别、城市、时间（月/季度）四个视角的销售额、销量、毛利；
  3. 输出 品牌×类别 销售额透视表，并绘制多维业务图表。

Power BI/Excel → Python 迁移要点：
  * Power BI 中"事实表 + 维度表"的关系在报表界面拖拽即可切片；pandas 里必须
    先统一连接键的数据类型（本例事实表产品编号是小写 'a001'、维表是大写
    'A001'；事实表金额列名带前导空格），否则关联失败或产生重复行。
  * merge 时校验"维表键唯一"可避免一对多膨胀：本脚本每个维表在连接键上
    都是唯一的，因此 merge 后行数不变（用断言验证）。
  * 时间维度用专门的 日期表（含 年度/季度/月）而不是从订单日期现算，
    与 Power BI 的 CALENDAR 日期表思路一致，便于跨事实表复用。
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

SRC = HERE / "data" / "商场销售数据表.xlsx"


def load_sheets():
    """读取 6 个工作表并统一清洗列名与类型。"""
    section("1. 读取工作簿的 6 张表")
    names = ["品牌", "类别", "商铺城市", "产品信息表", "产品销售数据表", "日期表"]
    sheets = {}
    for name in names:
        df = read_excel(SRC, sheet_name=name)
        df.columns = [str(c).strip() for c in df.columns]  # 去掉 ' 销售单价' 的前导空格
        sheets[name] = df
        report(name, f"{df.shape[0]} 行 × {df.shape[1]} 列")
    return sheets


def build_star_schema(sheets):
    """以销售明细为事实表，连接各维度表，构建星型模型。"""
    section("2. 构建星型模型（事实表 + 5 个维度）")
    brand = sheets["品牌"].copy()
    category = sheets["类别"].copy()
    city = sheets["商铺城市"].copy()
    product = sheets["产品信息表"].copy()
    date_dim = sheets["日期表"].copy()
    fact = sheets["产品销售数据表"].copy()

    # ---- 清洗连接键 ----
    fact["产品编号"] = fact["产品编号"].astype(str).str.strip().str.upper()
    product["产品编号"] = product["产品编号"].astype(str).str.strip().str.upper()
    for col in ["品牌名称", "产品类别", "商铺城市", "产品名称"]:
        if col in fact.columns:
            fact[col] = fact[col].astype(str).str.strip()
        if col in product.columns:
            product[col] = product[col].astype(str).str.strip()
    for col in ["品牌名称", "产品类别", "商铺城市"]:
        if col in brand.columns:
            brand[col] = brand[col].astype(str).str.strip()
        if col in city.columns:
            city[col] = city[col].astype(str).str.strip()
    fact["订单日期"] = pd.to_datetime(fact["订单日期"], errors="coerce")
    date_dim["日期"] = pd.to_datetime(date_dim["日期"], errors="coerce")
    for col in ["销售数量", "销售单价", "销售额"]:
        fact[col] = pd.to_numeric(fact[col], errors="coerce")

    base_rows = len(fact)

    # ---- 维表键唯一性校验（防止一对多连接导致事实行膨胀） ----
    assert product["产品编号"].is_unique, "产品维表 产品编号 不唯一"
    assert date_dim["日期"].is_unique, "日期维表 日期 不唯一"
    assert brand["品牌名称"].is_unique, "品牌维表 品牌名称 不唯一"
    assert city["商铺城市"].is_unique, "城市维表 商铺城市 不唯一"

    # ---- 逐一连接维度：产品 → 品牌/类别（经产品维继承）→ 日期 → 城市 ----
    star = fact.merge(
        product[["产品编号", "采购单价", "销售单价"]]
        .rename(columns={"销售单价": "标准销售单价"}),
        on="产品编号", how="left", validate="many_to_one")
    star = star.merge(brand[["品牌名称", "所属企业"]],
                      on="品牌名称", how="left", validate="many_to_one")
    star = star.merge(category[["产品类别", "类别编号"]],
                      on="产品类别", how="left", validate="many_to_one")
    star = star.merge(date_dim[["日期", "年度", "季度", "月"]],
                      left_on="订单日期", right_on="日期", how="left",
                      validate="many_to_one").drop(columns=["日期"])
    star = star.merge(city[["商铺城市", "城市编码"]],
                      on="商铺城市", how="left", validate="many_to_one")

    assert len(star) == base_rows, f"星型连接后行数变化: {base_rows} -> {len(star)}"
    # 派生度量：毛利（销售额 - 销售数量 × 采购单价）
    star["毛利"] = star["销售额"] - star["销售数量"] * star["采购单价"]
    star["年月"] = star["年度"].astype("Int64").astype(str) + "-" + \
        star["月"].astype("Int64").astype(str).str.zfill(2)
    report("事实表行数(校验后)", f"{len(star):,}")
    report("销售额合计", f"{star['销售额'].sum():,.0f}")
    report("毛利合计", f"{star['毛利'].sum():,.0f}")
    return star


def summarize(star):
    """按品牌/类别/城市/时间四个视角汇总业务指标。"""
    section("3. 多维业务汇总")

    def agg_by(keys):
        out = (star.groupby(keys, dropna=False)
               .agg(销售额=("销售额", "sum"),
                    销售数量=("销售数量", "sum"),
                    毛利=("毛利", "sum"),
                    订单行数=("销售额", "size"))
               .reset_index())
        out["毛利率"] = out["毛利"] / out["销售额"]
        out["销售额占比"] = out["销售额"] / out["销售额"].sum()
        return out.sort_values("销售额", ascending=False)

    brand_sales = agg_by(["品牌名称", "所属企业"])
    category_sales = agg_by(["产品类别"])
    city_sales = agg_by(["商铺城市"])

    month_sales = (star.groupby(["年月", "年度", "季度", "月"], dropna=False)
                   .agg(销售额=("销售额", "sum"),
                        销售数量=("销售数量", "sum"),
                        毛利=("毛利", "sum"))
                   .reset_index().sort_values("年月"))
    month_sales["毛利率"] = month_sales["毛利"] / month_sales["销售额"]
    month_sales["销售额_环比"] = month_sales["销售额"].pct_change()

    quarter_sales = (star.groupby(["年度", "季度"], dropna=False)
                     .agg(销售额=("销售额", "sum"),
                          毛利=("毛利", "sum"))
                     .reset_index().sort_values(["年度", "季度"]))
    quarter_sales["季度标签"] = (quarter_sales["年度"].astype(str) + "Q" +
                               quarter_sales["季度"].astype(str))

    # 透视表：品牌 × 类别 的销售额（对应 Power BI 矩阵视觉对象）
    pivot_brand_category = star.pivot_table(
        index="品牌名称", columns="产品类别", values="销售额",
        aggfunc="sum", fill_value=0, margins=True, margins_name="合计")
    report("品牌 Top1", brand_sales.iloc[0]["品牌名称"])
    report("类别 Top1", category_sales.iloc[0]["产品类别"])
    report("城市 Top1", city_sales.iloc[0]["商铺城市"])
    report("月份数", month_sales["年月"].nunique())
    return (brand_sales, category_sales, city_sales, month_sales,
            quarter_sales, pivot_brand_category)


def make_charts(brand_sales, category_sales, city_sales,
                month_sales, quarter_sales, pivot_brand_category):
    """输出多维业务图表。"""
    section("4. 绘制图表")

    # 图1：品牌销售额与毛利率
    fig, ax1 = plt.subplots(figsize=(8.5, 5))
    b = brand_sales.sort_values("销售额")
    ax1.barh(b["品牌名称"], b["销售额"] / 1e4, color="#377eb8", label="销售额(万元)")
    ax1.set_xlabel("销售额（万元）")
    ax2 = ax1.twiny()
    ax2.plot(b["毛利率"], b["品牌名称"], "o-", color="#e41a1c", label="毛利率")
    ax2.xaxis.set_major_formatter(plt.FuncFormatter(lambda x, _: f"{x:.0%}"))
    ax1.set_title("各品牌销售额与毛利率")
    fig.legend(loc="lower right", bbox_to_anchor=(0.98, 0.02), ncol=2)
    fig.tight_layout(rect=[0, 0.08, 1, 1])
    save_fig(fig, "dim_brand_sales_margin", HERE)
    plt.close(fig)

    # 图2：类别销售额占比
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.pie(category_sales["销售额"], labels=category_sales["产品类别"],
           autopct="%1.1f%%", startangle=90)
    ax.set_title("产品类别销售额占比")
    fig.tight_layout()
    save_fig(fig, "dim_category_share", HERE)
    plt.close(fig)

    # 图3：城市销售额与毛利
    fig, ax = plt.subplots(figsize=(8, 4.5))
    c = city_sales.sort_values("销售额")
    x = np.arange(len(c))
    ax.bar(x - 0.2, c["销售额"] / 1e4, 0.4, label="销售额(万元)", color="#4daf4a")
    ax.bar(x + 0.2, c["毛利"] / 1e4, 0.4, label="毛利(万元)", color="#ff7f00")
    ax.set_xticks(x)
    ax.set_xticklabels(c["商铺城市"])
    ax.set_ylabel("万元")
    ax.set_title("各商铺城市销售额与毛利")
    ax.legend()
    fig.tight_layout()
    save_fig(fig, "dim_city_sales", HERE)
    plt.close(fig)

    # 图4：月度销售趋势（折线 + 环比柱）
    fig, ax1 = plt.subplots(figsize=(11, 5))
    ax1.plot(month_sales["年月"], month_sales["销售额"] / 1e4,
             marker="o", color="#377eb8", label="销售额(万元)")
    ax1.set_ylabel("销售额（万元）")
    ax1.set_title("月度销售额趋势与环比增长率")
    ax1.tick_params(axis="x", rotation=60)
    ax2 = ax1.twinx()
    ax2.bar(month_sales["年月"], month_sales["销售额_环比"].fillna(0) * 100,
            alpha=0.3, color="#e41a1c", label="环比(%)")
    ax2.set_ylabel("环比增长率（%）")
    fig.legend(loc="upper left")
    fig.tight_layout()
    save_fig(fig, "dim_monthly_trend", HERE)
    plt.close(fig)

    # 图5：品牌 × 类别 销售额热力图（矩阵/透视表视觉）
    fig, ax = plt.subplots(figsize=(7, 5))
    pv = pivot_brand_category.drop(index="合计", columns="合计", errors="ignore")
    im = ax.imshow(pv.values / 1e4, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(pv.shape[1]))
    ax.set_xticklabels(pv.columns, rotation=0)
    ax.set_yticks(range(pv.shape[0]))
    ax.set_yticklabels(pv.index)
    for i in range(pv.shape[0]):
        for j in range(pv.shape[1]):
            ax.text(j, i, f"{pv.values[i, j] / 1e4:.0f}",
                    ha="center", va="center", fontsize=9)
    ax.set_title("品牌 × 类别 销售额矩阵（万元）")
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    save_fig(fig, "dim_brand_category_matrix", HERE)
    plt.close(fig)


def main():
    sheets = load_sheets()
    star = build_star_schema(sheets)
    (brand_sales, category_sales, city_sales, month_sales,
     quarter_sales, pivot_brand_category) = summarize(star)

    section("5. 保存结果表")
    save_csv(brand_sales, "dim_sales_by_brand", HERE)
    save_csv(category_sales, "dim_sales_by_category", HERE)
    save_csv(city_sales, "dim_sales_by_city", HERE)
    save_csv(month_sales, "dim_sales_by_month", HERE)
    save_csv(quarter_sales, "dim_sales_by_quarter", HERE)
    save_csv(pivot_brand_category.round(2), "dim_pivot_brand_category", HERE)
    save_csv(star, "dim_star_schema_fact", HERE)

    make_charts(brand_sales, category_sales, city_sales,
                month_sales, quarter_sales, pivot_brand_category)
    section("完成：星型维度模型实验")


if __name__ == "__main__":
    main()
