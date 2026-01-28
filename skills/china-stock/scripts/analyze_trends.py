import efinance as ef
import sys
import json
import pandas as pd

def analyze_robot_trends():
    try:
        robot_codes = ["002050", "601689", "002896", "603728", "688017", "002472", "688160", "002747", "603662", "300660", "002553", "603667"]
        
        results = []
        for code in robot_codes:
            # 获取最近 10 天的日 K 线
            df = ef.stock.get_quote_history(code, beg='20260101')
            if df is None or df.empty:
                continue
            
            recent = df.tail(5)
            # 计算 5 日涨跌幅
            price_now = recent.iloc[-1]['收盘']
            price_5d_ago = recent.iloc[0]['开盘']
            trend_5d = ((price_now - price_5d_ago) / price_5d_ago) * 100
            
            results.append({
                "名称": recent.iloc[-1]['股票名称'],
                "代码": code,
                "最新价": price_now,
                "5日涨跌": f"{trend_5d:.2f}%",
                "趋势": "上涨" if trend_5d > 0 else "回调"
            })
            
        return {"trends": results}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    result = analyze_robot_trends()
    print(json.dumps(result, ensure_ascii=False, indent=2))
