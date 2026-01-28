---
name: china-stock
description: 查询中国 A 股市场的股票实时行情。支持通过股票名称（如“贵州茅台”）或股票代码（如“600519”）进行查询。
---

# 中国股票查询技能

这个技能允许助手通过调用本地 Python 脚本抓取 AkShare 的数据来提供实时的股市行情。

## 使用方法

1. **按名称查询**：当用户问“茅台现在的价格是多少”或“查一下腾讯”。
2. **按代码查询**：当用户提供 6 位代码时，如“查询 000001”。

## 执行逻辑

调用本地虚拟环境中的脚本：
`source .venv_stocks/bin/activate && python3 skills/china-stock/scripts/query_stock.py <keyword>`

## 输出规范

返回包含最新价、涨跌幅、成交额等核心指标的简报。
