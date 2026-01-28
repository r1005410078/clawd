import efinance as ef
import pandas as pd
import numpy as np
import os
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')
os.environ['no_proxy'] = '*'

# --- Configuration ---
# 2 years to capture enough holidays (CNY, National Day, Labor Day, etc.)
BACKTEST_DAYS = 365 * 2 
TEST_CODES = ["002050", "603236", "603068", "601698", "688981", "600519", "300750"]

# Major Chinese Holidays (Approximate ranges for last 2 years for simplification)
# A real production system would use a trading calendar API.
# Here we define "Long Holidays" (>3 days off): CNY, National Day, Labor Day.
# We manually tag known holiday breaks in 2024-2025 range for testing.
# For simplicity in this script, we detect gaps in trading days > 5 days (Long Holiday)
# and gaps > 2 days but <= 5 days (Short Holiday/Weekend, but Weekend is regular).
# Actually, detecting gaps > 5 calendar days between trading days is a robust way to find "Long Holidays".

def analyze_holiday_effects():
    print(f"--- Testing Hypothesis: 'Pre/Post-Holiday Drop > 3% Effects' ---")
    
    # 1. Gather all trading dates first to identify holidays
    # We use Maotai (600519) as the reference for the trading calendar
    ref_df = ef.stock.get_quote_history("600519", klt=101)
    if ref_df is None: 
        print("Error fetching reference data.")
        return
        
    ref_df['date'] = pd.to_datetime(ref_df['日期'])
    ref_df.sort_values('date', inplace=True)
    all_trading_dates = ref_df['date'].tolist()
    
    # Calculate gaps between days
    date_series = pd.Series(all_trading_dates)
    diffs = date_series.diff().dt.days
    
    # Identify First Day After Holiday (Gap > 5 days for Long Holiday, Gap > 2 for Weekend/Short)
    # Long Holidays (CNY, National Day): Gap > 7 usually (since 5 trading days + weekends)
    # Let's say Gap > 5 is a "Major Holiday".
    
    long_holiday_starts = date_series[diffs > 5] # These are the "Post-Holiday" first trading days
    post_holiday_dates = set(long_holiday_starts.dt.date)
    
    # Pre-Holiday: The day BEFORE the gap.
    # If index i is post-holiday, then index i-1 was pre-holiday.
    pre_holiday_indices = long_holiday_starts.index - 1
    pre_holiday_dates = set(date_series.iloc[pre_holiday_indices].dt.date)
    
    print(f"Identified {len(post_holiday_dates)} Major Holidays in dataset.")
    
    # 2. Analyze Drops
    all_events = []
    
    for code in TEST_CODES:
        try:
            df = ef.stock.get_quote_history(code, klt=101)
            if df is None or len(df) == 0: continue
            
            df.rename(columns={
                '日期': 'date', '收盘': 'close', '开盘': 'open',
                '最高': 'high', '最低': 'low', '涨跌幅': 'pct_chg'
            }, inplace=True)
            df['date'] = pd.to_datetime(df['date'])
            start_date = datetime.now() - timedelta(days=BACKTEST_DAYS)
            df = df[df['date'] >= start_date].copy()
            
            # Label Days
            df['is_pre_holiday'] = df['date'].dt.date.isin(pre_holiday_dates)
            df['is_post_holiday'] = df['date'].dt.date.isin(post_holiday_dates)
            
            # Condition: Intraday Drop > 3%
            drop_mask = (df['low'] / df['open']) <= 0.97
            drop_days = df[drop_mask].copy()
            
            for _, row in drop_days.iterrows():
                is_crash = (row['close'] / row['open']) <= 0.96
                
                day_type = "Normal"
                if row['is_pre_holiday']: day_type = "Pre-Holiday"
                if row['is_post_holiday']: day_type = "Post-Holiday"
                
                all_events.append({
                    'day_type': day_type,
                    'is_crash': is_crash
                })
        except:
            pass

    df_res = pd.DataFrame(all_events)
    if len(df_res) == 0: return

    print(f"\nTotal 'Drop > 3%' Events: {len(df_res)}")
    
    print(f"{'Day Type':<15} | {'Events':<6} | {'Crash%':<8}")
    
    types = ['Normal', 'Pre-Holiday', 'Post-Holiday']
    baseline = 0
    
    for t in types:
        sub = df_res[df_res['day_type'] == t]
        count = len(sub)
        rate = sub['is_crash'].mean() if count > 0 else 0
        print(f"{t:<15} | {count:<6} | {rate:.1%}")
        if t == 'Normal': baseline = rate

    print("\n--- Analysis ---")
    
    # Check Pre-Holiday Risk
    pre_stats = df_res[df_res['day_type'] == 'Pre-Holiday']
    pre_rate = pre_stats['is_crash'].mean() if len(pre_stats) > 0 else 0
    
    if pre_rate > baseline + 0.1:
        print("🚨 DANGER: Pre-Holiday drops are LETHAL. (Smart money flees, no buyers)")
    elif pre_rate < baseline - 0.05:
        print("🛡️ SAFE: Pre-Holiday drops are often fake (Low liquidity, not panic).")
    else:
        print("😐 NEUTRAL: Holidays don't change the outcome much.")

    # Check Post-Holiday Risk
    post_stats = df_res[df_res['day_type'] == 'Post-Holiday']
    post_rate = post_stats['is_crash'].mean() if len(post_stats) > 0 else 0
    
    if post_rate > baseline:
        print("⚠️ CAUTION: Post-Holiday drops tend to continue.")
    else:
        print("✅ RECOVERY: Post-Holiday drops are often bought up.")

if __name__ == "__main__":
    analyze_holiday_effects()
