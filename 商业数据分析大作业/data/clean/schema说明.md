# data/clean 数据字典与 Schema 说明

本目录存放 `scripts/01_load.py` 与 `scripts/02_clean.py` 生成的清洗中间件（pickle）。这些中间件不进入公开仓库，运行 `python run_all.py` 可完整重建。

## 一、清洗后基表（pandas DataFrame → pickle）

| 文件 | 行数 | 主要字段 |
|---|---|---|
| `customers.pkl` | 99,441 | `customer_id`、`customer_unique_id`、`customer_zip_code_prefix`、`customer_city`、`customer_state` |
| `orders.pkl` | 99,441 | `order_id`、`customer_id`、`order_status`、4 个时间戳字段 |
| `items.pkl` | 112,650 | `order_id`、`order_item_id`、`product_id`、`seller_id`、`shipping_limit_date`、`price`、`freight_value` |
| `payments.pkl` | 103,886 | `order_id`、`payment_sequential`、`payment_type`、`payment_installments`、`payment_value` |
| `reviews.pkl` | 99,224 | `review_id`、`order_id`、`review_score`、评论文本与时间戳 |
| `products.pkl` | 32,951 | `product_id`、品类、名称/描述长度、照片数、长宽高重量 |
| `sellers.pkl` | 3,095 | `seller_id`、`seller_zip_code_prefix`、`seller_city`、`seller_state` |
| `translation.pkl` | 71 | `product_category_name`、`product_category_name_english` |

关键治理规则：

- 用户键统一使用 `customer_unique_id`（跨订单真实用户），`customer_id` 仅为订单级标识。
- 商品表与支付表分别按 `order_id` 预聚合后再与订单表一对一连接，避免行放大导致金额虚增。
- 品类缺失标记 `unknown`；签收时间缺失不插补，仅 `delivered` 订单进入营收与留存计算。
- 地理表不进入主模型，改用客户州字段，避免 100 万行地理数据造成笛卡尔膨胀。

## 二、派生结果表（`outputs/tables/`）

- `orders_fact.csv`：订单级事实表，含 `item_total`、`freight_total`、`n_items`、`gmv`、`purchase_month`、`delivery_days`、`is_late` 等 35 个字段。
- `user_rfm.csv`：用户级 RFM 基表，含 `recency`、`frequency`、`monetary`、`R`/`F`/`M` 打分、`segment`、`cluster`、`first_cohort` 等 18 个字段。
- `rfm_segments.csv`：八分层汇总（用户数、GMV、占比、客单价）。
- `cohort_matrix.csv` / `cohort_long.csv`：14 个首购同期群 × M0—M6 留存矩阵及长表。
- `metrics_clean.json` / `metrics_models.json`：清洗审计指标与模型回测指标。
- `olist_clean_sample.db`：轻量 SQLite 样本库（5,000 行订单 + 5,000 行用户及全部聚合表），用于快速查看 schema 与驱动 Streamlit 大屏。

## 三、数据来源与许可

原始数据来自 Kaggle `olistbr/brazilian-ecommerce`，许可 CC BY-NC-SA 4.0，仅用于课程学习与非商业研究。详见 [`../../docs/数据来源合规声明.md`](../../docs/数据来源合规声明.md)。
