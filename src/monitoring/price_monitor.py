import os
import yfinance as yf
from src.utils.logging import log
from src.utils import db
from src.utils.config import config

def check_risk_events():
    events = []
    holds = db.list_holdings()
    if not holds:
        return events
    
    # 只获取当前价格，不需要历史数据
    for h in holds:
        tkr = h["ticker"]
        try:
            # 使用更轻量的方式获取当前价格，避免下载大量历史数据
            ticker = yf.Ticker(tkr)
            # 只获取当前价格，不下载历史数据
            current_price = ticker.history(period="1d", interval="1d")["Close"].iloc[-1]
            cur = float(current_price)
        except Exception as e:
            log("price_fetch_error", ticker=tkr, error=str(e))
            continue

        avg = float(h["avg_cost"] or 0)
        db.update_highest(tkr, cur)
        highest = db.get_holding(tkr)["highest"]

        if avg > 0 and cur <= avg * (1.0 - config.risk.stop_loss_pct):
            events.append({"type":"stop_loss","ticker":tkr,"price":cur,"avg_cost":avg})
        if avg > 0 and cur >= avg * (1.0 + config.risk.take_profit_pct):
            events.append({"type":"take_profit","ticker":tkr,"price":cur,"avg_cost":avg})
        if highest and cur <= highest * (1.0 - config.risk.trail_stop_pct):
            events.append({"type":"trailing_stop","ticker":tkr,"price":cur,"peak":highest})

    return events
