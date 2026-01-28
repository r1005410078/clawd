import akshare as ak
import sys
import json
import os

os.environ['no_proxy'] = '*'

def get_ak_money_flow(code):
    try:
        # 获取资金流向
        df = ak.stock_individual_fund_flow(stock=code, market="sz" if code.startswith("00") or code.startswith("30") else "sh")
        if df is not None and not df.empty:
            row = df.iloc[-1] # 获取最新一行
            flow = float(row['主力净流入'])
            return f"{flow/10000:.2f} 万元"
    except:
        pass
    return "N/A"

if __name__ == "__main__":
    print(get_ak_money_flow(sys.argv[1]))
