# 第12章 数据模型与数据建模（Python 迁移）

本章教材为阿里云《数据中台零售数据模型白皮书》。Python 迁移为一个可运行的
**维度建模（Kimball）演示**，覆盖白皮书核心概念。

## 实验脚本

`exp01_维度建模.py`：

1. **粒度声明**：事实表粒度 = 一个(年份 × 市场)组合的销售额与利润。
2. **星型模型**：构建 `fact_sales` 事实表 + `dim_time` 时间维 + `dim_market` 地区维（代理键）。
3. **星型 vs 雪花**：把地区维的"大区"属性拆成独立大区维，对比两种建模取舍。
4. **SCD Type 2**：生成带生效期(`valid_from`/`valid_to`/`is_current`)的维度历史，演示缓慢变化维。
5. **Cube 上卷**：`groupby` 按年×大区汇总 + `pivot_table` 生成销售额透视立方体，并画热力图。
6. 用 matplotlib 绘制星型模式图（事实表居中、维度框围绕、连线表示外键关系）。

## 数据来源

- `../data/shared/sale.csv`（GBK）：`year`/`market`/`sale`/`profit`，12 行年度-地区销售数据。
- 产品维/客户维在该数据集中不适用，图中以"示意"框展示一致维度(conformed dimension)概念；
  `data/shared/bank/` 下的零售客户表可进一步扩展客户维。

## 输出（`outputs/`）

- `exp01_fact_sales.csv`、`exp01_dim_time.csv`、`exp01_dim_market.csv`
- `exp01_snowflake_dim_market.csv`、`exp01_dim_region.csv`
- `exp01_dim_market_scd2.csv`
- `exp01_cube_rollup.csv`、`exp01_cube_pivot.csv`
- `exp01_星型模型图.png`、`exp01_Cube热力图.png`

运行：`python exp01_维度建模.py`。
