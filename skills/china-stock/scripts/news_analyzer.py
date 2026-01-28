import efinance as ef
import sys
import json
import os

os.environ['no_proxy'] = '*'

def get_stock_news(keyword):
    try:
        # 获取个股最新的新闻摘要
        df = ef.stock.get_latest_news(keyword, count=3)
        if df is None or df.empty:
            return []
        
        news_list = []
        for _, row in df.iterrows():
            news_list.append({
                "标题": row.get('新闻标题', '无'),
                "发布时间": row.get('发布时间', '无'),
                "链接": row.get('新闻链接', '')
            })
        return news_list
    except:
        return []

def analyze_portfolio_news():
    portfolio = {
        "002050": "三花智控",
        "600941": "中国移动",
        "603068": "博通集成",
        "601698": "中国卫通"
    }
    
    analysis = {}
    for code, name in portfolio.items():
        news = get_stock_news(name)
        analysis[name] = news
    return analysis

if __name__ == "__main__":
    print(json.dumps(analyze_portfolio_news(), ensure_ascii=False, indent=2))
