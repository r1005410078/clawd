import efinance as ef
import akshare as ak
import sys
import json
import os

# 强制绕过代理
os.environ['no_proxy'] = '*'

def get_money_flow(code):
    """获取主力资金流向"""
    try:
        df = ef.stock.get_latest_bill(code)
        if df is None or df.empty:
            return "N/A"
        row = df.iloc[0]
        # 主力净流入 = 超大单净流入 + 大单净流入
        main_flow = float(row.get('主力净流入', 0))
        return f"{main_flow/10000:.2f} 万元"
    except:
        return "N/A"

def get_stock_info(keyword):
    # 尝试 efinance
    try:
        df = ef.stock.get_latest_quote(keyword)
        if df is not None and not df.empty:
            row = df.iloc[0]
            code = row.get('股票代码', row.get('代码', ''))
            data = {
                "名称": row.get('股票名称', row.get('名称', '未知')),
                "代码": code,
                "最新价": row.get('最新价', 'N/A'),
                "涨跌幅": f"{row.get('涨跌幅', '0')}%",
                "主力资金": get_money_flow(code),
                "更新时间": row.get('更新时间', 'N/A'),
                "数据源": "efinance"
            }
            return data
    except:
        pass

    # 尝试 akshare 作为回退
    try:
        df = ak.stock_zh_a_spot_em()
        res = df[(df['代码'] == keyword) | (df['名称'] == keyword)]
        if not res.empty:
            row = res.iloc[0]
            data = {
                "名称": row['名称'],
                "代码": row['代码'],
                "最新价": row['最新价'],
                "涨跌幅": f"{row['涨跌幅']}%",
                "主力资金": "需进阶查询",
                "更新时间": "实时",
                "数据源": "akshare"
            }
            return data
    except:
        pass

    return {"error": f"未找到股票: {keyword}"}

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "请输入股票代码或名称"}))
    else:
        result = get_stock_info(sys.argv[1])
        print(json.dumps(result, ensure_ascii=False, indent=2))
