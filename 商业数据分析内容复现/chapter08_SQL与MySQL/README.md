# 第 8 章：SQL 语言基础与 MySQL 入门 —— pandas 等价实现

## 概述

本目录把教材《CDA 一级认证教材：商业数据分析》第 8 章的 SQL 案例，用 **pandas 作为"内存版 SQL 引擎"** 逐条翻译。不依赖 MySQL 服务，直接在共享数据上复现每一类 SQL 语句，便于对照学习。

## 文件说明

| 文件 | 说明 |
| --- | --- |
| `data/SQL基础语法.sql` | 教材原 SQL 语句（脚本会读取并打印章节大纲） |
| `data/create_table.sql` | 教材建表语句（供参考） |
| `exp01_SQL基础等价pandas.py` | 主实验脚本：SQL 语句族 → pandas 等价操作 |
| `outputs/*.csv` | 汇总结果（日聚合 HAVING、按周几金额、销售利润率） |
| `outputs/*.png` | 图表（按周几交易金额分布、销售利润率/散点） |

## 数据来源

- `data/shared/sale.csv`：销售表 `year, market, sale, profit`（UTF/GBK 自动识别）。
- `data/shared/bank/trans.csv`：交易流水，约 58MB / 105 万行；`amount`、`balance` 带千分位逗号。
- `data/shared/bank/{accounts,district,loans,card,disp,clients}.csv`：账户、地区、贷款、银行卡、客户等表（GBK 编码）。

> 为控制内存，`trans.csv` 采用 **分块读取（300000 行/块）+ 按需筛选 + 只取所需列**：
> 一次遍历同时积累"1998-12 房屋贷款窄表"、"按日聚合计数与金额和"、"违约账户交易样本"三份小数据。

## SQL → pandas 映射速查

| SQL（教材） | pandas 等价写法 |
| --- | --- |
| `SELECT 列 / *` | `df[cols]` / `df` |
| `DISTINCT year` | `df["year"].drop_duplicates()` |
| `WHERE year=2012` | `df.loc[df["year"].eq(2012)]` |
| `date BETWEEN '1998-12-01' AND '1998-12-31'` | `df["date"].between("1998-12-01", "1998-12-31")` |
| `ORDER BY year` | `df.sort_values("year")` |
| `profit/sale AS rate` | `df.assign(rate=df.profit/df.sale)` |
| `weekday(date)` | `df["date"].dt.day_of_week`（周一=0 … 周日=6） |
| `CASE WHEN ... THEN '周末' ... END` | `np.where(weekday.isin([5,6]), "周末", "工作日")` |
| `GROUP BY date + COUNT/AVG/SUM` | `df.groupby("date").agg(...)`（分块时累加计数与和，最后算均值） |
| `HAVING COUNT > 300` | `agg_df.loc[agg_df["COUNT_of_account_id"].gt(300)]` |
| `INNER/LEFT JOIN` | `pd.merge(..., how="inner"/"left")` |
| 非等值 JOIN | 先 `merge` 键，再按日期条件布尔过滤 |
| `WHERE account_id IN (子查询)` | `df["account_id"].isin(subquery_accounts)` |
| `row_number()/rank() OVER (PARTITION BY ...)` | `groupby(...).cumcount()+1` / `groupby(...).rank()` |
| `UNION` | `pd.concat([...]).drop_duplicates()` |
| `CREATE TABLE ... AS SELECT` | 赋值给新的 DataFrame（内存物化） |

## 运行方式

```bash
cd chapter08_SQL与MySQL
python exp01_SQL基础等价pandas.py
```

脚本从各自目录运行，通过 `sys.path` 引用仓库根目录的 `common/utils.py`（自动设置中文字体、GBK 编码识别、图表/CSV 保存）。

## 运行结果要点

- `year=2012` 命中 4 行；`rate < 0.07` 命中 1 行（2012-东）。
- 1998-12 且 `房屋贷款` 的交易 3275 笔；周末/工作日重编码与 MySQL `CASE` 完全一致。
- 按日 `COUNT > 300` 的日期共 764 天。
- 违约贷款账户（`status='B'`）交易样本与全量计数对应 `IN` 子查询案例。
