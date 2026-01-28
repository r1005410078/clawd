import efinance as ef
import pandas as pd
import numpy as np
import os
import warnings
from datetime import datetime, timedelta

warnings.filterwarnings('ignore')
os.environ['no_proxy'] = '*'

# --- 配置 ---
BACKTEST_DAYS = 180 
PORTFOLIO_INIT = ["002050", "603236", "603068", "601698"]
CANDIDATES_INIT = ["688981", "688041", "600879"]
ALL_CODES = list(set(PORTFOLIO_INIT + CANDIDATES_INIT))

def fetch_data():
    data_map = {}
    for code in ALL_CODES:
        try:
            df = ef.stock.get_quote_history(code, klt=101)
            if df is None or len(df) == 0: continue
            
            df.rename(columns={
                '日期': 'date', '收盘': 'close', '开盘': 'open',
                '最高': 'high', '最低': 'low', '涨跌幅': 'pct_chg', '股票名称': 'name'
            }, inplace=True)
            
            df['date'] = pd.to_datetime(df['date'])
            df.sort_values('date', inplace=True)
            
            start_date = datetime.now() - timedelta(days=BACKTEST_DAYS)
            df = df[df['date'] >= start_date].copy()
            
            # Label: Next 5 days return
            df['future_5d_chg'] = df['close'].shift(-5) / df['close'] - 1.0
            
            data_map[code] = df
        except:
            pass
    return data_map

def calculate_rsi(series, period=6):
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi

def get_score(row, rsi_val, rsi_high_threshold):
    score = 70
    pct_chg = row['pct_chg']
    
    if pct_chg > 0: score += 5
    if pct_chg > 3: score += 5
    if pct_chg > 5: score += 5
    if pct_chg < -2: score -= 10
    if pct_chg < -4: score -= 10 
    
    if row['high'] > row['low']:
        pos = (row['close'] - row['low']) / (row['high'] - row['low'])
        if pos < 0.2: score -= 5
        if pos > 0.8: score += 5
        
    if rsi_val > rsi_high_threshold: score -= 5 
    if rsi_val < 30: score += 5
    return score

def evaluate_strategy(data_map, params):
    rsi_thresh = params['rsi_high']
    stop_thresh = params['stop_loss']
    swap_thresh = params['swap_diff']
    
    stats = {
        'stop_signals': 0, 'stop_correct': 0,
        'profit_signals': 0, 'profit_correct': 0,
        'swap_signals': 0, 'swap_correct': 0
    }
    
    dates = sorted(list(set(d for df in data_map.values() for d in df['date'])))
    
    for d in dates:
        daily_snap = {}
        for code, df in data_map.items():
            row = df[df['date'] == d]
            if len(row) == 0: continue
            row = row.iloc[0]
            
            rsi = calculate_rsi(df.loc[:row.name]['close'], 6).iloc[-1]
            if pd.isna(rsi): rsi = 50
            
            score = get_score(row, rsi, rsi_thresh)
            daily_snap[code] = {
                'row': row, 'rsi': rsi, 'score': score, 
                'future_5d': row['future_5d_chg']
            }
            
        if not daily_snap: continue

        cands = [daily_snap[c] for c in CANDIDATES_INIT if c in daily_snap]
        best_cand = max(cands, key=lambda x: x['score']) if cands else None
        
        for p_code in PORTFOLIO_INIT:
            if p_code not in daily_snap: continue
            p = daily_snap[p_code]
            
            # Stop Loss
            if p['row']['pct_chg'] < stop_thresh:
                stats['stop_signals'] += 1
                if p['future_5d'] < -0.01: stats['stop_correct'] += 1

            # Take Profit
            if p['rsi'] > rsi_thresh:
                stats['profit_signals'] += 1
                if p['future_5d'] < 0: stats['profit_correct'] += 1
            
            # Swap
            if best_cand:
                diff = best_cand['score'] - p['score']
                if diff >= swap_thresh:
                    stats['swap_signals'] += 1
                    if best_cand['future_5d'] > p['future_5d']: stats['swap_correct'] += 1

    return stats

def run_optimization():
    data = fetch_data()
    if not data: return "❌ 获取数据失败"
    
    # 定义挑战者
    strategies = [
        {"name": "V2 (平衡)", "rsi_high": 80, "stop_loss": -5.0, "swap_diff": 25},
        {"name": "V3 (当前)",  "rsi_high": 85, "stop_loss": -6.0, "swap_diff": 30},
        {"name": "V4 (极严)",  "rsi_high": 88, "stop_loss": -7.0, "swap_diff": 35},
    ]
    
    report = ["📊 **本周策略回归测试报告**\n"]
    report.append(f"数据范围: 最近 {BACKTEST_DAYS} 天")
    
    best_score = -999
    best_strat = None
    
    current_score = 0

    for s in strategies:
        res = evaluate_strategy(data, s)
        
        total_signals = res['stop_signals'] + res['profit_signals'] + res['swap_signals']
        if total_signals == 0: continue
        
        stop_acc = res['stop_correct']/res['stop_signals'] if res['stop_signals'] else 0
        prof_acc = res['profit_correct']/res['profit_signals'] if res['profit_signals'] else 0
        swap_acc = res['swap_correct']/res['swap_signals'] if res['swap_signals'] else 0
        
        avg_precision = (stop_acc + prof_acc + swap_acc) / 3
        # 评分公式：准确率 * 100 - (噪音惩罚)
        penalty = max(0, total_signals - 80) * 0.5
        final_score = avg_precision * 100 - penalty
        
        if s['name'] == "V3 (当前)":
            current_score = final_score
            report.append(f"\n🔹 **当前策略 (V3)**:")
            report.append(f"   - 综合评分: {final_score:.1f}")
            report.append(f"   - 止损胜率: {stop_acc:.0%}")
            report.append(f"   - 止盈胜率: {prof_acc:.0%}")
            report.append(f"   - 换股胜率: {swap_acc:.0%}")
        
        if final_score > best_score:
            best_score = final_score
            best_strat = s

    report.append("\n💡 **优化建议**:")
    if best_strat['name'] == "V3 (当前)":
        report.append("✅ **当前策略依然最佳**，无需调整。")
    else:
        diff = best_score - current_score
        if diff > 5:
            report.append(f"🚀 **建议升级到 {best_strat['name']}** (评分高出 {diff:.1f} 分)")
            report.append(f"   - 新参数: RSI>{best_strat['rsi_high']}, 止损<{best_strat['stop_loss']}%, 换股>{best_strat['swap_diff']}")
        else:
            report.append(f"⚠️ {best_strat['name']} 评分略高 ({best_score:.1f})，但优势不明显，建议维持现状。")
            
    print("\n".join(report))

if __name__ == "__main__":
    run_optimization()
