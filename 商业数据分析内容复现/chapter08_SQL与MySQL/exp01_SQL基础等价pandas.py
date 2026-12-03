# -*- coding: utf-8 -*-
"""SQL 基础语法的 pandas 等价实现（逐条对照《SQL基础语法.sql》）。

业务背景：教材第 8 章以 KDD99 银行/销售数据讲解 SQL 基础查询。本实验不依赖 MySQL，
而是用 pandas 作为"SQL 的内存等价引擎"，把每一类 SQL 语句翻译成等价的 pandas 操作，
让读者在同一份数据上对照理解 SELECT/WHERE/ORDER BY/表达式/重编码/聚合/JOIN/子查询/窗口函数。

数据来源：
  - data/SQL基础语法.sql（教材原 SQL，脚本会读取并打印其章节大纲）
  - data/shared/sale.csv（销售表：year, market, sale, profit）
  - data/shared/bank/{trans,accounts,district,loans,card,disp,clients}.csv（GBK 编码）

分析目标：用 pandas 复现 SQL 基础语法中所有主要语句族，打印可核对的结果，并输出汇总 CSV 与图表。

SQL/Excel → Python 迁移要点：
  - SELECT 列 → df[cols]；SELECT * → df；DISTINCT → df.drop_duplicates()。
  - WHERE → 布尔索引 df[mask]；BETWEEN → .between()；ORDER BY → .sort_values()。
  - 表达式新列 → df["rate"] = df.profit / df.sale；WHERE 中重复表达式 → 先建列再筛选。
  - weekday(date) → dt.day_of_week（周一=0 ... 周日=6，与 MySQL WEEKDAY 一致）。
  - CASE WHEN → np.where / Series.map（或用 .loc 分段赋值）。
  - GROUP BY + 聚合 → groupby().agg()；HAVING → 对聚合结果再布尔筛选。
  - JOIN → pd.merge(how="inner"/"left")；非等值 JOIN → 先按 account_id 合并再按日期条件过滤。
  - 子查询 IN → Series.isin()；开窗 row_number/rank → groupby().cumcount()/rank()。
  - trans.csv 约 58MB（105 万行，金额带千分位逗号），采用"分块读取 + 按需筛选 +
    只保留所需列"的方式控制内存，绝不一次性把全表读成宽 DataFrame。
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import numpy as np
import matplotlib.pyplot as plt
from common import (setup_chinese_font, read_csv, save_fig,
                    save_csv, section, report, DATA)

setup_chinese_font()

BANK = DATA / "shared" / "bank"
SALE_CSV = DATA / "shared" / "sale.csv"
TRANS_CSV = BANK / "trans.csv"
SQL_CANDIDATES = [
    HERE / "data" / "SQL基础语法.sql",
    Path("E:/workBy/1《CDA 一级认证教材：商业数据分析》/第8章 SQL语言基础与Mysql入门/SQL基础语法.sql"),
]

# MySQL WEEKDAY() 的编号：周一=0 ... 周日=6，与 pandas dt.dayofweek 完全一致
WEEK_LABEL = {0: "周一", 1: "周二", 2: "周三", 3: "周四",
              4: "周五", 5: "周六", 6: "周日"}


def _to_number(series):
    """把带千分位逗号的金额字符串转成数值（空值/异常 → NaN）。"""
    return pd_to_numeric(series.astype(str).str.replace(",", "", regex=False))


def pd_to_numeric(s):
    """薄封装：延迟导入 pandas.to_numeric，避免顶部重复 import。"""
    import pandas as pd
    return pd.to_numeric(s, errors="coerce")


def show_sql_outline():
    """读取教材 SQL 文件并打印章节大纲（证明翻译来源、便于对照）。"""
    path = next((p for p in SQL_CANDIDATES if p.exists()), None)
    if path is None:
        print("  [提示] 未找到 SQL 基础语法.sql，跳过大纲打印。")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    lines = [ln.strip("/* ").strip() for ln in text.splitlines()
             if ln.strip().startswith("/*SQL") or ln.strip().startswith("/* SQL")]
    report("SQL 源文件", str(path.relative_to(DATA.parent)))
    report("SQL 章节大纲", " | ".join(lines) if lines else "（未识别到章节标记）")


def load_trans_parts():
    """分块读取 trans.csv，一次遍历同时积累三份内存友好的数据：
    focus  : 1998-12 且 k_symbol='房屋贷款' 的窄表（对应单表查询/新列/重编码/窗口函数案例）
    daily  : 全表按日期的 count/avg/sum（对应 GROUP BY + HAVING 案例）
    subq   : 违约贷款账户(status='B')的交易样本与计数（对应 IN 子查询案例）
    """
    import pandas as pd
    usecols = ["trans_id", "account_id", "date", "type", "operation",
               "amount", "balance", "k_symbol", "bank", "account"]
    focus_parts, daily_parts = [], []
    subq_rows, subq_count = [], 0
    SUBQ_CAP = 4000  # 子查询演示只需样本，限制驻留行数

    # loans 表很小，先取出违约账户集合
    loans = read_csv(BANK / "loans.csv")
    bad_accounts = set(loans.loc[loans["status"] == "B", "account_id"].dropna().astype(int))

    reader = read_csv(TRANS_CSV, usecols=usecols, dtype=str, chunksize=300000)
    for chunk in reader:
        chunk["amount"] = _to_number(chunk["amount"])
        chunk["balance"] = _to_number(chunk["balance"])
        chunk["date"] = pd.to_datetime(chunk["date"], errors="coerce")
        chunk["account_id"] = pd.to_numeric(chunk["account_id"], errors="coerce").astype("Int64")

        # GROUP BY date 的中间聚合：只累加"计数"和"金额和"，
        # 整体均值在最后用 SUM/COUNT 重新计算（对分块均值直接求和是错误的）
        d = chunk.dropna(subset=["date"]).groupby("date").agg(
            COUNT_of_account_id=("account_id", "count"),
            SUM_of_amount=("amount", "sum"),
        )
        daily_parts.append(d)

        # 单表案例：1998-12 + 房屋贷款
        mask = (chunk["date"].between("1998-12-01", "1998-12-31")
                & chunk["k_symbol"].eq("房屋贷款"))
        if mask.any():
            focus_parts.append(chunk.loc[mask].copy())

        # 子查询案例：违约账户交易（保留样本 + 全量计数）
        m_bad = chunk["account_id"].isin(bad_accounts)
        n_bad = int(m_bad.sum())
        if n_bad:
            subq_count += n_bad
            if len(subq_rows) < SUBQ_CAP:
                take = chunk.loc[m_bad, ["trans_id", "account_id", "date", "type", "amount", "balance"]]
                subq_rows.append(take.head(SUBQ_CAP - len(subq_rows)))

    import pandas as pd
    focus = (pd.concat(focus_parts, ignore_index=True) if focus_parts
             else pd.DataFrame(columns=usecols))
    if daily_parts:
        daily = pd.concat(daily_parts).groupby(level=0).sum()
        daily["MEAN_of_amount"] = daily["SUM_of_amount"] / daily["COUNT_of_account_id"]
    else:
        daily = pd.DataFrame()
    subq = (pd.concat(subq_rows, ignore_index=True) if subq_rows else pd.DataFrame())
    report("trans.csv 分块读取完成", f"focus={len(focus)} 行, daily={len(daily)} 天, "
                                f"违约账户交易={subq_count} 行(样本 {len(subq)})")
    return focus, daily, subq, subq_count, bad_accounts


def main():
    import pandas as pd
    section("第8章：SQL 基础语法 → pandas 等价实现")
    show_sql_outline()

    sale = read_csv(SALE_CSV)
    accounts = read_csv(BANK / "accounts.csv")
    district = read_csv(BANK / "district.csv")

    # ------------------------------------------------------------------ SQL2
    section("SQL2 数据过滤与排序（SELECT / DISTINCT / WHERE / ORDER BY）")
    # 原 SQL: select year,market,sale,profit from kdd99.sale;
    print("-- SELECT 指定列 --")
    print(sale[["year", "market", "sale", "profit"]].head(4).to_string(index=False))
    # 原 SQL: select * from kdd99.sale;
    print("-- SELECT * --")
    print(sale.head(2).to_string(index=False))
    # 原 SQL: select DISTINCT year from kdd99.sale;
    print("-- DISTINCT year --")
    print(np.sort(sale["year"].drop_duplicates().unique()))
    # 原 SQL: select * from kdd99.sale where year=2012;
    s2012 = sale.loc[sale["year"].eq(2012)]
    print("-- WHERE year=2012 --")
    print(s2012.to_string(index=False))
    # 原 SQL: select ... from kdd99.sale order by year;
    print("-- ORDER BY year --")
    print(sale.sort_values("year")[["year", "market", "sale"]].head(6).to_string(index=False))

    section("SQL2 单表查询案例：date BETWEEN ... AND ... AND k_symbol='房屋贷款'")
    # 一次性分块读取 trans.csv，后面各案例复用
    focus, daily, subq, subq_count, bad_accounts = load_trans_parts()
    print("-- 原 SQL 过滤条件对应的 pandas 结果（前 8 行）--")
    print(focus[["account_id", "date", "type", "amount", "k_symbol"]]
          .sort_values(["date", "account_id"]).head(8).to_string(index=False))
    report("命中行数", len(focus))

    # ------------------------------------------------------------------ SQL3
    section("SQL3 用表达式创建新列（profit/sale as rate）")
    # 原 SQL: select profit/sale as rate from kdd99.sale;
    sale2 = sale.assign(rate=sale["profit"] / sale["sale"])
    print("-- rate = profit/sale --")
    print(sale2[["year", "market", "rate"]].head(4).to_string(index=False))
    # 原 SQL: ... where profit/sale < 0.07;
    print("-- WHERE rate < 0.07 --")
    print(sale2.loc[sale2["rate"].lt(0.07), ["year", "market", "rate"]]
          .to_string(index=False))

    section("SQL3 用 weekday(date) 建新列（MySQL WEEKDAY ↔ pandas dt.dayofweek）")
    # 原 SQL: weekday(t1.date) as weekday
    focus = focus.assign(weekday=focus["date"].dt.day_of_week)
    print(focus[["account_id", "date", "weekday"]]
          .sort_values(["date", "account_id"]).head(8).to_string(index=False))

    # ------------------------------------------------------------------ SQL4
    section("SQL4 CASE WHEN 重编码（周末 / 工作日）")
    # 原 SQL: CASE WHEN 5=weekday THEN '周末' WHEN 6=weekday THEN '周末'
    #              WHEN weekday>=0 AND weekday<=4 THEN '工作日' END
    focus["Weekday_2"] = np.where(focus["weekday"].isin([5, 6]), "周末", "工作日")
    print(focus[["date", "weekday", "Weekday_2"]]
          .drop_duplicates().sort_values("weekday").to_string(index=False))

    # 按周几汇总交易金额（用于图表）
    week_agg = (focus.groupby("weekday")["amount"]
                .agg(交易笔数="count", 交易金额合计="sum", 平均金额="mean")
                .reset_index())
    week_agg["weekday_名称"] = week_agg["weekday"].map(WEEK_LABEL)
    print("\n-- 按周几汇总 --")
    print(week_agg[["weekday_名称", "交易笔数", "交易金额合计", "平均金额"]].to_string(index=False))

    # ------------------------------------------------------------------ SQL5
    section("SQL5 分组汇总 + HAVING（GROUP BY date ... HAVING COUNT > 300）")
    # 原 SQL: SELECT date, COUNT(account_id), avg(amount), SUM(amount)
    #         FROM trans GROUP BY date HAVING COUNT_of_account_id > 300
    gd = daily.reset_index().rename(columns={"date": "date"})
    gd["COUNT_of_account_id"] = gd["COUNT_of_account_id"].astype(int)
    having = gd.loc[gd["COUNT_of_account_id"].gt(300)].sort_values("date")
    print("-- 每天账户数超过 300 的日期（HAVING 结果）--")
    print(having.head(10).to_string(index=False))
    report("满足 HAVING 的日期数", len(having))

    # ------------------------------------------------------------------ SQL6
    section("SQL6 横向连接（笛卡尔积 / 内连接 / 左连接）")
    # 用教材 table1/table2 演示三种连接（小表演示，清晰直观）
    t1 = pd.DataFrame({"id": [1, 2, 3], "v1": ["a", "b", "c"]})
    t2 = pd.DataFrame({"id": [2, 3, 4], "v2": ["x", "y", "z"]})
    print("-- 笛卡尔积 cross join --")
    print(t1.assign(_k=1).merge(t2.assign(_k=1), on="_k").drop(columns="_k").to_string(index=False))
    print("-- 内连接 inner join（等价 where t1.id=t2.id）--")
    print(t1.merge(t2, on="id", how="inner").to_string(index=False))
    print("-- 左连接 left join --")
    print(t1.merge(t2, on="id", how="left").to_string(index=False))

    print("\n-- 商业问题：card LEFT JOIN disp LEFT JOIN clients --")
    card = read_csv(BANK / "card.csv")
    disp = read_csv(BANK / "disp.csv")
    clients = read_csv(BANK / "clients.csv")
    cj = (card.merge(disp, on="disp_id", how="left")
              .merge(clients, on="client_id", how="left"))
    print(cj[["card_id", "disp_id", "issued", "type_x", "sex", "birth_date", "district_id"]]
          .head(5).to_string(index=False))

    print("\n-- trans 与 accounts/district 的连接（inner + left）--")
    f = focus.merge(accounts, on="account_id", how="inner", suffixes=("", "_acc"))
    f = f.merge(district, left_on="district_id", right_on="A1", how="left")
    print(f[["account_id", "date", "amount", "district_id", "GDP"]]
          .head(6).to_string(index=False))
    report("inner join 后行数", len(f))

    # 非等值连接示例（原 SQL：loans 与 trans 在 account_id 相同且 loan.date 落在 trans.date+365 内）
    section("SQL6 非等值横向连接（loans ⋈ trans，日期区间）")
    loans = read_csv(BANK / "loans.csv")
    ex = loans.head(3)[["loan_id", "account_id", "date", "amount"]].rename(
        columns={"date": "loan_date", "amount": "loan_amount"})
    # 在已加载的 focus 上演示（focus 仅为 1998-12 房屋贷款；真实全量需分块按账户过滤）
    ex_t = focus[["account_id", "date", "amount"]].rename(
        columns={"date": "trans_date", "amount": "trans_amount"})
    neq = ex.merge(ex_t, on="account_id", how="left")
    neq = neq.loc[(neq["loan_date"] > neq["trans_date"])
                  & (neq["loan_date"] <= neq["trans_date"] + pd.Timedelta(days=365))]
    print("-- 贷款发放后 365 天内、同一账户的交易（示例）--")
    print(neq.head(8).to_string(index=False) if len(neq) else "（示例样本内无匹配行）")

    # ------------------------------------------------------------------ SQL7
    section("SQL7 子查询（IN：违约贷款客户的所有交易）")
    # 原 SQL: select * from trans where account_id in
    #         (select account_id from loans where status="B")
    subq_view = subq.assign(是否违约账户=subq["account_id"].isin(bad_accounts))
    print("-- IN 子查询结果（样本）--")
    print(subq_view.head(8).to_string(index=False))
    report("违约账户集合规模", len(bad_accounts))
    report("违约账户交易总行数（全量计数）", subq_count)

    # ------------------------------------------------------------------ SQL8/9
    section("SQL8/9 集合操作与建表建视图（UNION / CREATE TABLE / VIEW）")
    # 原 SQL: select * from one UNION select * from two → pandas concat + drop_duplicates
    a = sale.loc[sale["year"].eq(2010), ["year", "market"]]
    b = sale.loc[sale["year"].eq(2011), ["year", "market"]]
    print("-- UNION DISTINCT（去重）--")
    print(pd.concat([a, b]).drop_duplicates().to_string(index=False))
    print("-- CREATE TABLE test1 AS SELECT ... WHERE year IN (2010,2011) --")
    test1 = sale.loc[sale["year"].isin([2010, 2011])].copy()  # "物化"为内存表
    report("test1 行数", len(test1))

    # ------------------------------------------------------------------ 窗口函数
    section("补充：开窗函数（row_number / rank over partition）")
    # row_number: 按日期分区、交易金额降序编号 → groupby.cumcount()
    w = focus.sort_values(["date", "amount"], ascending=[True, False]).copy()
    w["row_number"] = w.groupby("date").cumcount() + 1
    w["rank"] = (w.groupby("date")["amount"]
                 .rank(method="min", ascending=False).astype(int))
    print(w[["date", "account_id", "amount", "row_number", "rank"]]
          .head(10).to_string(index=False))

    # ------------------------------------------------------------------ 输出
    section("保存汇总结果与图表")
    save_csv(having[["date", "COUNT_of_account_id", "MEAN_of_amount", "SUM_of_amount"]],
             "sql_equiv_daily_having", HERE)
    save_csv(week_agg[["weekday", "weekday_名称", "交易笔数", "交易金额合计", "平均金额"]],
             "sql_equiv_weekday_amount", HERE)
    save_csv(sale2.assign(是否低利润率=sale2["rate"].lt(0.07)),
             "sql_equiv_sale_rate", HERE)

    fig1, ax1 = plt.subplots(figsize=(8, 4.5))
    ax1.bar(week_agg["weekday_名称"], week_agg["交易金额合计"], color="#4472C4")
    ax1.set_title("按周几的交易金额分布（1998-12 房屋贷款）")
    ax1.set_xlabel("星期")
    ax1.set_ylabel("交易金额合计")
    save_fig(fig1, "sql_equiv_weekday_amount", HERE)

    fig2, axes2 = plt.subplots(1, 2, figsize=(11, 4))
    axes2[0].bar(sale2["year"].astype(str) + "-" + sale2["market"],
                 sale2["rate"], color="#ED7D31")
    axes2[0].set_title("销售利润率 rate = profit/sale")
    axes2[0].tick_params(axis="x", rotation=45)
    axes2[1].scatter(sale2["sale"], sale2["profit"], c=sale2["year"], cmap="viridis")
    axes2[1].set_xlabel("sale")
    axes2[1].set_ylabel("profit")
    axes2[1].set_title("销售额 vs 利润（颜色=年份）")
    fig2.tight_layout()
    save_fig(fig2, "sql_equiv_sale_rate", HERE)

    plt.close("all")
    print("\n[完成] 第8章 SQL 基础语法 → pandas 等价实现全部执行成功。")


if __name__ == "__main__":
    main()
