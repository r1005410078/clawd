import efinance as ef
import pandas as pd
import numpy as np
import os
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')
os.environ['no_proxy'] = '*'

# --- Configuration ---
BACKTEST_DAYS = 365 * 2  # 扩大到2年样本，确保月末样本足够
TEST_CODES = ["002050", "603236", "603068", "601698", "688981", "600519", "300750"]

def is_last_n_days_of_month(date, n=3):
    # 下个月的第一天减去1天就是本月最后一天
    next_month = date.replace(day=28) + timedelta(days=4)
    last_day_of_month = next_month - timedelta(days=next_month.day)
    return (last_day_of_month.day - date.day) < n

def run_calendar_test():
    print(f"--- Testing Hypothesis: 'Friday & End-of-Month Drop > 3% Effects' ---")
    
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
            
            start_date = datetime.now() - timedelta(days=BACKTEST_DAYS)
            df = df[df['date'] >= start_date].copy()
            
            df['weekday'] = df['date'].dt.day_name()
            
            # Label: End of Month (Last 3 days)
            # Note: This is calendar days check, strictly we should check trading days, 
            # but usually last 3 calendar days include at least 1-2 trading days if not weekend.
            # Let's use a simpler heuristic: Day > 26? (Most months end 30/31)
            # Better: Check if it's in the last 3 records of that month in the dataframe?
            # Let's use the day number > 25 as a rough proxy for "End of Month pressure"
            df['is_month_end'] = df['date'].dt.day > 25
            
            # Condition: Intraday Drop > 3%
            drop_mask = (df['low'] / df['open']) <= 0.97
            drop_days = df[drop_mask].copy()
            
            for _, row in drop_days.iterrows():
                is_crash = (row['close'] / row['open']) <= 0.96
                is_recover = (row['close'] / row['open']) >= 0.99
                
                all_events.append({
                    'weekday': row['weekday'],
                    'is_month_end': row['is_month_end'],
                    'is_crash': is_crash,
                    'is_recover': is_recover
                })
                
        except:
            pass

    df_res = pd.DataFrame(all_events)
    if len(df_res) == 0: return

    print(f"\nTotal 'Drop > 3%' Events: {len(df_res)}")
    avg_crash = df_res['is_crash'].mean()
    print(f"Baseline Crash Probability: {avg_crash:.1%}")

    # --- Analysis 1: Month End Effect ---
    print(f"\n--- Month-End Effect (Day > 25) ---")
    
    month_end_data = df_res[df_res['is_month_end'] == True]
    normal_data = df_res[df_res['is_month_end'] == False]
    
    me_crash = month_end_data['is_crash'].mean()
    nm_crash = normal_data['is_crash'].mean()
    
    print(f"{'Time':<15} | {'Events':<6} | {'Crash%':<8}")
    print(f"{'Normal Days':<15} | {len(normal_data):<6} | {nm_crash:.1%}")
    print(f"{'Month End':<15} | {len(month_end_data):<6} | {me_crash:.1%}")
    
    if me_crash > nm_crash + 0.05:
        print("✅ CONFIRMED: Month-End drops are more dangerous.")
    else:
        print("❌ NOT CONFIRMED: Month-End seems similar to normal days.")

    # --- Analysis 2: The "Double Whammy" (Friday + Month End) ---
    print(f"\n--- The 'Double Whammy' (Friday + Month End) ---")
    
    # Friday & Normal
    fri_norm = df_res[(df_res['weekday'] == 'Friday') & (df_res['is_month_end'] == False)]
    # Friday & Month End
    fri_end = df_res[(df_res['weekday'] == 'Friday') & (df_res['is_month_end'] == True)]
    
    fn_crash = fri_norm['is_crash'].mean()
    fe_crash = fri_end['is_crash'].mean() if len(fri_end) > 0 else 0
    
    print(f"{'Scenario':<20} | {'Events':<6} | {'Crash%':<8}")
    print(f"{'Normal Friday':<20} | {len(fri_norm):<6} | {fn_crash:.1%}")
    print(f"{'Month-End Friday':<20} | {len(fri_end):<6} | {fe_crash:.1%}")

if __name__ == "__main__":
    run_calendar_test()
