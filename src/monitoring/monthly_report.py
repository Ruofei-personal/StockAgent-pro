#!/usr/bin/env python3
"""
月度收益率报告服务
每月发送回测结果，展示系统操作建议的收益率
"""

import os, json, asyncio
from datetime import datetime, timezone, timedelta
from src.utils.logging import log
from src.utils.config import config
from src.notification.notifier import send_email
from src.analysis.backtest import simulate_system_actions

def should_send_monthly_report():
    """判断是否应该发送月度报告"""
    now = datetime.now()
    
    # 每月1号发送上个月的报告
    return now.day == 1 and now.hour == 9

def generate_monthly_report():
    """生成月度报告"""
    try:
        # 运行回测系统
        backtest = simulate_system_actions()
        summary = backtest.get_monthly_summary()
        
        # 获取上个月的数据
        last_month = (datetime.now().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
        summary["month"] = last_month
        
        return summary
        
    except Exception as e:
        log("monthly_report_error", error=str(e))
        return None

def format_monthly_email(summary):
    """格式化月度邮件内容"""
    if not summary:
        return None, None
    
    month = summary["month"]
    returns = summary["returns"]
    
    subject = f"[月度回测报告] {month}月系统操作收益率总结"
    
    # 计算基准对比（假设买入并持有SPY）
    spy_return = 0.0  # 这里可以添加SPY的月度收益率计算
    
    body = f"""# 📊 {month}月系统操作收益率报告

## 🎯 本月交易统计
• **总交易次数**: {summary['total_trades']}次
• **买入操作**: {summary['buy_trades']}次  
• **卖出操作**: {summary['sell_trades']}次
• **本月收益**: ${summary['monthly_profit']:.2f}

## 💰 投资组合表现
• **初始资金**: $100,000
• **当前价值**: ${returns['current_value']:,.2f}
• **总收益**: ${returns['total_return']:,.2f}
• **总收益率**: {returns['return_pct']:.2f}%
• **现金余额**: ${returns['cash']:,.2f}
• **当前持仓**: {returns['positions']}只股票

## 📈 持仓股票表现
"""
    
    if returns['stock_returns']:
        for ticker, stock_return in returns['stock_returns'].items():
            position = summary['portfolio'].get(ticker, {})
            shares = position.get('shares', 0)
            avg_cost = position.get('avg_cost', 0)
            current_price = returns['current_value'] / returns['positions'] if returns['positions'] > 0 else 0
            
            body += f"""• **{ticker}**: 
  - 持仓数量: {shares}股
  - 平均成本: ${avg_cost:.2f}
  - 当前收益率: {stock_return:.2f}%
  - 当前价格: ${current_price:.2f}

"""
    else:
        body += "• 当前无持仓股票\n\n"
    
    # 添加基准对比
    body += f"""## 🆚 基准对比
• **系统收益率**: {returns['return_pct']:.2f}%
• **SPY基准收益率**: {spy_return:.2f}%
• **超额收益**: {returns['return_pct'] - spy_return:.2f}%

## 📊 月度分析
"""
    
    if summary['monthly_profit'] > 0:
        body += f"✅ **本月盈利**: ${summary['monthly_profit']:.2f}，系统表现良好！\n"
    elif summary['monthly_profit'] < 0:
        body += f"⚠️ **本月亏损**: ${summary['monthly_profit']:.2f}，需要关注风险控制。\n"
    else:
        body += "📊 **本月持平**: 无盈亏，保持稳定。\n"
    
    body += f"""
## 🔍 系统表现评估
• **交易频率**: {'高频' if summary['total_trades'] > 10 else '中频' if summary['total_trades'] > 5 else '低频'}
• **胜率**: {summary['sell_trades'] / max(summary['total_trades'], 1) * 100:.1f}% (卖出次数/总交易次数)
• **资金利用率**: {(1 - returns['cash']/100000) * 100:.1f}%

## 📝 重要说明
1. **回测假设**: 假设按照系统建议100%执行操作
2. **交易成本**: 未考虑交易手续费和滑点
3. **资金管理**: 每次买入使用10%资金，单只股票最多持仓10%
4. **风险控制**: 单只股票亏损超过10%时自动止损

## ⏰ 下次报告时间
下月1号上午9点发送{month}月报告

---
*此报告由股票代理系统自动生成，仅供参考。投资有风险，决策需谨慎。*
"""
    
    return subject, body

async def send_monthly_report():
    """发送月度报告"""
    if not should_send_monthly_report():
        return
    
    try:
        summary = generate_monthly_report()
        if not summary:
            log("monthly_report_empty")
            return
        
        subject, body = format_monthly_email(summary)
        
        if subject and body:
            send_email(subject, body)
            log("monthly_report_sent", month=summary["month"])
            
            # 保存报告到数据库
            from src.utils import db
            db.insert_report(
                "SYSTEM", 
                f"{summary['month']}月回测报告", 
                json.dumps(summary, ensure_ascii=False),
                "",
                0.0,
                1.0
            )
            
    except Exception as e:
        log("monthly_report_failed", error=str(e))

async def main():
    """主循环"""
    log("monthly_report_service_start")
    
    while True:
        try:
            await send_monthly_report()
            
            # 每小时检查一次
            await asyncio.sleep(3600)
            
        except Exception as e:
            log("monthly_report_main_error", error=str(e))
            await asyncio.sleep(3600)

if __name__ == "__main__":
    asyncio.run(main())
