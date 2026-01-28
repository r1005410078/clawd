import os
import sys
import json
import subprocess
from datetime import datetime

# --- 配置 ---
SCRIPTS_DIR = "skills/china-stock/scripts"
PYTHON_CMD = "env no_proxy='*' ./.venv_stocks/bin/python3"

def run_script(script_name):
    cmd = f"{PYTHON_CMD} {os.path.join(SCRIPTS_DIR, script_name)}"
    try:
        # 使用 check_output 捕获输出
        result = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL)
        # 尝试从字符串中寻找 JSON 部分
        try:
            # 找到第一个 { 和最后一个 } 之间的内容
            start = result.find('{')
            end = result.rfind('}') + 1
            if start != -1 and end != 0:
                return json.loads(result[start:end])
            return result.strip()
        except:
            return result.strip()
    except Exception as e:
        return f"Error running {script_name}: {str(e)}"

def generate_weekly_strategy_report():
    # 1. 运行量化回测
    backtest_report = run_script("auto_optimize.py")
    
    # 2. 获取市场情绪
    market_mood = run_script("market_mood.py")
    
    # 3. 整合情绪
    mood_str = "⚖️ 震荡情绪 (Neutral)"
    chi_next_change = "未知"
    
    if isinstance(market_mood, dict) and "创业板指" in market_mood:
        chg = market_mood["创业板指"].get("change", 0)
        chi_next_change = f"{chg}%"
        if chg > 1.0: mood_str = "🔥 进攻情绪 (Risk-On)"
        elif chg < -1.0: mood_str = "❄️ 避险情绪 (Risk-Off)"

    # 4. 解析建议
    recommendation = "维持当前策略"
    backtest_output = str(backtest_report)
    if "建议升级" in backtest_output:
        recommendation = "🚨 **建议调整策略参数**"
    
    # 5. 构建报告
    final_msg = [
        "🤖 **Clawdbot 周度策略进化报告**",
        f"📅 时间: {datetime.now().strftime('%Y-%m-%d %H:%M')}",
        "",
        "🌍 **全球/市场局势**:",
        f"   - 市场情绪: {mood_str}",
        f"   - 关键指引: 创业板 {chi_next_change}",
        "",
        "📊 **量化回测结论 (最近30天)**:",
        # 提取关键的一行
        "   " + (backtest_output.split('💡')[0].split('\n')[-2] if '\n' in backtest_output else "分析完成"),
        "",
        "💡 **核心执行建议**:",
        f"   {recommendation}",
        "",
        "👇 **请确认是否执行上述优化建议？**"
    ]
    
    return "\n".join(final_msg)

if __name__ == "__main__":
    report = generate_weekly_strategy_report()
    print(report)
