# -*- coding: utf-8 -*-
"""信用卡客户画像宽表：把《信用卡客户画像.sql》的两套实现迁移到 pandas。

业务背景：发卡机构希望为每个信用卡客户打上"用户画像标签"——性别、发卡时年龄、
最近一次交易距今间隔(R)、开卡时账户余额、开卡后半年/全年内的现金交易活跃度与
出入账结构，用于客群细分与精准营销。

数据来源：
  - data/信用卡客户画像.sql（教材 SQL：第一套简单版 + 第二套 CDA 图书配套进阶版）
  - data/shared/bank/{card,disp,clients,trans}.csv（GBK；trans 金额带千分位逗号，约 58MB）

分析目标：在共享银行数据上完整复现 var1/var2/var3 与最终 Creditcard 宽表，输出
"简单版"和"进阶版"两张画像宽表、按性别/年龄段的汇总统计，以及分布与客群分群图表。

SQL/Excel → Python 迁移要点：
  - ★时点数据原则★：所有画像特征都必须站在"发卡时点"取数。SQL 用 `a.issued > c.date`
    严格保证只用发卡**之前**的交易；窗口特征再用 `c.date > a.issued - 180/365`。
    绝不能把发卡之后的交易混入，否则就是"未来函数"、画像失真。注释中逐条标注。
  - datediff(issued, birth_date)/365 → (issued - birth_date).dt.days / 365。
  - 借贷语义（教材口径）：`type='借'` 记为**入账**(in)，`type='贷'` 记为**出账**(out)；
    SUM(IF(type='借',amount,0)) / SUM(IF(type='贷',amount,0)) → np.where + groupby.sum。
  - 末日重复交易：同一卡最后交易日可能有多笔，SQL 进阶版用 avg(balance) 聚合，
    pandas 用 groupby(...).agg(balance=("balance","mean")) 等价复现。
  - 除以 0（无入账/无余额）→ 用 safe_div 置为 NaN，避免 inf 污染宽表。
  - trans.csv 按需读取：只保留卡账户(account_id ∈ card_accounts)的交易，分块清洗，
    再在内存里做窗口统计，避免把 105 万行全表一次性载入。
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
TRANS_CSV = BANK / "trans.csv"
SQL_CANDIDATES = [
    HERE / "data" / "信用卡客户画像.sql",
]
AGE_BINS = [0, 25, 35, 45, 55, 200]
AGE_LABELS = ["<25岁", "25-35岁", "35-45岁", "45-55岁", "55岁以上"]


def show_sql_outline():
    """读取教材 SQL 文件并打印要点，证明翻译来源。"""
    path = next((p for p in SQL_CANDIDATES if p.exists()), None)
    if path is None:
        print("  [提示] 未找到 信用卡客户画像.sql，跳过大纲打印。")
        return
    text = path.read_text(encoding="utf-8", errors="replace")
    report("SQL 源文件", str(path.relative_to(DATA.parent)))
    report("SQL 两套实现", "第一套=简单版；第二套=CDA配套进阶版(var1/var2/var3/Creditcard)")


def _to_number(series):
    """带千分位逗号的金额字符串 → 数值。"""
    import pandas as pd
    return pd.to_numeric(series.astype(str).str.replace(",", "", regex=False), errors="coerce")


def safe_div(num, den):
    """SQL 的除法：分母为 0/缺失时返回 NaN（而非 inf）。"""
    num = num.astype(float)
    den = den.astype(float)
    den = den.where(den > 0)
    return (num / den).replace([np.inf, -np.inf], np.nan)


def load_card_trans(card_acct):
    """
    分块读取 trans.csv，只保留"卡账户"的交易，清洗金额/日期后返回单一 DataFrame。
    card_acct: 含 card_id/disp_id/account_id/issued/card_type 的卡-账户映射表。
    """
    import pandas as pd
    card_accounts = set(card_acct["account_id"].dropna().astype(int))
    usecols = ["trans_id", "account_id", "date", "type", "amount", "balance"]
    parts = []
    reader = read_csv(TRANS_CSV, usecols=usecols, dtype=str, chunksize=300000)
    for chunk in reader:
        chunk["amount"] = _to_number(chunk["amount"])
        chunk["balance"] = _to_number(chunk["balance"])
        chunk["date"] = pd.to_datetime(chunk["date"], errors="coerce")
        chunk["account_id"] = pd.to_numeric(chunk["account_id"], errors="coerce").astype("Int64")
        mask = chunk["account_id"].isin(card_accounts) & chunk["date"].notna()
        if mask.any():
            parts.append(chunk.loc[mask].copy())
    trans = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame(columns=usecols)
    report("卡账户交易行数（按需筛选）", f"{len(trans)} 行 / 卡账户 {len(card_accounts)} 个")
    return trans


def build_var1(card, disp, clients):
    """第一套/第二套通用：性别 + 发卡时年龄（★时点数据：站在发卡时点计算年龄★）。"""
    import pandas as pd
    card = card.copy()
    clients = clients.copy()
    card["issued"] = pd.to_datetime(card["issued"], errors="coerce")
    clients["birth_date"] = pd.to_datetime(clients["birth_date"], errors="coerce")
    card_acct = card.merge(disp[["disp_id", "client_id", "account_id"]],
                           on="disp_id", how="left")
    var1 = card_acct.merge(clients, on="client_id", how="left")
    # 原 SQL: datediff(a.issued, c.birth_date)/365 as age
    var1["age"] = (var1["issued"] - var1["birth_date"]).dt.days / 365
    return var1, card_acct


def build_var2(t):
    """
    截止开卡时的最后一次交易间隔(last_days)与余额(balance)。
    ★时点数据★：t 已在进入本函数前用 `issued > trans_date` 过滤（等价 a.issued>c.date）。
    """
    # 进阶版 var2：同卡最后交易日可能多笔 → avg(balance)（SQL 第二套 group by 后 avg）
    max_date = t.groupby("card_id")["trans_date"].transform("max")
    last_rows = t.loc[t["trans_date"].eq(max_date)].copy()
    simple_last = len(last_rows)  # 第一套 step2 inner join 后会出现重复行

    var2 = (last_rows
            .groupby(["card_id", "disp_id", "issued", "card_type", "trans_date", "last_days"],
                     as_index=False)
            .agg(balance=("balance", "mean")))
    var2 = var2[["card_id", "trans_date", "last_days", "balance"]]

    # 简单版最终只需每卡一行：对重复末日交易同样取平均余额（口径与进阶版一致）
    simple_var2 = (last_rows.groupby("card_id", as_index=False)
                   .agg(trans_date=("trans_date", "first"),
                        last_days=("last_days", "first"),
                        balance=("balance", "mean")))
    report("末日交易重复行数（简单版 step2）", simple_last)
    report("进阶版 var2 去重后卡数", len(var2))
    return var2, simple_var2, simple_last


def window_stats(window, group_cols, in_name, out_name, all_cards):
    """按窗口交易计算：笔数/入账/出账/出账占均资产比/出入账比例（等价 SQL var3）。"""
    w = window.assign(
        _in=np.where(window["type"].eq("借"), window["amount"], 0),
        _out=np.where(window["type"].eq("贷"), window["amount"], 0),
    )
    st = w.groupby(group_cols, as_index=False).agg(
        trans_count=("trans_id", "count"),
        **{in_name: ("_in", "sum")},
        **{out_name: ("_out", "sum")},
        avg_balance=("balance", "mean"),
    )
    st["out_ratio"] = safe_div(st[out_name], st["avg_balance"])
    st["out_in_ratio"] = safe_div(st[out_name], st[in_name])
    # 左连接语义：没有窗口交易的卡也要保留，计数/金额补 0、比例留 NaN
    base = all_cards[group_cols].drop_duplicates().copy()
    st = base.merge(st, on=group_cols, how="left")
    for c in ["trans_count", in_name, out_name]:
        st[c] = st[c].fillna(0).astype(int)
    return st


def add_age_band(df):
    import pandas as pd
    df = df.copy()
    df["年龄段"] = pd.cut(df["age"], bins=AGE_BINS, labels=AGE_LABELS, right=False)
    return df


def main():
    import pandas as pd
    section("第9章：信用卡客户画像宽表（SQL → pandas）")
    show_sql_outline()

    # ---------------- 基础表 ----------------
    card = read_csv(BANK / "card.csv").rename(columns={"type": "card_type"})
    disp = read_csv(BANK / "disp.csv").rename(columns={"type": "disp_type"})
    clients = read_csv(BANK / "clients.csv")

    var1, card_acct = build_var1(card, disp, clients)
    report("var1 行数（发卡记录）", len(var1))
    report("age 范围", f"{var1['age'].min():.1f} ~ {var1['age'].max():.1f} 岁")

    # ---------------- 加载卡账户交易（分块、内存安全） ----------------
    section("加载 trans.csv（只保留卡账户，分块清洗）")
    trans = load_card_trans(card_acct)

    # 把卡信息并入交易，并施加 ★时点过滤★：等价 SQL `a.issued > c.date`
    t = trans.merge(card_acct, on="account_id", how="inner")
    t = t.rename(columns={"date": "trans_date"})
    before_issue = t["trans_date"] < t["issued"]   # 严格小于：只保留发卡前的交易
    report("★时点过滤 issued > trans_date★ 后交易数", int(before_issue.sum()))
    t = t.loc[before_issue].copy()
    t["last_days"] = (t["issued"] - t["trans_date"]).dt.days  # datediff(issued, date)

    # ---------------- var2 ----------------
    section("var2：截止开卡时最后一次交易间隔(R)与账户余额")
    var2, simple_var2, simple_last = build_var2(t)
    print(var2.head(8).to_string(index=False))

    # ---------------- var3 ----------------
    section("var3：开卡后的交易窗口统计（半年 180 天 / 全年 365 天）")
    # 第一套 step3：a.issued>c.date and c.date>a.issued-180（发卡前 180 天内）
    w180 = t.loc[t["trans_date"] > t["issued"] - pd.Timedelta(days=180)].copy()
    v3_simple = window_stats(
        w180, ["card_id", "disp_id", "card_type"], "trans_in_count", "trans_out_count", var1)
    print("-- 简单版（180 天，group by card_id/disp_id/type）--")
    print(v3_simple.head(5).to_string(index=False))

    # 第二套 var3：datediff>0 and <365（发卡前 365 天内），group by card_id/disp_id
    w365 = t.loc[t["last_days"] < 365].copy()
    v3_adv = window_stats(
        w365, ["card_id", "disp_id"], "trans_in_amount", "trans_out_amount", var1)
    print("\n-- 进阶版（365 天，group by card_id/disp_id）--")
    print(v3_adv.head(5).to_string(index=False))

    # ---------------- 最终宽表 ----------------
    section("生成最终客户画像宽表（简单版 + 进阶版）")
    # 简单版：var1 + 简单版(var2) + 180天(var3)
    profile_simple = (var1
                      .merge(simple_var2[["card_id", "trans_date", "last_days", "balance"]],
                             on="card_id", how="left")
                      .merge(v3_simple.drop(columns=["avg_balance"]),
                             on=["card_id", "disp_id", "card_type"], how="left"))
    # 进阶版：var1 LEFT JOIN var2 LEFT JOIN var3（SQL: create table Creditcard ...）
    profile_adv = (var1
                   .merge(var2[["card_id", "last_days", "balance"]],
                          on="card_id", how="left")
                   .merge(v3_adv.drop(columns=["avg_balance"]),
                          on=["card_id", "disp_id"], how="left")
                   .sort_values("card_id"))
    profile_simple = add_age_band(profile_simple)
    profile_adv = add_age_band(profile_adv)

    keep = ["card_id", "sex", "age", "年龄段", "card_type", "last_days", "balance",
            "trans_count", "trans_in_amount", "trans_out_amount", "out_ratio", "out_in_ratio"]
    print("-- 进阶版宽表 Creditcard（前 8 行）--")
    print(profile_adv[keep].head(8).to_string(index=False))
    report("进阶版宽表行数", len(profile_adv))

    # 用户画像标签说明（打印，同时写入 README）
    section("用户画像标签（特征）含义")
    labels = {
        "sex": "性别标签",
        "age": "发卡时年龄标签（时点数据，=datediff(issued,birth_date)/365）",
        "last_days": "R 最近一次交易间隔（发卡前最后一次交易距发卡天数）",
        "balance": "开卡时账户余额（末日多笔取均值）",
        "trans_count": "开卡后窗口内现金交易笔数",
        "trans_in_amount": "开卡后窗口内总入账（type=借）",
        "trans_out_amount": "开卡后窗口内总出账（type=贷）",
        "out_ratio": "出账/平均资产额",
        "out_in_ratio": "出账/入账比例（消费倾向）",
        "card_type": "卡种标签（普通卡/青年卡/金卡）",
    }
    for k, v in labels.items():
        print(f"  {k:<16}: {v}")

    # ---------------- 汇总统计 ----------------
    section("按性别 / 年龄段的画像汇总统计")
    summary = (profile_adv
               .groupby(["sex", "年龄段"], observed=True)
               .agg(客户数=("card_id", "count"),
                    平均年龄=("age", "mean"),
                    平均最近交易间隔=("last_days", "mean"),
                    平均余额=("balance", "mean"),
                    平均交易笔数=("trans_count", "mean"),
                    平均出账金额=("trans_out_amount", "mean"),
                    平均出入账比=("out_in_ratio", "mean"))
               .reset_index())
    print(summary.to_string(index=False))

    # ---------------- 保存 ----------------
    section("保存画像宽表、汇总统计与图表")
    save_csv(profile_simple, "creditcard_profile_simple", HERE)
    save_csv(profile_adv, "creditcard_profile_advanced", HERE)
    save_csv(summary, "profile_summary_by_sex_ageband", HERE)

    # 图1：发卡时年龄分布
    fig1, ax1 = plt.subplots(figsize=(8, 4.5))
    ax1.hist(profile_adv["age"].dropna(), bins=30, color="#4472C4", edgecolor="white")
    ax1.axvline(profile_adv["age"].mean(), color="red", linestyle="--",
                label=f"均值 {profile_adv['age'].mean():.1f} 岁")
    ax1.set_title("信用卡客户发卡时年龄分布（时点数据）")
    ax1.set_xlabel("年龄")
    ax1.set_ylabel("客户数")
    ax1.legend()
    save_fig(fig1, "profile_age_dist", HERE)

    # 图2：R（最近交易间隔）分布
    fig2, ax2 = plt.subplots(figsize=(8, 4.5))
    r = profile_adv["last_days"].dropna()
    ax2.hist(r[r <= 365], bins=40, color="#ED7D31", edgecolor="white")
    ax2.set_title("R：发卡前最后一次交易距发卡天数分布（≤365天）")
    ax2.set_xlabel("last_days（天）")
    ax2.set_ylabel("客户数")
    save_fig(fig2, "profile_r_last_days", HERE)

    # 图3：出账/入账比例分布
    fig3, ax3 = plt.subplots(figsize=(8, 4.5))
    ratio = profile_adv["out_in_ratio"].replace([np.inf, -np.inf], np.nan).dropna()
    ax3.hist(ratio[ratio <= 5], bins=40, color="#70AD47", edgecolor="white")
    ax3.set_title("出账/入账比例分布（≤5，反映消费倾向）")
    ax3.set_xlabel("out_in_ratio")
    ax3.set_ylabel("客户数")
    save_fig(fig3, "profile_out_in_ratio", HERE)

    # 图4：客群分群（年龄段 × 性别 的客户数）
    fig4, ax4 = plt.subplots(figsize=(9, 4.5))
    pivot = profile_adv.pivot_table(index="年龄段", columns="sex",
                                    values="card_id", aggfunc="count", observed=True)
    pivot.plot(kind="bar", ax=ax4, color=["#4472C4", "#ED7D31"])
    ax4.set_title("客群分群：各年龄段男女客户数")
    ax4.set_xlabel("年龄段")
    ax4.set_ylabel("客户数")
    ax4.tick_params(axis="x", rotation=0)
    ax4.legend(title="性别")
    save_fig(fig4, "profile_segments", HERE)

    plt.close("all")
    print("\n[完成] 第9章 信用卡客户画像宽表全部执行成功。")


if __name__ == "__main__":
    main()
