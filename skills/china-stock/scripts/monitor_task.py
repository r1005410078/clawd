import efinance as ef
import pandas as pd
import os
import re
import json
import warnings
from datetime import datetime, timedelta

# 忽略 pandas 的一些警告 (如 SettingWithCopyWarning)
warnings.filterwarnings('ignore')

# 设置环境变量，防止代理干扰本地请求
os.environ['no_proxy'] = '*'

# ===========================
# 1. 动态配置加载模块
# ===========================
def load_portfolio():
    """
    从 PORTFOLIO.md 文件中读取持仓股票代码。
    逻辑：正则匹配 Markdown 表格中的 6 位数字代码。
    """
    portfolio_codes = []
    try:
        with open('PORTFOLIO.md', 'r', encoding='utf-8') as f:
            content = f.read()
            # 正则匹配表格行：| 名称 | 123456 | ...
            matches = re.findall(r'\|\s*.*?\s*\|\s*(\d{6})\s*\|', content)
            portfolio_codes = list(set(matches))
    except Exception as e:
        print(f"Warning: Could not read PORTFOLIO.md: {e}")
        # 如果读取失败，回退到硬编码列表作为兜底
        portfolio_codes = ["002050", "603236", "603068", "601698"]
    
    return portfolio_codes

# 候选股列表（目前硬编码，代表观察池中的股票）
# 后续可以考虑也从文件读取
CANDIDATES = ["688981", "688041", "600879"] 

# ===========================
# 2. 技术指标计算模块
# ===========================
def calculate_rsi(close_prices, period=14):
    """
    计算相对强弱指数 (RSI)
    :param close_prices: 收盘价序列 (Pandas Series)
    :param period: 周期 (默认14，这里常用6)
    :return: 最新的 RSI 值
    """
    if len(close_prices) < period:
        return 50 # 数据不足时返回中性值 50
        
    delta = close_prices.diff()
    # 涨幅平均值
    gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
    # 跌幅平均值 (取绝对值)
    loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()

    # RS = 平均涨幅 / 平均跌幅
    rs = gain / loss
    # RSI 公式: 100 - (100 / (1 + RS))
    rsi = 100 - (100 / (1 + rs))
    return rsi.iloc[-1]

def get_stock_metrics(code):
    """
    获取单只股票的详细历史数据并计算指标
    :param code: 股票代码
    :return: RSI(6) 值
    """
    try:
        # 获取最近 60 个交易日的 K 线数据 (klt=101 代表日K)
        df_hist = ef.stock.get_quote_history(code, klt=101, limit=60)
        
        if df_hist is None or len(df_hist) == 0:
            return 50 # 获取失败返回默认值
            
        # efinance 返回的列名可能包含中文，通常包含 "收盘"
        if '收盘' in df_hist.columns:
            close_prices = df_hist['收盘']
        else:
            return 50

        # 计算 RSI(6) - 这是一个灵敏的短线指标
        rsi_6 = calculate_rsi(close_prices, 6)
        return rsi_6
    except:
        return 50

# ===========================
# 3. 智能评分系统 (核心策略逻辑)
# ===========================
def get_score(row, rsi_val):
    """
    根据行情数据给股票打分 (0-100分)
    
    评分维度：
    1. 趋势强弱 (涨跌幅)
    2. 资金态度 (收盘价在日内K线的位置)
    3. 超买超卖 (RSI)
    """
    score = 70 # 基础分
    
    # --- 维度 A: 涨跌幅 (趋势) ---
    change = float(row.get('涨跌幅', 0))
    if change > 0: score += 5   # 翻红就是好事
    if change > 3: score += 5   # 大涨确认强势
    if change > 5: score += 5   # 暴涨龙头特征
    if change < -2: score -= 10 # 走弱
    if change < -4: score -= 10 # 破位大跌，重扣
    
    # --- 维度 B: 盘中位置 (Bar Position) ---
    # 也就是“下影线”和“上影线”的逻辑
    price = float(row.get('最新价', 0))
    low = float(row.get('最低', 0))
    high = float(row.get('最高', 0))
    
    if high > low: # 防止一字板导致除以零
        pos = (price - low) / (high - low)
        if pos < 0.2: score -= 5  # 收盘在最低价附近 (光脚阴线)，极弱
        if pos > 0.8: score += 5  # 收盘在最高价附近 (光头阳线)，极强
        
    # --- 维度 C: RSI 修正 ---
    # RSI > 80: 极度超买，虽然强但风险大，扣分 (防止追高)
    if rsi_val > 80: score -= 5 
    # RSI < 30: 极度超卖，可能有反弹需求，加分 (鼓励抄底)
    if rsi_val < 30: score += 5
    
    return score

# ===========================
# 4. 主监控任务 (执行入口)
# ===========================
def monitor_task():
    portfolio = load_portfolio() # 加载持仓
    all_codes = list(set(portfolio + CANDIDATES)) # 监控池 = 持仓 + 观察
    
    alerts = []
    prices_info = {}
    
    # --- 获取时间上下文 (用于周五风控) ---
    now = datetime.now()
    weekday = now.weekday() # 0=周一, 4=周五
    is_friday = (weekday == 4)
    current_hour = now.hour
    
    try:
        # 1. 批量获取实时行情 (快照)
        df_realtime = ef.stock.get_latest_quote(all_codes)
        # 统一列名映射，方便后续处理
        name_map = {'代码': '股票代码', '名称': '股票名称', '最新价': '最新价', '涨跌幅': '涨跌幅', '最低': '最低', '最高': '最高'}
        df_realtime.rename(columns=lambda x: name_map.get(x, x), inplace=True)
        
        # 2. 逐个分析每只股票
        candidates_scores = [] # 候选股得分列表
        portfolio_scores = {}  # 持仓股得分映射
        
        for _, row in df_realtime.iterrows():
            code = row['股票代码']
            name = row['股票名称']
            price = row['最新价']
            change = float(row['涨跌幅'])
            
            # 获取 RSI (会发起网络请求，耗时约几百毫秒)
            rsi = get_stock_metrics(code)
            
            # 计算综合得分
            score = get_score(row, rsi)
            
            stock_info = {
                "name": name,
                "price": price,
                "change": change,
                "rsi": round(rsi, 2),
                "score": score
            }
            prices_info[code] = stock_info
            
            # --- 报警规则 A: 绝对阈值风控 (仅针对持仓) ---
            if code in portfolio:
                portfolio_scores[code] = stock_info
                
                # 动态止损阈值 (基于回测 V4 极严优化: -7.0%)
                stop_threshold = -7.0 
                
                # 💀 [特殊风控] 黑色星期五规则
                # 回测显示：周五上午如果跌破 3%，全天大概率暴跌且无法回本
                if is_friday and current_hour < 11 and change < -3.0:
                    alerts.append(f"💀 [周五恐慌] {name} 早盘跌幅 {change}%，历史数据显示今日极难回本，建议立即避险！")
                
                # 🛑 [常规风控] 止损警报
                if change < stop_threshold:
                    alerts.append(f"🛑 [止损警报] {name} 跌幅达 {change}%，触及风控线({stop_threshold}%)！")
                
                # ⚠️ [止盈风控] 高位预警
                # V4优化: 提高阈值到 88 (适应高波动疯狗行情)
                if rsi > 88:
                    alerts.append(f"⚠️ [高位预警] {name} RSI({stock_info['rsi']}) > 88，进入极度超买区，注意获利了结。")
                    
            elif code in CANDIDATES:
                candidates_scores.append(stock_info)
        
        # --- 报警规则 B: 换股比价策略 ---
        # 只有当候选股比持仓股强很多时，才建议换股
        if candidates_scores and portfolio_scores:
            best_candidate = max(candidates_scores, key=lambda x: x['score'])
            
            for p_code, p_info in portfolio_scores.items():
                diff = best_candidate['score'] - p_info['score']
                
                # V4优化: 换股阈值提高到 35 分
                # 避免因为微小的分数差异频繁操作，增加交易成本
                if diff >= 35:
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
