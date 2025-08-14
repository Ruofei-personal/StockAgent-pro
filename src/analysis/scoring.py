import yfinance as yf
import numpy as np

def _safe(v, default=0.0):
    try:
        return float(v)
    except Exception:
        return default

def compute_buy_score(ticker: str):
    # valuation + momentum blended score (0~1) with reasons
    t = yf.Ticker(ticker)
    info = t.info or {}

    hist = t.history(period="1y", interval="1d")
    if hist is None or hist.empty:
        return 0.5, ["数据不足"]
    close = hist["Close"].dropna()
    hi_52w = close.max()
    last = close.iloc[-1]
    drawdown = (hi_52w - last) / hi_52w if hi_52w > 0 else 0.0
    dd_score = min(max(drawdown, 0.0), 0.6)

    pe = _safe(info.get("trailingPE") or info.get("forwardPE") or 0, 0)
    ps = _safe(info.get("priceToSalesTrailing12Months") or 0, 0)
    pe_score = 0.2 if pe == 0 else min(0.2, 20.0 / (pe + 1e-6) * 0.02)
    ps_score = 0.2 if ps == 0 else min(0.2, 10.0 / (ps + 1e-6) * 0.02)

    lookback = close.iloc[-21:]
    mom20 = (lookback.iloc[-1] - lookback.iloc[0]) / lookback.iloc[0] if len(lookback) >= 2 else 0.0
    sma50 = close.rolling(50).mean().iloc[-1] if len(close) >= 50 else last
    above_sma = 1.0 if last >= sma50 else 0.0
    mom_score = max(0.0, min(0.3, (mom20 + 0.1)))

    score = dd_score + pe_score + ps_score + 0.3*mom_score + 0.1*above_sma
    score = max(0.0, min(1.0, score))

    reasons = [
        f"52周回撤 {drawdown:.1%}",
        f"PE≈{pe:.1f} PS≈{ps:.1f}（越低越可能更便宜）",
        f"20日动量 {mom20:.1%}；SMA50 {'之上' if above_sma>0.5 else '之下'}"
    ]
    return score, reasons
