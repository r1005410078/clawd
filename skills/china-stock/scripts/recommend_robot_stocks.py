import efinance as ef
import sys
import json
import pandas as pd

def get_robot_hot_stocks():
    try:
        robot_codes = ["002050", "601689", "002896", "603728", "688017", "002472", "688160", "002747", "603662", "300660", "002553", "603667"]
        df = ef.stock.get_latest_quote(robot_codes)
        
        # 打印列名以便调试（仅在本地查看，实际返回 JSON）
        # print(df.columns)
        
        result_list = []
        for _, row in df.iterrows():
            result_list.append({
                "名称": row.get('股票名称', row.get('名称', 'N/A')),
                "代码": row.get('股票代码', row.get('代码', 'N/A')),
                "最新价": row.get('最新价', 0),
                "涨跌幅": row.get('涨跌幅', 0),
                "成交额": float(row.get('成交额', 0))
            })
            
        # 按照成交额排序
        result_list.sort(key=lambda x: x['成交额'], reverse=True)
        
        # 格式化输出
        for item in result_list:
            item['成交额'] = f"{item['成交额']/100000000:.2f} 亿元"
            item['涨跌幅'] = f"{item['涨跌幅']}%"
            
        return {"stocks": result_list[:8]} # 返回前8名
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    result = get_robot_hot_stocks()
    print(json.dumps(result, ensure_ascii=False, indent=2))
