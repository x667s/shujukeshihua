# 第 1 章 数据分析思维 —— Python 实验

本章把教材中 Power BI / Excel 的"数据模型"案例迁移为可运行的 Python 脚本，
用 pandas 显式构建关系模型与星型维度模型，并输出业务指标表与图表。

## 环境

- Python 3 + pandas 3.1.1 / numpy / matplotlib / openpyxl
- 公共工具位于 `../common/utils.py`（中文字体、GBK 智能读取、结果保存）

## 实验一：`exp01_关系模型演示.py`

**数据源**：`../data/shared/bank/` 下的 8 个 CSV（accounts、card、clients、
disp、district、loans、order、trans）。其中 `trans.csv` 约 60MB、GBK 编码，
金额字段含 `"1,000"` 这类千分位字符串。

**内容**：
1. 用 `read_csv(..., usecols=..., dtype=...)` 低内存读取交易明细，并清洗千分位金额；
2. 沿主外键链路 `clients → disp → accounts → trans / loans / card` 构建规范化模型；
3. 先在账户粒度聚合交易/贷款，再汇总到客户与行政区，避免多对多连接导致的重复计量；
4. 量化"直接拉平"造成的数据膨胀：交易金额虚高约 **18.5%**（`rel_flatten_pitfall.csv`）；
5. 统计贷款状态分布、卡种 × 发行年份分布。

**输出**（`outputs/`）：
- 表：`rel_client_metrics.csv`、`rel_district_metrics.csv`、`rel_flatten_pitfall.csv`、
  `rel_loan_status.csv`、`rel_card_by_year.csv`
- 图：`rel_district_transactions.png`、`rel_loan_status.png`、`rel_card_by_year.png`

## 实验二：`exp02_维度模型演示.py`

**数据源**：`data/商场销售数据表.xlsx`，含 品牌、类别、商铺城市、产品信息表、
产品销售数据表（12,960 行）、日期表 共 6 个工作表。

**内容**：
1. 以"产品销售数据表"为事实表，统一连接键（小写 `a001` → 大写 `A001`、列名去空格）；
2. 连接产品/品牌/类别/城市/日期 5 个维度表，断言维表键唯一、连接后行数不变，构建星型模型；
3. 派生毛利 = 销售额 − 销售数量 × 采购单价；
4. 按品牌、类别、城市、月/季度汇总销售额、销量、毛利、毛利率与占比；
5. 输出"品牌 × 类别"销售额透视表（对应 Power BI 矩阵视觉）。

**输出**（`outputs/`）：
- 表：`dim_sales_by_brand.csv`、`dim_sales_by_category.csv`、`dim_sales_by_city.csv`、
  `dim_sales_by_month.csv`、`dim_sales_by_quarter.csv`、`dim_pivot_brand_category.csv`、
  `dim_star_schema_fact.csv`（完整星型事实表）
- 图：`dim_brand_sales_margin.png`、`dim_category_share.png`、`dim_city_sales.png`、
  `dim_monthly_trend.png`、`dim_brand_category_matrix.png`

## 运行

在任意目录执行均可（脚本内部已处理路径）：

```bash
cd "E:/workBy/商业数据分析实现/chapter01_数据分析思维"
python exp01_关系模型演示.py
python exp02_维度模型演示.py
```

所有输出均写入本章 `outputs/` 目录，不修改 `common/` 或其他章节数据。
