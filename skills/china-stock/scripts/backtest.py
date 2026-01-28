import efinance as ef
import pandas as pd
import numpy as np
import os
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')
os.environ['no_proxy'] = '*'

# --- Configuration ---
PORTFOLIO = ["002050", "603236", "603068", "601698"]
CANDIDATES = ["688981", "688041", "600879"]
ALL_CODES = list(set(PORTFOLIO + CANDIDATES))
BACKTEST_DAYS = 180  # Last 6 months

def calculate_rsi(series, period=6):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def get_score(row, rsi_val):
    """
    Mirroring monitor_task.py logic
    """
    score = 70
    
    # 1. Change
    pct_chg = row['pct_chg']
    if pct_chg > 0: score += 5
    if pct_chg > 3: score += 5
    if pct_chg > 5: score += 5
    if pct_chg < -2: score -= 10
    if pct_chg < -4: score -= 10 
    
    # 2. Position (Close vs High/Low)
    # If High == Low (limit up/down flat), avoid div/0
    if row['high'] > row['low']:
        pos = (row['close'] - row['low']) / (row['high'] - row['low'])
        if pos < 0.2: score -= 5
        if pos > 0.8: score += 5
        
    # 3. RSI
    if rsi_val > 80: score -= 5 
    if rsi_val < 30: score += 5
    
    return score

def run_backtest():
    print(f"--- Starting Backtest (Last {BACKTEST_DAYS} Days) ---")
    
    # 1. Fetch Data
    data_map = {}
    print("Fetching historical data...")
    for code in ALL_CODES:
        try:
            # klt=101 is Daily
            df = ef.stock.get_quote_history(code, klt=101)
            if df is None or len(df) == 0:
                print(f"Skipping {code}: No data")
                continue
                
            # Rename columns to English for easier handling
            # Typical cols: 股票代码, 股票名称, 日期, 开盘, 收盘, 最高, 最低, 成交量, 成交额, 振幅, 涨跌幅, 涨跌额, 换手率
            df.rename(columns={
                '日期': 'date', 
                '收盘': 'close', 
                '开盘': 'open',
                '最高': 'high',
                '最低': 'low',
                '涨跌幅': 'pct_chg',
                '股票名称': 'name'
            }, inplace=True)
            
            df['date'] = pd.to_datetime(df['date'])
            df.sort_values('date', inplace=True)
            
            # Filter by specific date range (Simulator Mode)
            # Scenario: "AI/Tech Boom 2023" (Similar to current Tech expectations)
            # Start: 2023-01-01, End: 2023-06-01
            start_date = pd.Timestamp("2023-01-01")
            end_date = pd.Timestamp("2023-06-01")
            
            df = df[(df['date'] >= start_date) & (df['date'] <= end_date)].copy()
            
            # Calculate RSI
            df['rsi_6'] = calculate_rsi(df['close'], 6)
            
            data_map[code] = df
        except Exception as e:
            print(f"Error fetching {code}: {e}")

    if not data_map:
        return "No data available."

    # 2. Simulate Day by Day
    # Get common dates
    dates = sorted(list(set(d for df in data_map.values() for d in df['date'])))
    
    events_log = []
    stats = {
        'stop_loss_triggers': 0,
        'take_profit_triggers': 0,
        'swap_signals': 0
    }

    print(f"Simulating {len(dates)} trading days...")

    for d in dates:
        date_str = d.strftime('%Y-%m-%d')
        
        # Calculate scores for this day
        daily_scores = {}
        daily_portfolio = {} # Subset of scores for current portfolio
        daily_candidates = {} # Subset for candidates
        
        for code, df in data_map.items():
            # Get row for this date
            row = df[df['date'] == d]
            if len(row) == 0: continue
            row = row.iloc[0]
            
            rsi = row['rsi_6']
            if pd.isna(rsi): rsi = 50
            
            score = get_score(row, rsi)
            
            info = {
                'name': row['name'],
                'close': row['close'],
                'pct_chg': row['pct_chg'],
                'rsi': rsi,
                'score': score
            }
            daily_scores[code] = info
            
            if code in PORTFOLIO:
                daily_portfolio[code] = info
            elif code in CANDIDATES:
                daily_candidates[code] = info

        # --- Check Signals ---
        
        # A. Stop Loss / Take Profit (Portfolio Only)
        for code, info in daily_portfolio.items():
            # Stop Loss
            if info['pct_chg'] < -4.0:
                stats['stop_loss_triggers'] += 1
                events_log.append(f"[{date_str}] 🛑 STOP LOSS: {info['name']} fell {info['pct_chg']}%")
            
            # Take Profit
            if info['rsi'] > 75:
                stats['take_profit_triggers'] += 1
                events_log.append(f"[{date_str}] 💰 TAKE PROFIT: {info['name']} RSI {info['rsi']:.1f}")

        # B. Swap Logic
        if daily_portfolio and daily_candidates:
            # Find best candidate
            best_cand_code = max(daily_candidates, key=lambda k: daily_candidates[k]['score'])
            best_cand = daily_candidates[best_cand_code]
            
            # Check against all portfolio holdings
            for p_code, p_info in daily_portfolio.items():
                diff = best_cand['score'] - p_info['score']
                if diff >= 20:
                    stats['swap_signals'] += 1
                    events_log.append(
                        f"[{date_str}] 🔄 SWAP SIGNAL: Sell {p_info['name']} ({p_info['score']}) -> Buy {best_cand['name']} ({best_cand['score']}) [Diff: {diff}]"
                    )

    # 3. Report
    print("\n" + "="*40)
    print("BACKTEST RESULTS (Last 6 Months)")
    print("="*40)
    print(f"Days Simulated: {len(dates)}")
    print(f"🛑 Stop Loss Alerts:   {stats['stop_loss_triggers']}")
    print(f"💰 Take Profit Alerts: {stats['take_profit_triggers']}")
    print(f"🔄 Swap Signals:       {stats['swap_signals']}")
    print("\n--- Event Log (Last 15 Events) ---")
    for evt in events_log[-15:]:
        print(evt)
    
    # 4. Strategy Effectiveness Check (Simple Heuristic)
    # Did Swap Signals usually happen before a rise in the candidate?
    # (Simplified: just printing the log allows the user to correlate)

if __name__ == "__main__":
    run_backtest()
