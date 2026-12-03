# -*- coding: utf-8 -*-
"""从 Excel 表到"数据模型"：星型模型构建与 DAX 风格度量的 pandas 实现。

业务背景：Power BI 的强大之处在于把多张 Excel 表建立关系成为"数据模型"，再用 DAX
          写度量值做动态汇总。教材示例有 1 张事实表（销售业绩表）和 3 张维度表
          （客户/城市/产品），需要建立星型模型并计算总销售额、区域/规模/系列汇总、
          TOP N 排名与占比。
数据来源：chapter02_数据分析方法/data/创建数据模型示例.xlsx（4 个 sheet）。
分析目标：用 pandas merge 搭建星型模型，用 groupby/agg 复现 DAX 度量，输出透视式报表与图表。
Excel/Power BI → Python 迁移要点：
          Power BI 关系视图 → 以业务键 merge（事实表 left join 各维表）；
          DAX 度量 总销售额=SUM(金额) → groupby().sum()；
          DAX TOPN/RANKX → sort_values + rank；
          DAX 占比 DIVIDE(当前, ALL(总)) → 分组和 / 总计；
          透视表 → pivot_table。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import (setup_chinese_font, read_excel, save_fig, save_csv,
                    section, report)

setup_chinese_font()

SRC = HERE / "data" / "创建数据模型示例.xlsx"
AMT = "金额（$M）"   # 事实表中的金额字段（百万美元）


def load_model():
    section("1. 读取事实表与维度表")
    fact = read_excel(SRC, sheet_name="销售业绩表")
    customer = read_excel(SRC, sheet_name="客户信息表")
    city = read_excel(SRC, sheet_name="城市信息表")
    product = read_excel(SRC, sheet_name="产品信息表")
    for name, df in [("销售业绩表(事实)", fact), ("客户信息表", customer),
                     ("城市信息表", city), ("产品信息表", product)]:
        report(f"{name} 行数", len(df))
    return fact, customer, city, product


def build_star(fact, customer, city, product):
    section("2. 建立星型模型（事实表 left join 三张维表）")
    # 维度表按业务键去重，避免一对多 merge 放大事实行
    customer = customer.drop_duplicates(subset=["客户ID"])
    city = city.drop_duplicates(subset=["城市编号"])
    product = product.drop_duplicates(subset=["产品编号"])

    model = fact.merge(customer, on="客户ID", how="left") \
               .merge(city, on="城市编号", how="left") \
               .merge(product, on="产品编号", how="left")
    report("建模后行数", len(model))
    report("关联缺失(客户/城市/产品)",
           f"{model['客户名称'].isna().sum()} / {model['城市名'].isna().sum()} / {model['产品'].isna().sum()}")
    save_csv(model, "exp11_星型模型明细", HERE)
    return model


def dax_measures(model):
    section("3. DAX 风格度量：总销售额 / 分组汇总 / TOP N / 占比")
    total = model[AMT].sum()
    report("总销售额($M)", round(total, 2))

    # 度量：总销售额 = SUM(销售业绩表[金额])
    def agg_by(dim):
        return (model.groupby(dim, as_index=False)[AMT]
                .sum().rename(columns={AMT: "总销售额"})
                .sort_values("总销售额", ascending=False))

    by_region = agg_by("区域名")
    by_scale = agg_by("企业规模")
    by_series = agg_by("产品系列")
    by_type = agg_by("产品类型")

    # 占比：DIVIDE(当前销售额, 全部销售额)
    for frame in (by_region, by_scale, by_series, by_type):
        frame["占比"] = frame["总销售额"] / total
        frame["占比"] = frame["占比"].round(4)

    # 透视式报表：区域 × 产品系列
    pivot = pd.pivot_table(model, index="区域名", columns="产品系列",
                           values=AMT, aggfunc="sum", fill_value=0).round(2)
    pivot["合计"] = pivot.sum(axis=1).round(2)

    # TOP N：RANKX + TOPN（按客户汇总）
    top_customer = (model.groupby(["客户ID", "客户名称"], as_index=False)[AMT]
                    .sum().rename(columns={AMT: "总销售额"}))
    top_customer = top_customer.sort_values("总销售额", ascending=False).head(10).reset_index(drop=True)
    top_customer.insert(0, "排名", top_customer.index + 1)
    top_customer["占比"] = (top_customer["总销售额"] / total).round(4)

    for name, frame in [("按区域", by_region), ("按企业规模", by_scale),
                        ("按产品系列", by_series), ("按产品类型", by_type)]:
        save_csv(frame, f"exp11_{name}汇总", HERE)
    save_csv(pivot.reset_index(), "exp11_透视_区域x产品系列", HERE)
    save_csv(top_customer, "exp11_TOP10客户", HERE)

    print("\n按区域汇总:")
    print(by_region.to_string(index=False))
    print("\nTOP10 客户:")
    print(top_customer.head(5).to_string(index=False))
    return total, by_region, by_scale, by_series, by_type, pivot, top_customer


def make_dashboard(by_region, by_scale, by_series, by_type, top_customer):
    section("4. 绘制销售分析仪表盘")
    fig, axes = plt.subplots(2, 3, figsize=(17, 10))
    fig.suptitle("创建数据模型 · 销售分析仪表盘", fontsize=16, fontweight="bold")

    by_region.plot(kind="bar", x="区域名", y="总销售额", ax=axes[0, 0],
                   color="#4C72B0", legend=False)
    axes[0, 0].set_title("按区域销售额")
    axes[0, 0].tick_params(axis="x", rotation=0)

    axes[0, 1].pie(by_series["总销售额"], labels=by_series["产品系列"],
                   autopct="%1.1f%%", startangle=90, textprops={"fontsize": 8})
    axes[0, 1].set_title("按产品系列占比")

    by_scale.plot(kind="bar", x="企业规模", y="总销售额", ax=axes[0, 2],
                  color="#55A868", legend=False)
    axes[0, 2].set_title("按企业规模销售额")

    by_type.plot(kind="bar", x="产品类型", y="总销售额", ax=axes[1, 0],
                 color="#DD8452", legend=False)
    axes[1, 0].set_title("按产品类型销售额")
    axes[1, 0].tick_params(axis="x", rotation=20)

    top10 = top_customer.sort_values("总销售额")
    axes[1, 1].barh(top10["客户名称"], top10["总销售额"], color="#8172B3")
    axes[1, 1].set_title("TOP10 客户销售额")
    axes[1, 1].tick_params(axis="y", labelsize=8)

    axes[1, 2].barh(by_region["区域名"], by_region["占比"] * 100, color="#C44E52")
    axes[1, 2].set_title("各区域销售额占比(%)")

    fig.tight_layout(rect=[0, 0, 1, .96])
    save_fig(fig, "exp11_销售分析仪表盘", HERE)
    plt.close(fig)


def main():
    fact, customer, city, product = load_model()
    model = build_star(fact, customer, city, product)
    total, by_region, by_scale, by_series, by_type, pivot, top = dax_measures(model)
    make_dashboard(by_region, by_scale, by_series, by_type, top)

    section("完成")
    report("总销售额($M)", round(total, 2))
    report("区域数", len(by_region))
    print("  已输出星型模型明细、4 份分组汇总、透视表、TOP10 客户与仪表盘图。")


if __name__ == "__main__":
    main()
