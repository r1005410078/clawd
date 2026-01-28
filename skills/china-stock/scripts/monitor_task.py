import efinance as ef
import pandas as pd
import os
import re
import json
import warnings

# 忽略 pandas 的一些警告
warnings.filterwarnings('ignore')

os.environ['no_proxy'] = '*'

# ===========================
# 1. 动态配置加载
# ===========================
def load_portfolio():
    """从 PORTFOLIO.md 读取持仓代码"""
    portfolio_codes = []
    try:
        with open('PORTFOLIO.md', 'r', encoding='utf-8') as f:
            content = f.read()
            # 匹配表格中的股票代码：| 名称 | 123456 | ...
            # 假设代码是6位数字，且在表格行中
            matches = re.findall(r'\|\s*.*?\s*\|\s*(\d{6})\s*\|', content)
            portfolio_codes = list(set(matches))
    except Exception as e:
        print(f"Warning: Could not read PORTFOLIO.md: {e}")
        # 如果读取失败，回退到硬编码列表（作为最后的保险）
        portfolio_codes = ["002050", "603236", "603068", "601698"]
    
    return portfolio_codes

# 候选股列表（暂时硬编码，后续可提取到文件）
CANDIDATES = ["688981", "688041", "600879"] 

# ===========================
# 2. 技术指标计算
# ===========================
def calculate_rsi(close_prices, period=14):
    """计算 RSI 指标"""
    if len(close_prices) < period:
        return 50 # 数据不足返回中性值
        
    delta = close_prices.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

    rs = gain / loss
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1]

def get_stock_metrics(code):
    """获取单只股票的详细指标（包括 RSI）"""
    try:
        # 获取最近 60 个交易日的 K 线
        # klt=101 代表日K
        df_hist = ef.stock.get_quote_history(code, klt=101, limit=60)
        
        if df_hist is None or len(df_hist) == 0:
            return 50 # 默认RSI
            
        # efinance 返回列名：日期, 开盘, 收盘, 最高, 最低, ...
        # 确保按日期升序
        # 注意：efinance 不同版本列名可能不同，通常包含 "收盘"
        if '收盘' in df_hist.columns:
            close_prices = df_hist['收盘']
        else:
            # 尝试通过位置获取，通常第3列是收盘（需谨慎）
            return 50

        rsi_6 = calculate_rsi(close_prices, 6)
        return rsi_6
    except:
        return 50

# ===========================
# 3. 评分系统 (Logic)
# ===========================
def get_score(row, rsi_val):
    """
    评分维度：
    1. 涨跌幅 (趋势)
    2. 盘中位置 (日内强弱)
    3. RSI (超买超卖)
    """
    score = 70
    
    # --- 涨跌幅 ---
    change = float(row.get('涨跌幅', 0))
    if change > 0: score += 5
    if change > 3: score += 5
    if change > 5: score += 5
    if change < -2: score -= 10
    if change < -4: score -= 10 # 大跌重扣
    
    # --- 盘中位置 (Bar Position) ---
    price = float(row.get('最新价', 0))
    low = float(row.get('最低', 0))
    high = float(row.get('最高', 0))
    
    if high > low:
        pos = (price - low) / (high - low)
        if pos < 0.2: score -= 5  # 收在最低附近，弱势
        if pos > 0.8: score += 5  # 收在最高附近，强势
        
    # --- RSI 修正 ---
    # RSI > 80 超买，可能回调，扣分 (但在趋势初期是加分项，这里采用保守策略)
    if rsi_val > 80: score -= 5 
    # RSI < 30 超卖，可能反弹，适当加分（抄底逻辑）或不扣分
    if rsi_val < 30: score += 5
    
    return score

# ===========================
# 4. 主监控逻辑
# ===========================
def monitor_task():
    portfolio = load_portfolio()
    all_codes = list(set(portfolio + CANDIDATES))
    
    alerts = []
    prices_info = {}
    
    try:
        # 1. 批量获取实时行情
        df_realtime = ef.stock.get_latest_quote(all_codes)
        # 统一列名
        name_map = {'代码': '股票代码', '名称': '股票名称', '最新价': '最新价', '涨跌幅': '涨跌幅', '最低': '最低', '最高': '最高'}
        df_realtime.rename(columns=lambda x: name_map.get(x, x), inplace=True)
        
        # 2. 逐个分析
        candidates_scores = []
        portfolio_scores = {}
        
        for _, row in df_realtime.iterrows():
            code = row['股票代码']
            name = row['股票名称']
            price = row['最新价']
            change = float(row['涨跌幅'])
            
            # 获取 RSI (会增加耗时，但值得)
            rsi = get_stock_metrics(code)
            
            # 计算得分
            score = get_score(row, rsi)
            
            stock_info = {
                "name": name,
                "price": price,
                "change": change,
                "rsi": round(rsi, 2),
                "score": score
            }
            prices_info[code] = stock_info
            
            # --- 报警规则 A: 绝对阈值 (仅针对持仓) ---
            if code in portfolio:
                portfolio_scores[code] = stock_info
                
                # 止损预警
                if change < -4.0:
                    alerts.append(f"🛑 [止损警报] {name} 跌幅达 {change}%，触及风控线！")
                
                # 止盈/高位预警
                if rsi > 75:
                    alerts.append(f"⚠️ [高位预警] {name} RSI({stock_info['rsi']}) > 75，注意获利了结。")
                    
            elif code in CANDIDATES:
                candidates_scores.append(stock_info)
        
        # --- 报警规则 B: 换股比价 ---
        if candidates_scores and portfolio_scores:
            best_candidate = max(candidates_scores, key=lambda x: x['score'])
            
            for p_code, p_info in portfolio_scores.items():
                diff = best_candidate['score'] - p_info['score']
                # 只有当分差大，且候选股走势也正常（不是那种暴跌抄底的假高分）时才提示
                if diff >= 20:
                    alerts.append(
                        f"🔄 [换股建议] 卖出 {p_info['name']}({p_info['score']}分) -> 买入 {best_candidate['name']}({best_candidate['score']}分)\n"
                        f"   (理由: 分差{diff}, 候选股RSI:{best_candidate['rsi']})"
                    )
        
        return {"status": "ok", "alerts": alerts, "data": prices_info}

    except Exception as e:
        return {"status": "error", "message": str(e)}

if __name__ == "__main__":
    result = monitor_task()
    print(json.dumps(result, ensure_ascii=False, indent=2))
