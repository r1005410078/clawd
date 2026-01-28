import efinance as ef
import json
import pandas as pd

def get_hottest_concepts():
    try:
        # 获取板块行情
        df = ef.stock.get_realtime_quotes('概念板块')
        
        # 打印列名以便修正
        # print(df.columns)
        
        # 根据经验，板块行情的列名通常是 '板块名称' 或 '名称'
        name_col = '板块名称' if '板块名称' in df.columns else '名称'
        change_col = '涨跌幅'
        volume_col = '成交额'
        
        # 按涨跌幅降序
        top_gainers = df.sort_values(by=change_col, ascending=False).head(8)
        
        results = []
        for _, row in top_gainers.iterrows():
            results.append({
                "板块": row[name_col],
                "涨跌幅": f"{row[change_col]}%",
                "成交额": f"{float(row[volume_col])/100000000:.2f} 亿元"
            })
            
        return {"top_sectors": results}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print(json.dumps(get_hottest_concepts(), ensure_ascii=False, indent=2))
