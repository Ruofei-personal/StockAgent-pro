#!/usr/bin/env python3
"""
回测系统
模拟按照系统建议执行操作，计算收益率
"""

import os, json, time
from datetime import datetime, timezone, timedelta
import yfinance as yf
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.utils import db
from src.utils.logging import log

class BacktestSystem:
    def __init__(self):
        self.portfolio = {}  # 当前持仓
        self.cash = 100000   # 初始资金10万美元
        self.trades = []     # 交易记录
        self.initial_cash = 100000
        
    def get_current_price(self, ticker):
        """获取当前价格"""
        try:
            t = yf.Ticker(ticker)
            info = t.info
            return float(info.get('regularMarketPrice', 0))
        except Exception as e:
            log("get_price_error", ticker=ticker, error=str(e))
            return 0
    
    def execute_buy(self, ticker, price, timestamp, reason):
        """执行买入操作"""
        if self.cash < price * 100:  # 至少买100股
            return False
            
        shares = int(self.cash * 0.1 / price)  # 用10%资金买入
        if shares < 100:
            shares = 100
            
        cost = shares * price
        if cost > self.cash:
            return False
            
        # 记录交易
        trade = {
            "timestamp": timestamp,
            "ticker": ticker,
            "action": "BUY",
            "shares": shares,
            "price": price,
            "cost": cost,
            "reason": reason
        }
        self.trades.append(trade)
        
        # 更新持仓
        if ticker in self.portfolio:
            self.portfolio[ticker]["shares"] += shares
            self.portfolio[ticker]["avg_cost"] = (
                (self.portfolio[ticker]["avg_cost"] * self.portfolio[ticker]["shares"] + cost) / 
                (self.portfolio[ticker]["shares"] + shares)
            )
        else:
            self.portfolio[ticker] = {
                "shares": shares,
                "avg_cost": price,
                "first_buy": timestamp
            }
        
        # 更新现金
        self.cash -= cost
        log("backtest_buy", ticker=ticker, shares=shares, price=price, cost=cost)
        return True
    
    def execute_sell(self, ticker, price, timestamp, reason):
        """执行卖出操作"""
        if ticker not in self.portfolio or self.portfolio[ticker]["shares"] <= 0:
            return False
            
        shares = self.portfolio[ticker]["shares"]
        revenue = shares * price
        
        # 记录交易
        trade = {
            "timestamp": timestamp,
            "ticker": ticker,
            "action": "SELL",
            "shares": shares,
            "price": price,
            "revenue": revenue,
            "cost_basis": self.portfolio[ticker]["avg_cost"] * shares,
            "profit": revenue - (self.portfolio[ticker]["avg_cost"] * shares),
            "reason": reason
        }
        self.trades.append(trade)
        
        # 更新持仓
        del self.portfolio[ticker]
        
        # 更新现金
        self.cash += revenue
        log("backtest_sell", ticker=ticker, shares=shares, price=price, revenue=revenue)
        return True
    
    def get_portfolio_value(self):
        """获取当前组合价值"""
        portfolio_value = self.cash
        
        for ticker, position in self.portfolio.items():
            current_price = self.get_current_price(ticker)
            if current_price > 0:
                portfolio_value += position["shares"] * current_price
        
        return portfolio_value
    
    def calculate_returns(self):
        """计算收益率"""
        current_value = self.get_portfolio_value()
        total_return = current_value - self.initial_cash
        return_pct = (total_return / self.initial_cash) * 100
        
        # 计算持仓股票的收益率
        stock_returns = {}
        for ticker, position in self.portfolio.items():
            current_price = self.get_current_price(ticker)
            if current_price > 0:
                stock_return = ((current_price - position["avg_cost"]) / position["avg_cost"]) * 100
                stock_returns[ticker] = stock_return
        
        return {
            "current_value": current_value,
            "total_return": total_return,
            "return_pct": return_pct,
            "stock_returns": stock_returns,
            "cash": self.cash,
            "positions": len(self.portfolio)
        }
    
    def get_monthly_summary(self):
        """获取月度总结"""
        returns = self.calculate_returns()
        
        # 本月交易统计
        current_month = datetime.now().strftime("%Y-%m")
        monthly_trades = [t for t in self.trades if t["timestamp"].startswith(current_month)]
        
        buy_trades = [t for t in monthly_trades if t["action"] == "BUY"]
        sell_trades = [t for t in monthly_trades if t["action"] == "SELL"]
        
        # 计算本月收益
        monthly_profit = sum(t.get("profit", 0) for t in sell_trades)
        
        summary = {
            "month": current_month,
            "total_trades": len(monthly_trades),
            "buy_trades": len(buy_trades),
            "sell_trades": len(sell_trades),
            "monthly_profit": monthly_profit,
            "returns": returns,
            "portfolio": self.portfolio.copy()
        }
        
        return summary

def simulate_system_actions():
    """模拟系统操作"""
    backtest = BacktestSystem()
    
    # 获取所有DeepResearch完成的报告
    try:
        # 使用现有的数据库函数
        from src.utils.db import _execute
        
        # 获取最近一个月的报告
        one_month_ago = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d")
        
        reports = _execute("""
            SELECT ticker, content, created_at 
            FROM reports 
            WHERE created_at >= ? 
            ORDER BY created_at DESC
        """, (one_month_ago,))
        
        for report in reports:
            ticker, content, created_at = report
            
            # 解析报告内容，判断操作建议
            # 这里简化处理，根据投资评分判断
            try:
                # 获取该股票的投资评分
                from src.analysis.scoring import compute_buy_score
                base_score, reasons = compute_buy_score(ticker)
                
                # 模拟DeepResearch置信度
                report_conf = 0.8
                final_score = max(0.0, min(1.0, 0.7 * base_score + 0.3 * report_conf))
                
                current_price = backtest.get_current_price(ticker)
                if current_price == 0:
                    continue
                
                # 执行操作
                if final_score >= 0.7:
                    # 买入建议
                    if ticker not in backtest.portfolio:
                        backtest.execute_buy(ticker, current_price, created_at, f"系统买入建议，评分{final_score:.2f}")
                else:
                    # 观望建议，如果已持仓且亏损超过10%，考虑止损
                    if ticker in backtest.portfolio:
                        position = backtest.portfolio[ticker]
                        if current_price < position["avg_cost"] * 0.9:  # 亏损超过10%
                            backtest.execute_sell(ticker, current_price, created_at, f"止损卖出，亏损{(current_price/position['avg_cost']-1)*100:.1f}%")
                            
            except Exception as e:
                log("backtest_error", ticker=ticker, error=str(e))
                continue
                
    except Exception as e:
        log("backtest_db_error", error=str(e))
    
    return backtest

if __name__ == "__main__":
    # 测试回测系统
    backtest = simulate_system_actions()
    summary = backtest.get_monthly_summary()
    
    print("=== 回测月度总结 ===")
    print(f"月份: {summary['month']}")
    print(f"总交易次数: {summary['total_trades']}")
    print(f"买入次数: {summary['buy_trades']}")
    print(f"卖出次数: {summary['sell_trades']}")
    print(f"本月收益: ${summary['monthly_profit']:.2f}")
    print(f"总收益率: {summary['returns']['return_pct']:.2f}%")
    print(f"当前组合价值: ${summary['returns']['current_value']:.2f}")
    print(f"现金: ${summary['returns']['cash']:.2f}")
    print(f"持仓数量: {summary['returns']['positions']}")
