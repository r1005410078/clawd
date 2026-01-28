import efinance as ef
import pandas as pd
import numpy as np
import os
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')
os.environ['no_proxy'] = '*'

# --- Configuration ---
BACKTEST_DAYS = 365  # Test last 1 year to cover various market conditions
# Stocks to test: Your portfolio + common tech stocks (high volatility)
TEST_CODES = ["002050", "603236", "603068", "601698", "688981", "600519", "300750"]

def run_hypothesis_test():
    print(f"--- Testing Hypothesis: 'Morning Drop > 3% leads to Big Drop?' ---")
    
    # 1. Fetch Data
    # We need Intraday data to know "Morning Low" vs "Close".
    # efinance 'get_quote_history' only gives Daily OHLC.
    # Proxy: "Low" of the day represents the intraday drop.
    # Hypothesis check: If Low <= Open * 0.97 (dropped > 3%), what is the Close?
    # Caveat: We don't know IF the low happened in the morning or afternoon with just daily data.
    # But usually, if a stock recovers, Close > Low. If it crashes, Close ~= Low.
    
    # We will check:
    # Condition: Low <= Open * 0.97 (Intraday drop > 3%)
    # Outcome:   Close <= Open * 0.97 (Did it stay down?)
    #            Close <= Open * 0.95 (Did it crash > 5%?)
    #            Close >  Open * 0.98 (Did it recover?)
    
    all_events = []
    
    for code in TEST_CODES:
        try:
            df = ef.stock.get_quote_history(code, klt=101)
            if df is None or len(df) == 0: continue
            
            df.rename(columns={
                '日期': 'date', '收盘': 'close', '开盘': 'open',
                '最高': 'high', '最低': 'low', '涨跌幅': 'pct_chg', '股票名称': 'name'
            }, inplace=True)
            df['date'] = pd.to_datetime(df['date'])
            
            # Filter
            start_date = datetime.now() - timedelta(days=BACKTEST_DAYS)
            df = df[df['date'] >= start_date].copy()
            df['weekday'] = df['date'].dt.day_name() # Monday, Tuesday...
            
            # Identify Drop Days (Intraday drop > 3% from Open)
            # using Open as reference for "Morning start"
            # Low / Open <= 0.97
            drop_mask = (df['low'] / df['open']) <= 0.97
            
            drop_days = df[drop_mask].copy()
            
            for _, row in drop_days.iterrows():
                # Define "Crash" as closing near the lows or >4% down
                is_crash = (row['close'] / row['open']) <= 0.96
                is_recover = (row['close'] / row['open']) >= 0.99
                
                all_events.append({
                    'code': code,
                    'name': row['name'],
                    'date': row['date'],
                    'weekday': row['weekday'],
                    'open': row['open'],
                    'low': row['low'],
                    'close': row['close'],
                    'final_drop_pct': (row['close'] / row['open'] - 1) * 100,
                    'max_drop_pct': (row['low'] / row['open'] - 1) * 100,
                    'is_crash': is_crash,
                    'is_recover': is_recover
                })
                
        except Exception as e:
            print(f"Error {code}: {e}")

    # 2. Analyze
    df_res = pd.DataFrame(all_events)
    if len(df_res) == 0:
        print("No events found.")
        return

    print(f"\nTotal 'Intraday Drop > 3%' Events: {len(df_res)}")
    
    # Overall Probability
    crash_rate = df_res['is_crash'].mean()
    recover_rate = df_res['is_recover'].mean()
    
    print(f"Overall Probability of Closing Down > 4%: {crash_rate:.1%}")
    print(f"Overall Probability of Recovering (Close ~ Open): {recover_rate:.1%}")
    
    # 3. Weekday Breakdown (Is Friday Special?)
    print(f"\n--- Weekday Breakdown ---")
    weekdays = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday']
    
    print(f"{'Weekday':<10} | {'Events':<6} | {'Crash%':<8} | {'Recover%':<8}")
    for wd in weekdays:
        wd_data = df_res[df_res['weekday'] == wd]
        count = len(wd_data)
        if count == 0: continue
        c_rate = wd_data['is_crash'].mean()
        r_rate = wd_data['is_recover'].mean()
        print(f"{wd:<10} | {count:<6} | {c_rate:.1%}    | {r_rate:.1%}")

    # 4. Conclusion
    print("\n--- Conclusion ---")
    friday_stats = df_res[df_res['weekday'] == 'Friday']
    friday_crash = friday_stats['is_crash'].mean()
    
    if friday_crash > crash_rate + 0.1:
        print("✅ CONFIRMED: Friday drops are significantly more dangerous.")
    elif friday_crash > crash_rate:
        print("🤔 PLAUSIBLE: Friday drops are slightly more dangerous.")
    else:
        print("❌ BUSTED: Friday is no worse than other days (maybe even better for reversals).")

if __name__ == "__main__":
    run_hypothesis_test()
