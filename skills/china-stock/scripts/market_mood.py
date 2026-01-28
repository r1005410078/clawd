import efinance as ef
import pandas as pd
import json
import os

os.environ['no_proxy'] = '*'

def get_market_mood():
    # Major Indices: ShangHai, ChiNext, S&P500 (Proxy if avail), HengSeng
    # efinance codes: 
    # SH: 1.000001
    # SZ: 0.399001
    # ChiNext: 0.399006
    
    indices = {
        "1.000001": "上证指数",
        "0.399006": "创业板指"
    }
    
    mood = {}
    
    try:
        for code, name in indices.items():
            # Get latest quote
            df = ef.stock.get_latest_quote(code)
            if df is not None and not df.empty:
                # df columns: 代码, 名称, 涨跌幅, 最新价, ...
                change = df['涨跌幅'].values[0]
                price = df['最新价'].values[0]
                mood[name] = {
                    "price": price,
                    "change": change,
                    "status": "Bullish" if change > 0.5 else ("Bearish" if change < -0.5 else "Neutral")
                }
    except Exception as e:
        mood["error"] = str(e)
        
    return mood

if __name__ == "__main__":
    print(json.dumps(get_market_mood(), ensure_ascii=False, indent=2))
