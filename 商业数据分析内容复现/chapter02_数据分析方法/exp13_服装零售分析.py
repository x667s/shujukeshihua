# -*- coding: utf-8 -*-
"""Power BI 案例2：服装零售代理商销售分析（完整星型模型 + 零售 KPI 仪表盘）。

业务背景：服装零售代理商拥有 2 年（2019-2020）的零售单与明细，以及店铺、员工、VIP、
          SKU/款号、品牌/大类、月目标等多张维度表。需要分析销售规模、折扣、目标达成、
          连带率、VIP 占比与客单价，形成管理层仪表盘。
数据来源：chapter02_数据分析方法/data/服装零售-原始数据.xlsx（12 个 sheet）。
          数据副本中未附带"数据字典/需求"sheet，故按字段语义与教材惯例推断口径（见下）。
分析目标：用 id 连接搭建事实 + 维度星型模型，计算核心零售 KPI，输出仪表盘与汇总 CSV。
Excel/Power BI → Python 迁移要点：
          Power BI 关系视图 → 逐级 merge（明细→订单→店铺/员工/VIP，明细→SKU→款号→属性）；
          属性表是通用属性字典，同时提供品牌/年份/季节/大类的 id→名称映射；
          DAX 度量 → groupby/agg：销售额=SUM(零售金额)、成交金额=SUM(成交金额)、
          连带率=SUM(数量)/DISTINCTCOUNT(订单id)、目标达成率=成交金额/基础目标；
          切片器视觉对象 → matplotlib 多子图仪表盘。
口径假设：① 销售额=明细.零售金额（吊牌价），成交金额=明细.成交金额（实收）；
          ② 折扣率优先用明细给出的"折扣率"字段，另算 成交/零售 作校验；
          ③ 年月统一为 YYYYMM 整数，与目标表对齐；④ VIP 销售=会员id非空的订单。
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

SRC = HERE / "data" / "服装零售-原始数据.xlsx"


def load_all():
    section("1. 读取 12 张源表")
    sheets = {}
    for sh in pd.ExcelFile(SRC, engine="openpyxl").sheet_names:
        sheets[sh] = read_excel(SRC, sheet_name=sh)
        report(f"{sh}", f"{len(sheets[sh])} 行")
    return sheets


def build_star(s):
    section("2. 搭建星型模型（订单→店铺/员工/VIP，明细→SKU→款号→属性）")
    order, detail = s["零售单"].copy(), s["零售单明细"].copy()
    sku, kuan, attr = s["SKU表"].copy(), s["款号表"].copy(), s["属性表"].copy()
    shop, emp, vip = s["店铺表"].copy(), s["员工表"].copy(), s["vip表"].copy()

    # 订单日期派生 年月(YYYYMM)、年份、月份
    order["订单日期"] = pd.to_datetime(order["订单日期"], errors="coerce")
    order["年月"] = order["订单日期"].dt.year * 100 + order["订单日期"].dt.month
    order["年份"] = order["订单日期"].dt.year
    order["月份"] = order["订单日期"].dt.month

    # 订单侧重命名，避免与明细的 数量/零售金额/成交金额 冲突
    order = order.rename(columns={
        "数量": "订单件数", "零售金额": "订单零售金额", "成交金额": "订单成交金额"})
    # 明细侧重命名商品 id
    detail = detail.rename(columns={"商品id": "SKUid", "数量": "件数",
                                    "零售金额": "销售额", "成交金额": "成交金额"})

    attr_d = attr.drop_duplicates("属性id").set_index("属性id")["属性名称"]

    # 款号表：把 4 个属性 id 映射为名称
    kuan = kuan.rename(columns={"品牌id": "品牌", "大类id": "大类",
                                "年份id": "年份属性", "季节id": "季节"})
    for c in ["品牌", "大类", "年份属性", "季节"]:
        kuan[c] = kuan[c].map(attr_d)
    kuan = kuan.rename(columns={"成本": "标准成本"})

    # 逐级关联
    fact = detail.merge(order, on="订单id", how="left")
    fact = fact.merge(sku[["SKUid", "款号id", "颜色id", "尺码id"]], on="SKUid", how="left")
    fact = fact.merge(kuan, on="款号id", how="left")
    fact = fact.merge(shop.rename(columns={"店铺id": "店铺id"}), on="店铺id", how="left")
    fact = fact.merge(emp[["员工id", "员工姓名"]], on="员工id", how="left")
    fact = fact.merge(vip[["VIPid", "VIP卡号"]].rename(columns={"VIPid": "会员id"}),
                      on="会员id", how="left")

    for c in ["销售额", "成交金额", "标准成本"]:
        fact[c] = pd.to_numeric(fact[c], errors="coerce")
    fact["毛利"] = fact["成交金额"] - fact["标准成本"] * fact["件数"]
    report("事实表行数", len(fact))
    report("品牌匹配缺失", int(fact["品牌"].isna().sum()))
    report("店铺匹配缺失", int(fact["店铺名称"].isna().sum()))
    save_csv(fact, "exp13_销售事实明细", HERE)
    return fact, order


def summarize_sales(fact):
    section("3. 销售额 / 成交金额：按月、店铺、品牌、大类汇总")
    def agg(dim):
        g = fact.groupby(dim, as_index=False).agg(
            销售额=("销售额", "sum"), 成交金额=("成交金额", "sum"),
            件数=("件数", "sum"), 单数=("订单id", "nunique"))
        g["折扣率"] = (g["成交金额"] / g["销售额"]).round(4)
        g["客单价"] = (g["成交金额"] / g["单数"]).round(2)
        return g

    by_month = agg("年月").sort_values("年月")
    by_shop = agg("店铺名称").sort_values("成交金额", ascending=False)
    by_brand = agg("品牌").sort_values("成交金额", ascending=False)
    by_cat = agg("大类").sort_values("成交金额", ascending=False)
    for name, frame in [("月度", by_month), ("店铺", by_shop),
                        ("品牌", by_brand), ("大类", by_cat)]:
        save_csv(frame, f"exp13_{name}销售汇总", HERE)

    print("\n月度销售汇总:")
    print(by_month.to_string(index=False))
    print("\n品牌销售汇总:")
    print(by_brand.to_string(index=False))
    return by_month, by_shop, by_brand, by_cat


def discount_analysis(fact):
    section("4. 折扣率分析")
    d = fact.copy()
    d["折扣率_给定"] = pd.to_numeric(d["折扣率"], errors="coerce")
    d["折扣率_计算"] = d["成交金额"] / d["销售额"].replace(0, np.nan)
    by_brand = d.groupby("品牌", as_index=False).agg(
        平均折扣率=("折扣率_给定", "mean"), 成交金额=("成交金额", "sum"))
    by_brand["平均折扣率"] = by_brand["平均折扣率"].round(4)
    by_brand = by_brand.sort_values("成交金额", ascending=False)
    overall = d["折扣率_给定"].mean()
    report("整体平均折扣率", round(overall, 4))
    save_csv(by_brand, "exp13_折扣率_按品牌", HERE)
    print(by_brand.to_string(index=False))
    return by_brand, overall


def target_analysis(fact, s):
    section("5. 目标达成率（店铺月目标表 / 员工月目标表）")
    shop_target = s["店铺月目标表"].copy()
    shop_actual = (fact.groupby(["年月", "店铺id"], as_index=False)["成交金额"].sum()
                   .rename(columns={"成交金额": "实际成交金额"}))
    shop_name = s["店铺表"][["店铺id", "店铺名称"]].drop_duplicates("店铺id")
    shop_join = shop_actual.merge(shop_target, on=["年月", "店铺id"], how="left") \
                          .merge(shop_name, on="店铺id", how="left")
    shop_join["达成率"] = (shop_join["实际成交金额"] / shop_join["基础目标"]).round(4)
    shop_join["是否达成基础目标"] = np.where(shop_join["达成率"] >= 1, "达成", "未达成")
    shop_rate = shop_join.dropna(subset=["达成率"]).sort_values("达成率", ascending=False)
    report("店铺月达成率记录数", len(shop_rate))
    report("店铺达成基础目标比例", round((shop_rate["达成率"] >= 1).mean(), 4))
    save_csv(shop_rate, "exp13_店铺月目标达成率", HERE)

    emp_target = s["员工月目标表"].copy()
    emp_actual = (fact.groupby(["年月", "员工id"], as_index=False)["成交金额"].sum()
                  .rename(columns={"成交金额": "实际成交金额"}))
    emp_join = emp_actual.merge(emp_target, on=["年月", "员工id"], how="left")
    emp_join["达成率"] = (emp_join["实际成交金额"] / emp_join["基础目标"]).round(4)
    emp_rate = emp_join.dropna(subset=["达成率"]).sort_values("达成率", ascending=False)
    report("员工月达成率记录数", len(emp_rate))
    save_csv(emp_rate, "exp13_员工月目标达成率", HERE)
    return shop_rate, emp_rate


def vip_and_basket(fact, order):
    section("6. 连带率 / VIP 销售占比 / 客单价")
    total = fact["成交金额"].sum()
    orders = order["订单id"].nunique()
    pieces = fact["件数"].sum()
    vip_sales = fact.loc[fact["会员id"].notna(), "成交金额"].sum()
    kpi = pd.DataFrame({
        "指标": ["总销售额(吊牌)", "总成交金额", "订单数", "销售件数",
               "连带率(件数/单数)", "客单价", "VIP成交金额", "VIP销售占比", "整体折扣率"],
        "数值": [round(fact["销售额"].sum(), 2), round(total, 2), orders, int(pieces),
                round(pieces / orders, 4), round(total / orders, 2),
                round(vip_sales, 2), round(vip_sales / total, 4),
                round((fact["成交金额"] / fact["销售额"].replace(0, np.nan)).mean(), 4)],
    })
    save_csv(kpi, "exp13_核心KPI", HERE)

    # 按店铺的连带率与 VIP 占比
    by_shop = fact.groupby("店铺名称", as_index=False).agg(
        成交金额=("成交金额", "sum"), 件数=("件数", "sum"),
        单数=("订单id", "nunique"))
    vip_shop = (fact[fact["会员id"].notna()].groupby("店铺名称")["成交金额"].sum()
                .rename("VIP成交金额"))
    by_shop = by_shop.merge(vip_shop, on="店铺名称", how="left")
    by_shop["VIP成交金额"] = by_shop["VIP成交金额"].fillna(0)
    by_shop["连带率"] = (by_shop["件数"] / by_shop["单数"]).round(4)
    by_shop["VIP占比"] = (by_shop["VIP成交金额"] / by_shop["成交金额"]).round(4)
    save_csv(by_shop, "exp13_店铺连带率与VIP占比", HERE)

    print(kpi.to_string(index=False))
    return kpi, by_shop


def make_dashboard(by_month, by_shop, by_brand, by_cat, by_brand_discount,
                   shop_rate, shop_basket):
    section("7. 绘制零售 KPI 仪表盘")
    fig, axes = plt.subplots(2, 3, figsize=(18, 10))
    fig.suptitle("案例2 · 服装零售代理商销售分析 KPI 仪表盘", fontsize=16, fontweight="bold")

    axes[0, 0].plot(by_month["年月"].astype(str), by_month["成交金额"],
                   marker="o", color="#4C72B0", lw=2)
    axes[0, 0].set_title("月度成交金额趋势")
    axes[0, 0].tick_params(axis="x", rotation=45, labelsize=8)

    axes[0, 1].bar(by_shop["店铺名称"], by_shop["成交金额"], color="#55A868")
    axes[0, 1].set_title("各店铺成交金额")
    axes[0, 1].tick_params(axis="x", rotation=45, labelsize=8)

    axes[0, 2].bar(by_brand["品牌"], by_brand["成交金额"], color="#DD8452")
    axes[0, 2].set_title("各品牌成交金额")
    axes[0, 2].tick_params(axis="x", rotation=45, labelsize=8)

    axes[1, 0].pie(by_cat["成交金额"], labels=by_cat["大类"], autopct="%1.1f%%",
                   startangle=90, textprops={"fontsize": 7})
    axes[1, 0].set_title("大类成交金额占比")

    axes[1, 1].bar(by_brand_discount["品牌"], by_brand_discount["平均折扣率"],
                   color="#8172B3")
    axes[1, 1].set_title("各品牌平均折扣率")
    axes[1, 1].tick_params(axis="x", rotation=45, labelsize=8)

    sr = shop_rate.sort_values("达成率")
    axes[1, 2].barh(sr["店铺名称"].astype(str) + "-" + sr["年月"].astype(str),
                    sr["达成率"], color="#C44E52")
    axes[1, 2].axvline(1, color="black", ls="--", lw=1)
    axes[1, 2].set_title("店铺月目标达成率")
    axes[1, 2].tick_params(axis="y", labelsize=7)

    fig.tight_layout(rect=[0, 0, 1, .96])
    save_fig(fig, "exp13_服装零售_仪表盘", HERE)
    plt.close(fig)

    # 第二张图：连带率 / VIP 占比 / 折扣分布
    fig2, axes2 = plt.subplots(1, 3, figsize=(17, 5))
    fig2.suptitle("运营效率：连带率 / VIP / 折扣", fontsize=14, fontweight="bold")
    axes2[0].hist(shop_basket["连带率"], bins=8, color="#4C72B0", edgecolor="white")
    axes2[0].set_title("各店铺连带率分布")
    axes2[1].bar(shop_basket["店铺名称"], shop_basket["VIP占比"], color="#55A868")
    axes2[1].set_title("各店铺 VIP 销售占比")
    axes2[1].tick_params(axis="x", rotation=45, labelsize=8)
    axes2[2].hist(by_brand_discount["平均折扣率"], bins=8, color="#DD8452", edgecolor="white")
    axes2[2].set_title("品牌平均折扣率分布")
    fig2.tight_layout(rect=[0, 0, 1, .94])
    save_fig(fig2, "exp13_运营效率分析", HERE)
    plt.close(fig2)


def main():
    s = load_all()
    fact, order = build_star(s)
    by_month, by_shop, by_brand, by_cat = summarize_sales(fact)
    by_brand_discount, overall_discount = discount_analysis(fact)
    shop_rate, emp_rate = target_analysis(fact, s)
    kpi, shop_basket = vip_and_basket(fact, order)
    make_dashboard(by_month, by_shop, by_brand, by_cat, by_brand_discount,
                   shop_rate, shop_basket)

    section("完成")
    report("总成交金额", round(fact["成交金额"].sum(), 2))
    report("整体折扣率", round(overall_discount, 4))
    report("店铺月达成率均值", round(shop_rate["达成率"].mean(), 4))
    print("  已输出星型模型明细、月度/店铺/品牌/大类汇总、折扣/目标达成/KPI 与两张仪表盘图。")


if __name__ == "__main__":
    main()
