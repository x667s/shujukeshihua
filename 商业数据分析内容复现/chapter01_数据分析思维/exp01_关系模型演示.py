# -*- coding: utf-8 -*-
"""银行关系型数据模型演示：从 8 张规范化表到业务指标。

业务背景：教材第 1 章用银行数据集演示"关系模型"。该数据集来自真实银行，
包含客户(clients)、账户(accounts)、权限(disp)、银行卡(card)、贷款(loans)、
交易(trans)、汇款(order)、行政区(district) 8 张表。它们通过主键/外键关联，
是典型的规范化(范式化)关系模型。

数据来源：data/shared/bank/ 下的 8 个 CSV（clients/accounts/disp/card/
loans/trans/order/district）。trans.csv 约 60MB、GBK 编码，amount/balance
字段含 "1,000" 这类千分位字符串。

分析目标：
  1. 用 pandas 还原关系模型的主外键连接：clients→disp→accounts→trans/loans/card；
  2. 计算客户/行政区维度的交易笔数、交易额、余额、贷款、持卡等业务指标；
  3. 统计贷款状态分布、卡种按发行年份分布；
  4. 对比"规范化建模"与"直接拉平(flatten)"两种做法，量化拉平导致的数据膨胀。

Power BI/Excel → Python 迁移要点：
  * Power BI 需要在 GUI 中手工建关系、处理双向筛选与多对多歧义；pandas 用
    merge 显式声明 left_on/right_on，连接逻辑写在代码里，可复现、可审阅。
  * 关系模型优于"拉平成一张大宽表"的原因：
    (1) 客户—账户—权限是多对多关系（同一客户可有多个账户，同一账户可有多个
        所有者/用户）。若在 Power BI 中把 clients 与 trans 直接拉平，交易
        会因为 disp 的多条权限记录而被重复计算（行膨胀 / fan-out），金额虚高；
        本脚本用 account 级先聚合再连接，避免重复计量。
    (2) 规范化表消除冗余：客户性别、地区 GDP 只存一份，更新不会不一致；
        宽表会把它们复制到每一笔交易，浪费存储并带来更新异常。
    (3) 60MB 的 trans 表只需按 account_id 聚合即可参与客户分析，无需把
        明细全部展开到内存中的宽表，内存与计算都更经济。
  * GBK 编码、千分位字符串金额在读取阶段统一清洗，分析层只面对规整数值。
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

BANK_DIR = HERE.parent / "data" / "shared" / "bank"


def _clean_amount(series):
    """把 '1,000' / '$1,000' / ' 900 ' 等脏字符串清洗为 float。"""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    cleaned = (series.astype("string")
               .str.replace(r"[^0-9.\-]", "", regex=True))
    return pd.to_numeric(cleaned, errors="coerce")


def load_tables():
    """读取并清洗 8 张规范化表。"""
    section("1. 读取并清洗 8 张关系表")
    tables = {}
    tables["clients"] = read_csv(BANK_DIR / "clients.csv", encoding="gbk")
    tables["accounts"] = read_csv(BANK_DIR / "accounts.csv", encoding="gbk")
    tables["disp"] = read_csv(BANK_DIR / "disp.csv", encoding="gbk")
    # card/order 源文件用 GBK 才能完整解码（order 全文中夹有非 UTF-8 字节）
    tables["card"] = read_csv(BANK_DIR / "card.csv", encoding="gbk")
    tables["order"] = read_csv(BANK_DIR / "order.csv", encoding="gbk")
    tables["loans"] = read_csv(BANK_DIR / "loans.csv")
    tables["district"] = read_csv(BANK_DIR / "district.csv")
    # trans 约 60MB：只读需要的列，并把金额列当字符串读进来再清洗
    tables["trans"] = read_csv(
        BANK_DIR / "trans.csv", encoding="gbk",
        usecols=["trans_id", "account_id", "date", "type", "operation",
                 "amount", "balance"],
        dtype={"account_id": "int32", "type": "string",
               "operation": "string", "amount": "string",
               "balance": "string"},
    )
    t = tables["trans"]
    t["amount"] = _clean_amount(t["amount"])
    t["balance"] = _clean_amount(t["balance"])
    t["year"] = t["date"].str[:4].astype("int16")
    t["year"] = t["year"].where(np.isfinite(t["year"]), np.nan)
    for name, df in tables.items():
        report(name, f"{df.shape[0]} 行 × {df.shape[1]} 列")
    # 清洗后金额抽样校验
    report("trans 金额清洗示例(原 '1,000')", t["amount"].dropna().head(3).tolist())
    return tables


def build_star_metrics(tables):
    """沿主外键链路聚合，得到客户级与地区级指标（避免行膨胀）。"""
    section("2. 沿关系链聚合：先到账户级，再到客户/地区级")
    clients = tables["clients"]
    accounts = tables["accounts"]
    disp = tables["disp"]
    trans = tables["trans"]
    loans = tables["loans"]
    card = tables["card"]
    district = tables["district"]

    # ---- 交易：先按 account_id 聚合（规范化做法，避免多对多重复计数） ----
    acct_txn = (trans.groupby("account_id")
                .agg(交易笔数=("trans_id", "size"),
                     交易总额=("amount", "sum"),
                     贷方笔数=("type", lambda s: (s == "贷").sum()),
                     借方笔数=("type", lambda s: (s == "借").sum()),
                     期末余额=("balance", "last"))
                .reset_index())

    # ---- 贷款与银行卡：按账户/权限聚合 ----
    acct_loan = (loans.groupby("account_id")
                 .agg(贷款笔数=("loan_id", "size"),
                      贷款总额=("amount", "sum"))
                 .reset_index())
    card_cnt = (card.groupby("disp_id")
                .agg(持卡数=("card_id", "size")).reset_index())

    # ---- 地区维度：GDP 等属性只保留一份，通过 district_id 关联 ----
    dist_dim = district.rename(columns={"A1": "district_id"})[
        ["district_id", "GDP", "A10", "A11", "A12", "A13"]
    ]
    dist_dim.columns = ["district_id", "GDP", "人口", "平均月薪",
                        "失业率", "犯罪率"]

    # ---- 客户 ← disp → 账户（一个客户可关联多个账户） ----
    disp_acct = disp.merge(
        accounts[["account_id", "district_id", "frequency"]]
        .rename(columns={"district_id": "账户地区编码"}),
        on="account_id", how="left")
    client_account = clients.merge(
        disp_acct[["client_id", "account_id", "账户地区编码", "type", "disp_id"]],
        on="client_id", how="left",
    )
    client_account = client_account.merge(acct_txn, on="account_id", how="left")
    client_account = client_account.merge(acct_loan, on="account_id", how="left")
    client_account = client_account.merge(card_cnt, on="disp_id", how="left")

    # 客户级汇总（同一客户的多个账户求和）
    clients = clients.copy()
    clients["出生年份"] = pd.to_datetime(clients["birth_date"], errors="coerce").dt.year
    client_account = client_account.merge(
        clients[["client_id", "出生年份"]], on="client_id", how="left")
    client_metrics = (client_account
                      .groupby(["client_id", "sex", "district_id"])
                      .agg(关联账户数=("account_id", "nunique"),
                           权限记录数=("disp_id", "nunique"),
                           交易笔数=("交易笔数", "sum"),
                           交易总额=("交易总额", "sum"),
                           贷款总额=("贷款总额", "sum"),
                           持卡数=("持卡数", "sum"),
                           出生年份=("出生年份", "first"))
                      .reset_index())
    for col in ["交易笔数", "交易总额", "贷款总额", "持卡数"]:
        client_metrics[col] = client_metrics[col].fillna(0)

    # 地区级汇总：客户数 + 交易/贷款（用账户所属地区的去重口径）
    acct_with_dist = accounts[["account_id", "district_id"]].merge(
        acct_txn, on="account_id", how="left").merge(
        acct_loan, on="account_id", how="left")
    dist_metrics = (acct_with_dist.groupby("district_id")
                    .agg(账户数=("account_id", "nunique"),
                         交易笔数=("交易笔数", "sum"),
                         交易总额=("交易总额", "sum"),
                         贷款总额=("贷款总额", "sum"))
                    .reset_index())
    n_client = clients.groupby("district_id")["client_id"].nunique().rename("客户数")
    dist_metrics = dist_metrics.merge(n_client, on="district_id", how="left")
    dist_metrics = dist_metrics.merge(dist_dim, on="district_id", how="left")
    dist_metrics["客户数"] = dist_metrics["客户数"].fillna(0)
    dist_metrics = dist_metrics.sort_values("交易总额", ascending=False)

    report("客户级指标", f"{len(client_metrics)} 个客户")
    report("地区级指标", f"{len(dist_metrics)} 个行政区")
    report("交易总额(账户级去重)", f"{acct_txn['交易总额'].sum():,.0f}")
    return client_metrics, dist_metrics, acct_txn, client_account


def demonstrate_flatten_pitfall(tables, acct_txn):
    """演示 Power BI 中直接拉平多对多关系导致的金额虚高。"""
    section("3. 关系模型 vs 直接拉平：量化行膨胀")
    disp = tables["disp"]
    trans = tables["trans"]
    # 错误做法：把交易直接按 disp(客户—账户权限) 展开到客户粒度
    flat = trans.merge(disp[["client_id", "account_id", "type"]],
                       on="account_id", how="left")
    flat_amount = flat["amount"].sum()
    correct_amount = acct_txn["交易总额"].sum()
    inflation = flat_amount / correct_amount - 1
    report("拉平后的交易行数", f"{len(flat):,}")
    report("拉平后交易额(虚高)", f"{flat_amount:,.0f}")
    report("规范化账户级交易额(正确)", f"{correct_amount:,.0f}")
    report("金额虚高比例", f"{inflation:.1%}")
    print("  → 结论：同一账户有多个权限人时，交易被重复计入。关系模型应在"
          " account 粒度先聚合，或显式定义多对多桥表与计算口径。")
    pitfall = pd.DataFrame({
        "做法": ["关系模型(账户级先聚合)", "直接拉平(客户—交易)"],
        "交易行数": [len(acct_txn), len(flat)],
        "交易金额": [correct_amount, flat_amount],
        "金额虚高比例": [0.0, inflation],
    })
    return pitfall


def loan_card_distributions(tables):
    """贷款状态分布 + 卡种按发行年份分布。"""
    section("4. 贷款状态与银行卡发行分布")
    loans = tables["loans"].copy()
    status_map = {"A": "A-正常", "B": "B-问题", "C": "C-违约", "D": "D-呆账"}
    loans["状态说明"] = loans["status"].map(status_map).fillna(loans["status"])
    loan_status = (loans.groupby("状态说明")
                   .agg(笔数=("loan_id", "size"),
                        金额合计=("amount", "sum"))
                   .reset_index().sort_values("笔数", ascending=False))
    loan_status["笔数占比"] = loan_status["笔数"] / loan_status["笔数"].sum()

    card = tables["card"].copy()
    card["发行年份"] = pd.to_numeric(card["issued"].str[:4], errors="coerce")
    card_year = (card.groupby(["发行年份", "type"])
                 .agg(发卡数=("card_id", "size")).reset_index())
    card_pivot = card_year.pivot_table(index="发行年份", columns="type",
                                       values="发卡数", aggfunc="sum",
                                       fill_value=0)
    report("贷款状态", loan_status.set_index("状态说明")["笔数"].to_dict())
    report("卡种", tables["card"]["type"].value_counts().to_dict())
    return loan_status, card_pivot


def make_charts(dist_metrics, loan_status, card_pivot, tables):
    """输出业务图表。"""
    section("5. 绘制图表")
    # 图1：交易额最高的 10 个行政区
    top = dist_metrics.head(10).sort_values("交易总额")
    fig, ax = plt.subplots(figsize=(9, 5))
    ax.barh(top["district_id"].astype(str), top["交易总额"] / 1e6, color="#377eb8")
    ax.set_xlabel("交易总额（百万元）")
    ax.set_ylabel("行政区编码")
    ax.set_title("各行政区交易总额 Top 10（账户级去重口径）")
    for y, v in enumerate(top["交易总额"] / 1e6):
        ax.text(v, y, f" {v:.1f}", va="center", fontsize=8)
    fig.tight_layout()
    save_fig(fig, "rel_district_transactions", HERE)
    plt.close(fig)

    # 图2：贷款状态分布（笔数 + 金额双视角）
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    axes[0].bar(loan_status["状态说明"], loan_status["笔数"], color="#4daf4a")
    axes[0].set_title("贷款状态笔数分布")
    axes[0].set_ylabel("笔数")
    axes[1].pie(loan_status["金额合计"], labels=loan_status["状态说明"],
                autopct="%1.1f%%", startangle=90)
    axes[1].set_title("贷款金额占比")
    fig.suptitle("贷款状态分布（A/B/C/D 为原始编码）")
    fig.tight_layout()
    save_fig(fig, "rel_loan_status", HERE)
    plt.close(fig)

    # 图3：卡种按发行年份堆叠柱状图
    fig, ax = plt.subplots(figsize=(9, 5))
    card_pivot.plot(kind="bar", stacked=True, ax=ax,
                    color=["#984ea3", "#ff7f00", "#ffff33"])
    ax.set_title("银行卡发行量：卡种 × 年份")
    ax.set_ylabel("发卡数")
    ax.set_xlabel("发行年份")
    ax.tick_params(axis="x", rotation=0)
    fig.tight_layout()
    save_fig(fig, "rel_card_by_year", HERE)
    plt.close(fig)


def main():
    tables = load_tables()
    client_metrics, dist_metrics, acct_txn, _ = build_star_metrics(tables)
    pitfall = demonstrate_flatten_pitfall(tables, acct_txn)
    loan_status, card_pivot = loan_card_distributions(tables)

    section("6. 保存结果表")
    save_csv(client_metrics, "rel_client_metrics", HERE)
    save_csv(dist_metrics, "rel_district_metrics", HERE)
    save_csv(pitfall, "rel_flatten_pitfall", HERE)
    save_csv(loan_status, "rel_loan_status", HERE)
    save_csv(card_pivot.reset_index(), "rel_card_by_year", HERE)

    make_charts(dist_metrics, loan_status, card_pivot, tables)
    section("完成：关系模型演示实验")
    print("  关系模型要点已体现在 rel_flatten_pitfall.csv 与源码注释中。")


if __name__ == "__main__":
    main()
