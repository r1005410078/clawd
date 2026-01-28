import akshare as stock_ak
import json
import pandas as pd

def get_ak_hottest():
    try:
        # 获取东方财富-沪深京 A 股板块行情
        # 这里获取行业板块或概念板块
        df = stock_ak.stock_board_concept_name_em()
        
        # 获取具体的行情数据比较复杂，我们直接获取 A 股全市场，然后按涨幅排序看所属板块
        df_spot = stock_ak.stock_zh_a_spot_em()
        
        # 统计涨幅最大的股票所属的行业/概念
        # 由于 spot 数据不直接带板块，我们换一个思路：
        # 获取行业板块行情
        df_board = stock_ak.stock_board_industry_name_em()
        
        # 排序：涨跌幅
        df_board = df_board.sort_values(by='涨跌幅', ascending=False).head(10)
        
        results = []
        for _, row in df_board.iterrows():
            results.append({
                "板块": row['板块名称'],
                "涨跌幅": f"{row['涨跌幅']}%",
                "成交额": f"{row['成交额']/100000000:.2f} 亿元",
                "上涨家数": int(row['上涨家数']),
                "领涨股": row['领涨股票']
            })
            
        return {"top_sectors": results}
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print(json.dumps(get_ak_hottest(), ensure_ascii=False, indent=2))
