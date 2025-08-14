#!/usr/bin/env python3
"""
真正简单的数据库模块 - 就几个函数，没有复杂的类
"""
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from src.utils.config import config

_LOCK = threading.Lock()

def _connect():
    """获取数据库连接"""
    Path(config.storage.sqlite_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.storage.sqlite_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def _execute(sql, params=()):
    """执行SQL，返回结果"""
    with _LOCK:
        conn = _connect()
        try:
            cursor = conn.execute(sql, params)
            if sql.strip().upper().startswith('SELECT'):
                return cursor.fetchall()
            else:
                conn.commit()
                return []
        finally:
            conn.close()

# 创建表
_SCHEMA = """
CREATE TABLE IF NOT EXISTS holdings (
    ticker TEXT PRIMARY KEY, qty REAL DEFAULT 0, avg_cost REAL DEFAULT 0, 
    highest REAL DEFAULT 0, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS trades (
    id INTEGER PRIMARY KEY, ticker TEXT, side TEXT, qty REAL, price REAL, ts TEXT
);
CREATE TABLE IF NOT EXISTS evidence_items (
    id TEXT PRIMARY KEY, ticker TEXT, title TEXT, summary TEXT, url TEXT, 
    source TEXT, tag TEXT, sentiment_label TEXT, sentiment_score REAL,
    keep INTEGER DEFAULT 0, value_score REAL DEFAULT 0, score REAL DEFAULT 0, 
    topic_fp TEXT, ts TEXT
);
CREATE TABLE IF NOT EXISTS evidence_total (
    ticker TEXT PRIMARY KEY, total REAL DEFAULT 0, updated_at TEXT
);
CREATE TABLE IF NOT EXISTS reports (
    id INTEGER PRIMARY KEY, ticker TEXT, title TEXT, content TEXT, sources TEXT,
    evidence REAL, confidence REAL, created_at TEXT
);
CREATE TABLE IF NOT EXISTS candidates (
    id INTEGER PRIMARY KEY, ticker TEXT, score REAL, reasons TEXT, created_at TEXT
);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
"""

def init_db():
    """初始化数据库"""
    for sql in _SCHEMA.strip().split(';'):
        if sql.strip():
            _execute(sql)

def nowz():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

# 持仓操作
def upsert_holding(ticker, qty, avg_cost):
    """更新或插入持仓"""
    ticker = ticker.upper()
    existing = _execute("SELECT * FROM holdings WHERE ticker=?", (ticker,))
    
    if existing:
        old = existing[0]
        new_qty = old['qty'] + qty
        if new_qty <= 0:
            _execute("DELETE FROM holdings WHERE ticker=?", (ticker,))
            return
        new_avg = (old['qty'] * old['avg_cost'] + qty * avg_cost) / new_qty
        new_hi = max(old['highest'], avg_cost)
        _execute("UPDATE holdings SET qty=?, avg_cost=?, highest=?, updated_at=? WHERE ticker=?",
                (new_qty, new_avg, new_hi, nowz(), ticker))
    else:
        _execute("INSERT INTO holdings VALUES(?,?,?,?,?)", (ticker, qty, avg_cost, avg_cost, nowz()))

def get_holding(ticker):
    """获取持仓"""
    rows = _execute("SELECT * FROM holdings WHERE ticker=?", (ticker.upper(),))
    return dict(rows[0]) if rows else None

def list_holdings():
    """获取所有持仓"""
    rows = _execute("SELECT * FROM holdings ORDER BY ticker")
    return [dict(row) for row in rows]

def update_highest(ticker, price):
    """更新最高价"""
    holding = get_holding(ticker)
    if holding and price > holding['highest']:
        _execute("UPDATE holdings SET highest=?, updated_at=? WHERE ticker=?",
                (price, nowz(), ticker.upper()))

# 交易操作
def record_trade(ticker, side, qty, price):
    """记录交易"""
    _execute("INSERT INTO trades(ticker,side,qty,price,ts) VALUES(?,?,?,?,?)",
            (ticker.upper(), side, qty, price, nowz()))

# 证据操作
def save_evidence_item(item):
    """保存证据项"""
    _execute("""INSERT OR REPLACE INTO evidence_items
        (id,ticker,title,summary,url,source,tag,sentiment_label,sentiment_score,keep,value_score,score,topic_fp,ts)
        VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (item['id'], item['ticker'], item.get('title'), item.get('summary'),
         item.get('url'), item.get('source'), item.get('tag'),
         item.get('sentiment_label'), item.get('sentiment_score'),
         1 if item.get('keep') else 0, item.get('value_score',0.0),
         item.get('score',0.0), item.get('topic_fp'), item.get('ts') or nowz()))

def sum_evidence(ticker, window_hours=24):
    """计算证据总分"""
    result = _execute("""SELECT COALESCE(SUM(score),0) as total 
        FROM evidence_items WHERE ticker=? AND ts >= datetime('now','-' || ? || ' hours')""",
        (ticker.upper(), window_hours))
    return result[0]['total'] if result else 0.0

def list_evidence(ticker, window_hours=24, limit=100):
    """获取证据列表"""
    rows = _execute("""SELECT id,title,source,tag,score,ts 
        FROM evidence_items WHERE ticker=? AND ts >= datetime('now','-' || ? || ' hours') 
        ORDER BY ts DESC LIMIT ?""", (ticker.upper(), window_hours, limit))
    return [dict(row) for row in rows]

def set_evidence_total(ticker, total):
    """设置证据总分"""
    _execute("INSERT OR REPLACE INTO evidence_total VALUES(?,?,?)",
            (ticker.upper(), total, nowz()))

# 报告操作
def insert_report(ticker, title, content, sources_json, evidence, confidence):
    """插入报告"""
    _execute("INSERT INTO reports(ticker,title,content,sources,evidence,confidence,created_at) VALUES(?,?,?,?,?,?,?)",
            (ticker.upper(), title, content, sources_json, evidence, confidence, nowz()))

def list_reports(ticker=None, limit=20):
    """获取报告列表"""
    if ticker:
        rows = _execute("SELECT id,ticker,title,evidence,confidence,created_at FROM reports WHERE ticker=? ORDER BY id DESC LIMIT ?",
                       (ticker.upper(), limit))
    else:
        rows = _execute("SELECT id,ticker,title,evidence,confidence,created_at FROM reports ORDER BY id DESC LIMIT ?", (limit,))
    return [dict(row) for row in rows]

# KV操作
def put_kv(key, value):
    """设置键值对"""
    _execute("INSERT OR REPLACE INTO kv VALUES(?,?)", (key, value))

def get_kv(key, default=None):
    """获取键值对"""
    rows = _execute("SELECT v FROM kv WHERE k=?", (key,))
    return rows[0]['v'] if rows else default

# 初始化
if __name__ == "__main__":
    init_db()
    print("✅ 数据库初始化完成")
