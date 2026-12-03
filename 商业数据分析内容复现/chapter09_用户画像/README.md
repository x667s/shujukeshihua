# 第 9 章：用户画像专题 —— 信用卡客户画像宽表（pandas 实现）

## 概述

把教材《信用卡客户画像.sql》的两套 SQL 实现（第一套简单版、第二套 CDA 图书配套进阶版）
完整迁移到 pandas，在共享银行数据上生成信用卡客户画像宽表，并输出用户画像标签说明、
按性别/年龄段的汇总统计与分布图表。

## 核心原则：时点数据（Point-in-Time）

画像特征必须站在**发卡时点**取数，不能混入发卡之后的信息（否则就是"未来函数"）：

- SQL 用 `a.issued > c.date` 只保留发卡**之前**的交易；
- 窗口特征用 `c.date > a.issued - 180`（简单版）或 `datediff(issued,date) < 365`（进阶版）；
- 发卡时年龄 = `datediff(issued, birth_date)/365`，同样以发卡日为基准。

代码在 `load_card_trans` → `t["trans_date"] < t["issued"]` 处严格施加这一过滤。

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `data/信用卡客户画像.sql` | 教材原 SQL（两套实现，脚本会读取确认来源） |
| `exp01_信用卡客户画像.py` | 主实验脚本 |
| `outputs/creditcard_profile_simple.csv` | 简单版画像宽表（180 天窗口，group by 含 card_type） |
| `outputs/creditcard_profile_advanced.csv` | 进阶版宽表 `Creditcard`（365 天窗口，var1⋈var2⋈var3） |
| `outputs/profile_summary_by_sex_ageband.csv` | 按性别 × 年龄段的汇总统计 |
| `outputs/profile_*.png` | 年龄分布、R 间隔分布、出入账比例分布、客群分群图 |

## 数据来源与处理

- `data/shared/bank/{card,disp,clients,trans}.csv`（GBK 编码）。
- `trans.csv` 约 58MB / 105 万行、金额带千分位逗号：采用 **分块读取（30 万行/块）
  + 只保留卡账户（892 个）+ 按需取列**，共筛出 221,938 行卡账户交易；
  施加时点过滤后剩 134,325 行参与画像计算，内存安全。

## 用户画像标签（特征）含义

| 字段 | 标签含义 |
| --- | --- |
| `sex` | 性别标签 |
| `age` | 发卡时年龄标签（时点数据） |
| `年龄段` | 年龄分箱：<25 / 25-35 / 35-45 / 45-55 / 55+ |
| `card_type` | 卡种标签：普通卡 / 青年卡 / 金卡 |
| `last_days` | R：发卡前最后一次交易距发卡天数（R 越小越活跃） |
| `balance` | 开卡时账户余额（末日多笔取均值） |
| `trans_count` | 开卡后窗口内现金交易笔数 |
| `trans_in_amount` / `trans_in_count` | 窗口内总入账（教材口径 `type='借'`） |
| `trans_out_amount` / `trans_out_count` | 窗口内总出账（教材口径 `type='贷'`） |
| `out_ratio` | 出账 / 平均资产额 |
| `out_in_ratio` | 出账 / 入账比例（消费倾向） |

> 借贷语义沿用教材：`借 = 入账(in)`、`贷 = 出账(out)`；分母为 0 时比例置 NaN。

## SQL → pandas 关键映射

| SQL | pandas |
| --- | --- |
| `datediff(issued,birth_date)/365` | `(issued - birth_date).dt.days / 365` |
| `left join disp/clients` | `merge(..., how="left")` |
| `a.issued > c.date` | `t["trans_date"] < t["issued"]` |
| 末日多笔 `avg(balance)` | `last_rows.groupby(...).agg(balance=("balance","mean"))` |
| `SUM(IF(type='借',amount,0))` | `np.where(type.eq('借'), amount, 0)` 后 `groupby.sum()` |
| `HAVING`/除法除零 | `safe_div()` 置 NaN |
| `create table Creditcard ... left join var2/var3` | `var1.merge(var2).merge(var3)` |

## 运行方式

```bash
cd chapter09_用户画像
python exp01_信用卡客户画像.py
```

脚本从自身目录运行，通过 `sys.path` 引用仓库根 `common/utils.py`。

## 运行结果要点

- 892 张卡全部映射到独立账户；年龄范围约 12.6 ~ 80.9 岁。
- 末日重复交易共 **1175 行**（与教材 SQL 注释一致），进阶版 `avg(balance)` 去重后 892 行。
- 进阶版 `Creditcard` 宽表 892 行，含性别、年龄、R、余额、180/365 天窗口交易统计等标签。
- 汇总统计覆盖 10 个性别 × 年龄段组合。
