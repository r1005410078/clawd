import akshare as ak
import sys
import json
import os

os.environ['no_proxy'] = '*'

def get_real_impact_news():
    impact_data = {}
    
    # 关注的行业关键词
    keywords = ["机器人", "卫星通讯", "6G", "半导体芯片", "人形机器人"]
    
    try:
        # 获取最新的行业宏观动态
        news_df = ak.stock_telegraph_cls() # 财联社电报（极快且专业）
        
        relevant_news = []
        for _, row in news_df.head(50).iterrows():
            content = row['内容']
            for kw in keywords:
                if kw in content:
                    relevant_news.append({
                        "核心": kw,
                        "内容": content[:150] + "...",
                        "时间": row['发布日期'] + " " + row['发布时间']
                    })
                    break
        return relevant_news
    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    print(json.dumps(get_real_impact_news(), ensure_ascii=False, indent=2))
