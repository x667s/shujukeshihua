# -*- coding: utf-8 -*-
"""Power Query ETL 步骤迁移：拆分列、数据清洗、横向合并、纵向合并。

业务背景：教材第5章用 Power Query 演示电商订单的"拆分列/清洗/合并"操作：
          把逗号分隔的多个订单号拆成多行、把"8件"抽成数字、把文本型金额转成数值、
          把选课表与学生表/课程表横向连接、把两个季度的销售表纵向追加。
数据来源：chapter02_数据分析方法/data/ 下
          拆分列示例数据.xlsx、数据清洗示例数据.xlsx、横向合并练习.xlsx、
          纵向合并_同名字段.xlsx、纵向合并_异名字段.xlsx。
分析目标：用 pandas 复现每一步 ETL，输出清洗后数据与"清洗前后"对照图。
Excel/Power BI → Python 迁移要点：
          拆分列→ str.split + explode；文本转数值→ pd.to_numeric(errors='coerce')；
          派生日期列→ .dt 访问器；横向合并→ merge；纵向合并→ concat（异名字段先 rename）；
          脏数据→ 先记录问题再过滤，保留 before/after 行数做对比。
"""
import re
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

D = HERE / "data"
audit = []   # 记录每步 ETL 的行数变化


# ---------------------------------------------------------------------------
# 1. 拆分列：逗号分隔订单号 → 多行；数量"8件" → 数字；地址 → 省/市/区
# ---------------------------------------------------------------------------
def split_address(addr):
    """从"福建省厦门市湖里区"中抽出 [省, 市, 区]。"""
    parts = re.findall(r"[^省市区]+[省市区]", str(addr))
    return (parts[0] if len(parts) > 0 else None,
            parts[1] if len(parts) > 1 else None,
            parts[2] if len(parts) > 2 else None)


def etl_split_columns():
    section("ETL 1：拆分列（订单号 explode / 数量抽数 / 地址拆省市区）")
    raw = read_excel(D / "拆分列示例数据.xlsx", sheet_name="Sheet2")
    report("原始行数", len(raw))

    df = raw.copy()
    # (a) 逗号分隔订单号 → 列表 → explode 成多行（Power Query"按分隔符拆分到行"）
    df["订单号"] = df["订单号"].astype(str).str.split(",")
    df = df.explode("订单号", ignore_index=True)
    df["订单号"] = df["订单号"].str.strip()
    # (b) 数量 "8件" / "10本" → 纯数字
    df["数量_数值"] = pd.to_numeric(
        df["数量"].astype(str).str.extract(r"(\d+)", expand=False), errors="coerce")
    # (c) 地址拆省 / 市 / 区
    addr = df["收货地址"].apply(split_address)
    df[["省份", "城市", "区县"]] = pd.DataFrame(addr.tolist(), index=df.index)
    audit.append(("拆分列-订单号", len(raw), len(df)))

    print(df.to_string(index=False))
    report("拆分后行数", len(df))
    save_csv(df, "exp10_拆分列_结果", HERE)
    return df


# ---------------------------------------------------------------------------
# 2. 数据清洗：文本金额转数值、脏数据识别与过滤、日期派生
# ---------------------------------------------------------------------------
def etl_clean_orders():
    section("ETL 2：电商订单明细清洗（文本数值 / 脏数据 / 日期派生）")
    raw = read_excel(D / "数据清洗示例数据.xlsx", sheet_name="sheet1", header=1)
    report("原始行数", len(raw))

    df = raw.copy()
    # 文本型金额 / 数量 → 数值
    df["实付金额"] = pd.to_numeric(df["实付金额"], errors="coerce")
    df["下单数量"] = pd.to_numeric(df["下单数量"], errors="coerce")
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    # 脏数据打标：金额非法、数量为0、商品id缺失、ip异常
    problems = {
        "金额缺失或非正": df["实付金额"].isna() | (df["实付金额"] <= 0),
        "下单数量为0": df["下单数量"].fillna(0) <= 0,
        "商品id缺失": df["商品id"].isna(),
        "ip地址异常": df["ip地址"].astype(str).str.contains("-911", na=False),
    }
    for name, mask in problems.items():
        report(name, int(mask.sum()))
    dirty = np.logical_or.reduce(list(problems.values()))

    # 日期派生列（Power Query 添加自定义列）
    df["年月"] = df["order_date"].dt.strftime("%Y-%m")
    df["星期"] = df["order_date"].dt.day_name()
    df["季度"] = df["order_date"].dt.quarter

    clean = df.loc[~dirty].copy()
    clean["实付金额"] = clean["实付金额"].round(2)
    audit.append(("订单清洗", len(raw), len(clean)))

    report("清洗后有效行", len(clean))
    report("剔除脏数据行", int(dirty.sum()))
    save_csv(clean, "exp10_订单清洗_结果", HERE)

    problem_counts = pd.DataFrame({
        "问题类型": list(problems.keys()),
        "记录数": [int(m.sum()) for m in problems.values()],
    })
    save_csv(problem_counts, "exp10_脏数据统计", HERE)
    return clean, problem_counts


# ---------------------------------------------------------------------------
# 3. 横向合并：选课表 ↔ 学生表 ↔ 课程表（SQL/Power Query Merge）
# ---------------------------------------------------------------------------
def etl_horizontal_merge():
    section("ETL 3：横向合并（选课 ↔ 学生 ↔ 课程）")
    course = read_excel(D / "横向合并练习.xlsx", sheet_name="课程表")
    student = read_excel(D / "横向合并练习.xlsx", sheet_name="学生表")
    enroll = read_excel(D / "横向合并练习.xlsx", sheet_name="选课表")
    for name, df in [("课程表", course), ("学生表", student), ("选课表", enroll)]:
        report(f"{name}行数", len(df))

    # 选课表为事实表，分别左连接学生维表与课程维表
    merged = enroll.merge(student, on="学号", how="left").merge(course, on="课程号", how="left")
    cols = ["学号", "姓名", "性别", "系别", "课程号", "课程名", "学分", "成绩"]
    merged = merged[cols]
    audit.append(("横向合并-选课", len(enroll), len(merged)))

    print(merged.head(10).to_string(index=False))
    report("合并后行数", len(merged))
    save_csv(merged, "exp10_横向合并_选课成绩", HERE)
    return merged


# ---------------------------------------------------------------------------
# 4. 纵向合并：同名字段 concat；异名字段先 rename 再 concat
# ---------------------------------------------------------------------------
def etl_vertical_append():
    section("ETL 4：纵向合并（同名字段 / 异名字段）")
    q1 = read_excel(D / "纵向合并_同名字段.xlsx", sheet_name="第一季度")
    q2 = read_excel(D / "纵向合并_同名字段.xlsx", sheet_name="第二季度")
    same = pd.concat([q1, q2], ignore_index=True)
    same.insert(0, "来源季度", ["第一季度"] * len(q1) + ["第二季度"] * len(q2))
    audit.append(("纵向合并-同名字段", len(q1) + len(q2), len(same)))
    save_csv(same, "exp10_纵向合并_同名字段", HERE)
    print(same.to_string(index=False))

    q1b = read_excel(D / "纵向合并_异名字段.xlsx", sheet_name="第一季度")
    q2b = read_excel(D / "纵向合并_异名字段.xlsx", sheet_name="第二季度")
    # 第二季度用"金额"列，需先重命名为"销售额"才能纵向对齐
    q2b = q2b.rename(columns={"金额": "销售额"})
    diff = pd.concat([q1b, q2b], ignore_index=True)
    diff.insert(0, "来源季度", ["第一季度"] * len(q1b) + ["第二季度"] * len(q2b))
    audit.append(("纵向合并-异名字段", len(q1b) + len(q2b), len(diff)))
    save_csv(diff, "exp10_纵向合并_异名字段", HERE)
    print("\n异名字段（rename 后）:")
    print(diff.to_string(index=False))
    return same, diff


# ---------------------------------------------------------------------------
# 5. 清洗前后对照图
# ---------------------------------------------------------------------------
def make_audit_chart(problem_counts):
    section("绘制 ETL 前后对照图")
    audit_df = pd.DataFrame(audit, columns=["步骤", "处理前行数", "处理后行数"])
    save_csv(audit_df, "exp10_ETL行数对照", HERE)

    fig, axes = plt.subplots(1, 2, figsize=(14, 5))
    x = np.arange(len(audit_df))
    axes[0].bar(x - .18, audit_df["处理前行数"], .36, label="处理前", color="#4C72B0")
    axes[0].bar(x + .18, audit_df["处理后行数"], .36, label="处理后", color="#55A868")
    axes[0].set_xticks(x)
    axes[0].set_xticklabels(audit_df["步骤"], rotation=20, ha="right", fontsize=8)
    axes[0].set_title("各 ETL 步骤处理前后行数")
    axes[0].legend(fontsize=8)

    axes[1].bar(problem_counts["问题类型"], problem_counts["记录数"], color="#C44E52")
    axes[1].set_title("订单数据脏数据统计")
    axes[1].tick_params(axis="x", rotation=20)
    fig.tight_layout()
    save_fig(fig, "exp10_ETL前后对照", HERE)
    plt.close(fig)


def main():
    split = etl_split_columns()
    clean, problems = etl_clean_orders()
    merged = etl_horizontal_merge()
    same, diff = etl_vertical_append()
    make_audit_chart(problems)

    section("完成")
    report("订单拆分后行数", len(split))
    report("订单清洗后有效行", len(clean))
    report("选课合并行数", len(merged))
    report("纵向合并行数(同/异名)", f"{len(same)} / {len(diff)}")
    print("  已输出 6 份清洗后 CSV 与前后对照图。")


if __name__ == "__main__":
    main()
