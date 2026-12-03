# -*- coding: utf-8 -*-
"""Power BI 案例1：分省销售分析（多表关联 + KPI 仪表盘）。

业务背景：某零食连锁企业按"订单→订单明细→商品→商品类别"以及"订单→雇员"组织数据，
          需要从省份、商品类别、雇员、时间四个视角分析销售额、成本与利润。
数据来源：chapter02_数据分析方法/data/ 下
          案例1_订单表.csv(GBK)、案例1_订单表明细表.csv(GBK)、
          案例1_商品表.csv(utf-8)、案例1_商品类型表.csv(utf-8)、案例1_雇员表.csv(utf-8)。
分析目标：复现 Power BI 案例1 的多表关系建模与按省份/类别/雇员/时间的汇总分析，
          输出 KPI 仪表盘与汇总 CSV。
Excel/Power BI → Python 迁移要点：
          Power BI"管理关系"→ pandas merge（注意明细表中"产口ID"为"产品ID"的笔误）；
          DAX 计算列 利润=销售金额-销售成本 → 向量化相减；
          切片器/视觉对象 → groupby 汇总 + matplotlib 子图；
          日期表派生 年/月 → pd.to_datetime + .dt。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from common import (setup_chinese_font, read_csv, save_fig, save_csv,
                    section, report)

setup_chinese_font()

D = HERE / "data"


def load_tables():
    section("1. 读取 5 张业务表")
    tabs = {
        "订单": read_csv(D / "案例1_订单表.csv"),
        "明细": read_csv(D / "案例1_订单表明细表.csv"),
        "商品": read_csv(D / "案例1_商品表.csv"),
        "类别": read_csv(D / "案例1_商品类型表.csv"),
        "雇员": read_csv(D / "案例1_雇员表.csv"),
    }
    for name, t in tabs.items():
        report(f"{name}表", f"{len(t)} 行 / 列 {list(t.columns)}")
    return tabs


def build_fact(tabs):
    section("2. 建立关系并生成销售事实明细")
    order, detail = tabs["订单"].copy(), tabs["明细"].copy()
    product, cat, emp = tabs["商品"].copy(), tabs["类别"].copy(), tabs["雇员"].copy()

    # 明细表列名"产口ID"是教材笔误，等价于商品表 ProductID
    detail = detail.rename(columns={"订单ID": "OrderID", "产口ID": "ProductID"})
    order["OrderDate"] = pd.to_datetime(order["OrderDate"], errors="coerce")
    # 逐层关联：明细→订单→雇员；明细→商品→类别
    fact = detail.merge(order, on="OrderID", how="left") \
                 .merge(emp, on="EmployeeID", how="left") \
                 .merge(product, on="ProductID", how="left") \
                 .merge(cat, on="CategoryID", how="left", suffixes=("", "_类别"))
    for c in ["销售金额", "销售成本"]:
        fact[c] = pd.to_numeric(fact[c], errors="coerce").fillna(0)
    fact["利润"] = fact["销售金额"] - fact["销售成本"]
    fact["年月"] = fact["OrderDate"].dt.to_period("M").astype(str)
    report("关联后明细行数", len(fact))
    report("类别匹配缺失", int(fact["CategoryName"].isna().sum()))
    missing_emp = int(fact["FullName"].isna().sum())
    report("雇员匹配缺失", missing_emp)
    if missing_emp:
        print(f"  说明：雇员表仅有 {len(emp)} 名雇员，{missing_emp} 条明细的雇员未匹配，统一归入'未匹配雇员'。")
        fact["FullName"] = fact["FullName"].fillna("未匹配雇员")
    save_csv(fact, "exp12_销售事实明细", HERE)
    return fact


def summarize(fact):
    section("3. 按维度汇总销售额/成本/利润")
    def agg(dim):
        g = fact.groupby(dim, as_index=False).agg(
            销售额=("销售金额", "sum"), 成本=("销售成本", "sum"), 利润=("利润", "sum"))
        g["利润率"] = (g["利润"] / g["销售额"]).round(4)
        return g.sort_values("销售额", ascending=False)

    by_province = agg("ShipProvince")
    by_category = agg("CategoryName")
    by_employee = agg("FullName")
    by_month = (fact.groupby("年月", as_index=False)
                .agg(销售额=("销售金额", "sum"), 成本=("销售成本", "sum"), 利润=("利润", "sum"))
                .sort_values("年月"))
    by_month["利润率"] = (by_month["利润"] / by_month["销售额"]).round(4)

    total_sale = fact["销售金额"].sum()
    total_cost = fact["销售成本"].sum()
    total_profit = fact["利润"].sum()
    kpi = pd.DataFrame({
        "指标": ["总销售额", "总成本", "总利润", "整体利润率", "订单数", "明细行数", "覆盖省份数"],
        "数值": [total_sale, total_cost, total_profit,
                round(total_profit / total_sale, 4),
                fact["OrderID"].nunique(), len(fact), fact["ShipProvince"].nunique()],
    })

    for name, frame in [("分省", by_province), ("品类", by_category),
                        ("雇员", by_employee), ("月度", by_month)]:
        save_csv(frame, f"exp12_{name}销售汇总", HERE)
    save_csv(kpi, "exp12_核心KPI", HERE)

    print("\n分省销售汇总:")
    print(by_province.head(8).to_string(index=False))
    print("\n品类销售汇总:")
    print(by_category.to_string(index=False))
    print("\n核心 KPI:")
    print(kpi.to_string(index=False))
    return by_province, by_category, by_employee, by_month, kpi


def make_dashboard(by_province, by_category, by_employee, by_month):
    section("4. 绘制 KPI 仪表盘")
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle("案例1 · 分省销售分析 KPI 仪表盘", fontsize=16, fontweight="bold")

    axes[0, 0].bar(by_province["ShipProvince"], by_province["销售额"], color="#4C72B0")
    axes[0, 0].set_title("各省份销售额")
    axes[0, 0].tick_params(axis="x", rotation=45, labelsize=8)

    x = np.arange(len(by_category))
    axes[0, 1].bar(x - .18, by_category["销售额"], .36, label="销售额", color="#55A868")
    axes[0, 1].bar(x + .18, by_category["利润"], .36, label="利润", color="#DD8452")
    axes[0, 1].set_xticks(x)
    axes[0, 1].set_xticklabels(by_category["CategoryName"], rotation=45, ha="right", fontsize=8)
    axes[0, 1].set_title("各品类销售额与利润")
    axes[0, 1].legend(fontsize=8)

    axes[0, 2].plot(by_month["年月"], by_month["销售额"], marker="o",
                   color="#4C72B0", label="销售额")
    axes[0, 2].plot(by_month["年月"], by_month["利润"], marker="s",
                   color="#C44E52", label="利润")
    axes[0, 2].set_title("月度销售趋势")
    axes[0, 2].legend(fontsize=8)
    axes[0, 2].tick_params(axis="x", rotation=45, labelsize=8)

    axes[1, 0].barh(by_employee["FullName"], by_employee["销售额"], color="#8172B3")
    axes[1, 0].set_title("各雇员销售额")
    axes[1, 0].tick_params(axis="y", labelsize=8)

    axes[1, 1].pie(by_category["销售额"], labels=by_category["CategoryName"],
                   autopct="%1.1f%%", startangle=90, textprops={"fontsize": 7})
    axes[1, 1].set_title("品类销售额占比")

    axes[1, 2].scatter(by_province["销售额"], by_province["利润率"],
                      color="#C44E52", s=55, alpha=.8)
    axes[1, 2].set_title("各省：销售额 vs 利润率")
    axes[1, 2].set_xlabel("销售额")
    axes[1, 2].set_ylabel("利润率")

    fig.tight_layout(rect=[0, 0, 1, .96])
    save_fig(fig, "exp12_分省销售_仪表盘", HERE)
    plt.close(fig)


def main():
    tabs = load_tables()
    fact = build_fact(tabs)
    by_province, by_category, by_employee, by_month, kpi = summarize(fact)
    make_dashboard(by_province, by_category, by_employee, by_month)
    section("完成")
    report("总销售额", int(kpi.loc[kpi["指标"] == "总销售额", "数值"].iloc[0]))
    report("总利润", int(kpi.loc[kpi["指标"] == "总利润", "数值"].iloc[0]))
    print("  已输出销售事实明细、4 份维度汇总、核心 KPI 与仪表盘图。")


if __name__ == "__main__":
    main()
