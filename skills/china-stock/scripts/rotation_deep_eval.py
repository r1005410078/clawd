import efinance as ef
import json
import os
import pandas as pd

os.environ['no_proxy'] = '*'

def get_score(row):
    score = 70
    change = float(row.get('涨跌幅', 0))
    if change > 0: score += 5
    if change > 2: score += 5
    if change < -2: score -= 10
    
    price = float(row.get('最新价', 0))
    low = float(row.get('最低', 0))
    high = float(row.get('最高', 0))
    if high > low:
        pos = (price - low) / (high - low)
        if pos < 0.2: score -= 5
        if pos > 0.8: score += 5
    return score

def deep_rotation_eval():
    portfolio_codes = ["002050", "603236", "603068", "601698"]
    candidate_codes = ["601689", "688041", "688568", "600879", "688981"]
    all_codes = list(set(portfolio_codes + candidate_codes))
    
    try:
        df = ef.stock.get_latest_quote(all_codes)
        if df is None or df.empty:
            return {"error": "数据抓取失败"}
            
        # 统一列名映射
        col_map = {
            '代码': '股票代码',
            '名称': '股票名称',
        }
        for k, v in col_map.items():
            if k in df.columns:
                df.rename(columns={k: v}, inplace=True)

        eval_results = []
        for _, row in df.iterrows():
            code = row.get('股票代码', 'N/A')
            eval_results.append({
                "名称": row.get('股票名称', 'N/A'),
                "代码": code,
                "价格": row.get('最新价', 0),
                "涨跌幅": f"{row.get('涨跌幅', 0)}%",
                "成交额": f"{float(row.get('成交额', 0))/100000000:.2f} 亿",
                "分值": get_score(row),
                "持仓": "是" if code in portfolio_codes else "否"
            })
            
        return eval_results
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print(json.dumps(deep_rotation_eval(), ensure_ascii=False, indent=2))
