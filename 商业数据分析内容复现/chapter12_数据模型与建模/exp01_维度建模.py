# -*- coding: utf-8 -*-
"""维度建模演练：星型/雪花模型、粒度、SCD Type 2 与立方体聚合。

业务背景：教材第12章为阿里云《数据中台零售数据模型白皮书》。维度建模
          (Kimball) 把业务过程建模为"事实表 + 一致维度"，支持星型模型
          (事实直接连维度) 与雪花模型 (维度再规范化分层)，并通过 SCD 处理
          维度属性随时间变化，通过上卷 (roll-up)/下钻支持多维分析 (Cube)。
数据来源：data/shared/sale.csv（GBK，year/market/sale/profit，年度-地区
          销售额与利润）；产品维/客户维在本数据集中不适用，故以生成器构造
          小型 SCD2 维度历史演示；亦可对接 data/shared/bank/ 的零售客户数据。
分析目标：1) 声明事实表粒度；2) 构建事实表 + 时间维/地区维；
          3) 对比星型 vs 雪花；4) 实现 SCD Type 2 维度历史；
          5) groupby + pivot 立方体上卷；6) 输出建模表 CSV 与星型模式图。
Power BI/WPS → Python 迁移要点：
          PowerBI 手工建关系模型；Python 用代理键 (surrogate key) 显式构造
          维度与事实，便于版本控制、SCD 审计与自动化建模。
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import (setup_chinese_font, read_csv, save_fig, save_csv,
                    section, report)
setup_chinese_font()

DATA = HERE.parent / "data" / "shared" / "sale.csv"


def build_star(sale):
    """构建星型模型：事实表 + 时间维 + 地区维（含大区，用于雪花对比）。"""
    sale = sale.dropna(subset=["year", "market"]).copy()
    sale["year"] = pd.to_numeric(sale["year"], errors="coerce").astype("Int64")
    for c in ["sale", "profit"]:
        sale[c] = pd.to_numeric(sale[c], errors="coerce")
    sale = sale.dropna(subset=["year", "sale", "profit"])

    # 时间维（年粒度）
    dim_time = pd.DataFrame({"year": sorted(sale["year"].unique())})
    dim_time["year_key"] = dim_time["year"].astype(str)
    dim_time[" decade"] = (dim_time["year"] // 10 * 10).astype(int)
    dim_time.columns = [c.strip() for c in dim_time.columns]

    # 地区维：把市场映射到大区（雪花分层依据）
    region_group = {"东": "东部大区", "南": "南部大区", "西": "西部大区", "北": "北部大区"}
    dim_market = pd.DataFrame({"market": sorted(sale["market"].unique())})
    dim_market["market_key"] = ["M" + str(i + 1).zfill(3) for i in range(len(dim_market))]
    dim_market["大区"] = dim_market["market"].map(region_group).fillna("其他大区")

    fact = sale.merge(dim_time[["year", "year_key"]], on="year", how="left")
    fact = fact.merge(dim_market[["market", "market_key"]], on="market", how="left")
    fact = fact[["year_key", "market_key", "sale", "profit"]].copy()
    fact.insert(0, "sales_id", range(1, len(fact) + 1))
    return fact, dim_time, dim_market


def build_snowflake(dim_market):
    """雪花模型：把 dim_market 的"大区"属性拆成独立的大区维。"""
    dim_region = dim_market[["大区"]].drop_duplicates().reset_index(drop=True)
    dim_region["region_key"] = ["R" + str(i + 1).zfill(3) for i in range(len(dim_region))]
    dim_market_sf = dim_market.merge(dim_region, on="大区", how="left")
    return dim_market_sf, dim_region


def build_scd2():
    """生成 SCD Type 2 地区维历史：市场负责人变更产生两条带生效期的记录。"""
    history = pd.DataFrame([
        {"market_key": "M001", "market": "东", "manager": "张经理", "valid_from": "2010-01-01", "valid_to": "2011-06-30", "is_current": "N"},
        {"market_key": "M001", "market": "东", "manager": "李经理", "valid_from": "2011-07-01", "valid_to": "9999-12-31", "is_current": "Y"},
        {"market_key": "M002", "market": "南", "manager": "王经理", "valid_from": "2010-01-01", "valid_to": "9999-12-31", "is_current": "Y"},
    ])
    history["valid_from"] = pd.to_datetime(history["valid_from"])
    history["valid_to"] = pd.to_datetime(history["valid_to"])
    history["row_sk"] = range(1, len(history) + 1)  # 代理键
    return history


def draw_star_schema(fact, dim_time, dim_market):
    """用 matplotlib 绘制星型模式图（事实表居中，维度框围绕并连线）。"""
    fig, ax = plt.subplots(figsize=(12, 7))
    ax.set_xlim(0, 12); ax.set_ylim(0, 8); ax.axis("off")
    ax.set_title("星型模型（Star Schema）示意图", fontsize=15, fontweight="bold")

    def box(x, y, w, h, title, lines, fc):
        rect = FancyBboxPatch((x, y), w, h,
                              boxstyle="round,pad=0.02,rounding_size=0.08",
                              linewidth=1.6, edgecolor="#333", facecolor=fc)
        ax.add_patch(rect)
        ax.text(x + w / 2, y + h - 0.28, title, ha="center", va="center",
                fontsize=10, fontweight="bold")
        for i, ln in enumerate(lines):
            ax.text(x + 0.12, y + h - 0.6 - i * 0.28, "· " + ln,
                    ha="left", va="center", fontsize=8)

    # 事实表居中
    fx, fy, fw, fh = 4.3, 2.9, 3.4, 2.2
    box(fx, fy, fw, fh, "fact_sales（事实表）",
        ["sales_id (PK)", "year_key (FK)", "market_key (FK)",
         "sale / profit (度量)"], "#ffd966")
    # 时间维
    tx, ty, tw, th = 4.4, 6.2, 3.2, 1.3
    box(tx, ty, tw, th, "dim_time（时间维）",
        ["year_key (PK)", "year / decade"], "#9fc5e8")
    # 地区维
    mx, my, mw, mh = 0.4, 2.9, 3.0, 1.8
    box(mx, my, mw, mh, "dim_market（地区维）",
        ["market_key (PK)", "market / 大区"], "#b6d7a8")
    # 一个补充一致维度示意（产品维，本数据不适用但展示 conformed dim 概念）
    px, py, pw, ph = 8.6, 2.9, 3.0, 1.8
    box(px, py, pw, ph, "dim_product（产品维·示意）",
        ["product_key (PK)", "product / category"], "#d9b3ff")
    # 客户维示意
    cx, cy, cw, ch = 4.3, 0.3, 3.4, 1.4
    box(cx, cy, cw, ch, "dim_customer（客户维·示意）",
        ["customer_key (PK)", "customer / segment"], "#f6b26b")

    # 连线
    for x1, y1, x2, y2 in [
        (tx + tw / 2, ty, fx + fw / 2, fy + fh),
        (mx + mw, my + mh / 2, fx, fy + fh / 2),
        (px, py + ph / 2, fx + fw, fy + fh / 2),
        (cx + cw / 2, cy + ch, fx + fw / 2, fy),
    ]:
        ax.plot([x1, x2], [y1, y2], color="#666", lw=1.6, zorder=0)

    fig.tight_layout()
    save_fig(fig, "exp01_星型模型图", HERE)
    plt.close(fig)


def main():
    section("第12章 exp01：维度建模（星型/雪花/SCD2/Cube）")
    sale = read_csv(DATA)
    report("原始销售数据行数", len(sale))
    report("字段", list(sale.columns))

    section("1. 粒度声明（Granularity）")
    report("事实表粒度", "每一行 = 一个(年份 × 市场)组合的销售额与利润汇总")
    report("业务过程", "年度地区销售")

    section("2. 构建星型模型")
    fact, dim_time, dim_market = build_star(sale)
    report("事实表行数", len(fact))
    report("时间维行数", len(dim_time))
    report("地区维行数", len(dim_market))
    print("fact_sales 样例:\n", fact.head(6).to_string(index=False))
    save_csv(fact, "exp01_fact_sales", HERE)
    save_csv(dim_time, "exp01_dim_time", HERE)
    save_csv(dim_market, "exp01_dim_market", HERE)

    section("3. 星型 vs 雪花模型对比")
    sf_market, sf_region = build_snowflake(dim_market)
    report("雪花：大区维行数", len(sf_region))
    report("雪花：地区维列数", sf_market.shape[1])
    report("对比结论", "星型=维度反范式(查询快)；雪花=维度规范化(省存储, 需多表JOIN)")
    save_csv(sf_market, "exp01_snowflake_dim_market", HERE)
    save_csv(sf_region, "exp01_dim_region", HERE)

    section("4. SCD Type 2 缓慢变化维示例")
    scd2 = build_scd2()
    report("SCD2 记录数", len(scd2))
    report("当前有效记录", int((scd2["is_current"] == "Y").sum()))
    print(scd2.to_string(index=False))
    save_csv(scd2, "exp01_dim_market_scd2", HERE)

    section("5. Cube 立方体上卷（groupby + pivot）")
    cube = fact.merge(dim_market[["market_key", "market", "大区"]], on="market_key")
    cube = cube.merge(dim_time[["year_key", "year"]], on="year_key")
    rollup = cube.groupby(["year", "大区"], as_index=False).agg(
        sale=("sale", "sum"), profit=("profit", "sum"))
    report("上卷后行数", len(rollup))
    save_csv(rollup, "exp01_cube_rollup", HERE)
    pivot = cube.pivot_table(index="year", columns="market",
                             values="sale", aggfunc="sum", fill_value=0, margins=True,
                             margins_name="合计")
    print("销售额 Cube（行=年, 列=市场）:\n", pivot)
    save_csv(pivot.reset_index(), "exp01_cube_pivot", HERE)
    fig, ax = plt.subplots(figsize=(8, 4))
    mat = pivot.drop(index="合计", columns="合计").values
    im = ax.imshow(mat, cmap="YlGnBu", aspect="auto")
    ax.set_xticks(range(len(pivot.columns) - 1)); ax.set_xticklabels(pivot.columns[:-1])
    ax.set_yticks(range(len(pivot.index) - 1)); ax.set_yticklabels(pivot.index[:-1])
    ax.set_xlabel("市场"); ax.set_ylabel("年份"); ax.set_title("销售额 Cube 热力图（上卷结果）")
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            ax.text(j, i, f"{mat[i,j]:.0f}", ha="center", va="center", fontsize=8)
    fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout()
    save_fig(fig, "exp01_Cube热力图", HERE)
    plt.close(fig)

    section("6. 绘制星型模式图")
    draw_star_schema(fact, dim_time, dim_market)

    section("完成")
    report("输出", "事实/维表/SCD2/Cube CSV + 星型模式图 + Cube 热力图")


if __name__ == "__main__":
    main()
