import efinance as ef
import sys
import json

def get_stock_info(keyword):
    try:
        df = ef.stock.get_latest_quote(keyword)
        if df is None or len(df) == 0:
            return {"error": f"未找到股票: {keyword}"}
        
        row = df.iloc[0]
        # 尝试匹配常用的列名
        data = {
            "名称": row.get('股票名称', row.get('名称', '未知')),
            "代码": row.get('股票代码', row.get('代码', '未知')),
            "最新价": row.get('最新价', 'N/A'),
            "涨跌幅": f"{row.get('涨跌幅', '0')}%",
            "最高": row.get('最高', 'N/A'),
            "最低": row.get('最低', 'N/A'),
            "成交额": f"{float(row.get('成交额', 0))/10000:.2f} 万元" if row.get('成交额') else "0",
            "更新时间": row.get('更新时间', 'N/A')
        }
        return data
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(json.dumps({"error": "请输入股票代码或名称"}))
    else:
        result = get_stock_info(sys.argv[1])
        print(json.dumps(result, ensure_ascii=False, indent=2))
