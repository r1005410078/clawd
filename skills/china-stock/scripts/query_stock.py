import akshare as stock
import sys
import json

def get_stock_info(keyword):
    try:
        # 获取实时行情快照
        df = stock.stock_zh_a_spot_em()
        
        # 匹配代码或名称
        res = df[(df['代码'] == keyword) | (df['名称'] == keyword)]
        
        if res.empty:
            return {"error": f"未找到股票: {keyword}"}
        
        row = res.iloc[0]
        data = {
            "名称": row['名称'],
            "代码": row['代码'],
            "最新价": row['最新价'],
            "涨跌幅": f"{row['涨跌幅']}%",
            "最高": row['最高'],
            "最低": row['最低'],
            "成交量": f"{row['成交量']} 手",
            "成交额": f"{row['成交额']/10000:.2f} 万元"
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
