import efinance as ef
import mplfinance as mpf
import pandas as pd
import sys
import os

# 强制绕过代理
os.environ['no_proxy'] = '*'

def generate_k_line(code, name):
    try:
        # 获取最近 60 天的数据
        df = ef.stock.get_quote_history(code)
        if df is None or df.empty:
            print(f"Error: 无法获取 {name} 的历史数据")
            return
            
        # 转换格式以符合 mplfinance 要求
        df = df[['日期', '开盘', '收盘', '最高', '最低', '成交量']]
        df.columns = ['Date', 'Open', 'Close', 'High', 'Low', 'Volume']
        df['Date'] = pd.to_datetime(df['Date'])
        df.set_index('Date', inplace=True)
        
        # 路径
        output_path = f"skills/china-stock/assets/{code}_kline.png"
        
        # 绘制
        mpf.plot(df.tail(30), type='candle', style='charles', 
                 title=f'{name} ({code}) - Last 30 Days',
                 ylabel='Price (RMB)',
                 volume=True,
                 ylabel_lower='Volume',
                 savefig=output_path)
        
        print(output_path)
    except Exception as e:
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python generate_chart.py <code> <name>")
    else:
        generate_k_line(sys.argv[1], sys.argv[2])
