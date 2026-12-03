# data/raw

本目录用于存放 Olist 原始 CSV。原始数据受 CC BY-NC-SA 4.0 约束，**不进入公开 Git 仓库**。

## 获取

```bash
python scripts/00_download.py
```

脚本通过 Kaggle 官方 API 公开下载端点获取 `olistbr/brazilian-ecommerce` 的 ZIP 包并解压，得到：

- `olist_orders_dataset.csv`
- `olist_customers_dataset.csv`
- `olist_order_items_dataset.csv`
- `olist_order_payments_dataset.csv`
- `olist_order_reviews_dataset.csv`
- `olist_products_dataset.csv`
- `olist_sellers_dataset.csv`
- `olist_geolocation_dataset.csv`
- `product_category_name_translation.csv`

## 许可与用途

- 许可：CC BY-NC-SA 4.0
- 用途：课程学习与非商业研究
- 隐私：数据已匿名化；不做重识别、不展示可识别个人信息
- 再分发：请勿将原始 CSV 上传到公开仓库或用于商业用途
