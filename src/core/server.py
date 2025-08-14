import os, json
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from src.utils import db
from src.utils.logging import log

app = FastAPI(title="股票智能助手", description="自然语言交互的股票管理系统")

# 挂载静态文件
import os
static_dir = os.path.join(os.path.dirname(__file__), "..", "static")
app.mount("/static", StaticFiles(directory=static_dir), name="static")

class TradeIn(BaseModel):
    action: str = None  # BUY/SELL (兼容旧版本)
    side: str = None    # buy/sell (新版本)
    ticker: str
    qty: float
    price: float
    
    def get_action(self) -> str:
        """获取标准化的action"""
        if self.action:
            return self.action.upper()
        elif self.side:
            return self.side.upper()
        else:
            raise ValueError("Either action or side must be provided")

@app.get("/")
def root():
    """返回前端页面"""
    return FileResponse("src/static/index.html")

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/holdings")
def holdings():
    return {"data": db.list_holdings()}

@app.post("/holdings/trade")
def trade(t: TradeIn):
    action = t.action.upper()
    if action not in ("BUY","SELL"):
        raise HTTPException(400, "action must be BUY or SELL")
    qty = t.qty if action=="BUY" else -t.qty
    db.record_trade(t.ticker, action, t.qty, t.price)
    db.upsert_holding(t.ticker, qty, t.price)
    log("trade_recorded", action=action, ticker=t.ticker, qty=t.qty, price=t.price)
    return {"ok": True}

@app.get("/reports")
def reports(ticker: str | None = Query(default=None)):
    return {"data": db.list_reports(ticker)}

@app.get("/evidence")
def evidence(ticker: str, hours: int = 24, limit: int = 100):
    return {"data": db.list_evidence(ticker, hours, limit)}

@app.get("/candidates")
def candidates():
    """获取候选股票列表"""
    # 使用正确的数据库函数
    try:
        import sqlite3
        import os
        db_path = os.path.join(os.getcwd(), "data", "agent.db")
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        cursor = conn.execute("SELECT * FROM candidates ORDER BY created_at DESC LIMIT 20")
        result = [dict(row) for row in cursor.fetchall()]
        conn.close()
        return result
    except Exception as e:
        log("candidates_error", error=str(e))
        return []

@app.post("/trade")
def record_trade(trade: TradeIn):
    """记录交易（兼容前端）"""
    try:
        action = trade.get_action()
        if action not in ("BUY", "SELL"):
            raise HTTPException(400, "action must be BUY or SELL")
        
        qty = trade.qty if action == "BUY" else -trade.qty
        db.record_trade(trade.ticker, action, trade.qty, trade.price)
        db.upsert_holding(trade.ticker, qty, trade.price)
        
        log("trade_recorded", action=action, ticker=trade.ticker, qty=trade.qty, price=trade.price)
        return {"ok": True, "message": f"{action} {trade.qty} shares of {trade.ticker} at ${trade.price}"}
    except ValueError as e:
        raise HTTPException(400, str(e))

@app.post("/identify-ticker")
def identify_ticker(request: dict):
    """使用LLM识别股票代码"""
    try:
        text = request.get("text", "").strip()
        if not text:
            raise HTTPException(400, "text is required")
        
        # 先尝试硬编码映射
        ticker_mapping = {
            "苹果": "AAPL", "apple": "AAPL", "apple inc": "AAPL",
            "谷歌": "GOOGL", "google": "GOOGL", "alphabet": "GOOGL",
            "微软": "MSFT", "microsoft": "MSFT", "microsoft corporation": "MSFT",
            "特斯拉": "TSLA", "tesla": "TSLA", "tesla inc": "TSLA",
            "英伟达": "NVDA", "nvidia": "NVDA", "nvidia corporation": "NVDA",
            "亚马逊": "AMZN", "amazon": "AMZN", "amazon.com": "AMZN",
            "meta": "META", "facebook": "META", "meta platforms": "META",
            "英特尔": "INTC", "intel": "INTC", "intel corporation": "INTC",
            "高通": "QCOM", "qualcomm": "QCOM", "qualcomm incorporated": "QCOM",
            "甲骨文": "ORCL", "oracle": "ORCL", "oracle corporation": "ORCL",
            "salesforce": "CRM", "salesforce.com": "CRM",
            "netflix": "NFLX", "netflix inc": "NFLX",
            "amd": "AMD", "advanced micro devices": "AMD"
        }
        
        # 转换为小写进行匹配
        text_lower = text.lower()
        
        # 尝试硬编码映射
        for company, ticker in ticker_mapping.items():
            if company in text_lower:
                return {
                    "ticker": ticker,
                    "company_name": text,
                    "success": True,
                    "method": "hardcoded"
                }
        
        # 如果硬编码映射失败，尝试使用LLM
        try:
            # 导入LLM客户端
            from src.analysis.llm_client import _client
            from src.utils.config import config
            
            client = _client()
            
            # 构建提示词
            prompt = f"""你是一个股票代码识别专家。请识别以下文本中提到的公司对应的股票代码。

输入文本：{text}

请分析文本中提到的公司，并返回对应的股票代码。只返回JSON格式，不要其他内容。

返回格式示例：
{{"ticker": "AAPL", "company_name": "Apple Inc."}}

如果没有找到相关股票，返回：
{{"ticker": null, "company_name": null}}

注意：
1. 只返回在文本中明确提到的公司对应的股票代码
2. 如果提到"苹果"，应该返回"AAPL"
3. 如果提到"谷歌"，应该返回"GOOGL"
4. 如果提到"微软"，应该返回"MSFT"
5. 如果提到"特斯拉"，应该返回"TSLA"
6. 如果提到"英伟达"，应该返回"NVDA"
7. 如果提到"亚马逊"，应该返回"AMZN"
8. 如果提到"Meta"或"Facebook"，应该返回"META"
9. 不要推测或添加未明确提到的公司"""

            # 调用LLM
            response = client.responses.create(
                model=config.openai.llm_model,
                input=prompt,
                reasoning={"effort": "minimal"}
            )
            
            result_text = response.output[1].content[0].text.strip()
            
            # 尝试解析JSON
            try:
                import json
                result = json.loads(result_text)
                ticker = result.get("ticker")
                company_name = result.get("company_name")
                
                if ticker:
                    return {
                        "ticker": ticker,
                        "company_name": company_name,
                        "success": True,
                        "method": "llm"
                    }
                else:
                    return {
                        "ticker": None,
                        "company_name": None,
                        "success": False,
                        "message": "未找到匹配的股票代码",
                        "method": "llm"
                    }
                    
            except json.JSONDecodeError:
                # 如果JSON解析失败，尝试直接提取股票代码
                import re
                ticker_match = re.search(r'([A-Z]{2,5})', result_text)
                if ticker_match:
                    ticker = ticker_match.group(1)
                    return {
                        "ticker": ticker,
                        "company_name": "LLM识别",
                        "success": True,
                        "method": "llm_regex"
                    }
                else:
                    return {
                        "ticker": None,
                        "company_name": None,
                        "success": False,
                        "message": "LLM返回格式异常",
                        "method": "llm_regex"
                    }
                    
        except Exception as llm_error:
            # LLM调用失败，记录错误但返回硬编码结果
            log("llm_fallback", error=str(llm_error))
            return {
                "ticker": None,
                "company_name": None,
                "success": False,
                "message": f"LLM调用失败: {str(llm_error)}",
                "method": "llm_failed"
            }
                
    except Exception as e:
        log("ticker_identification_error", error=str(e))
        raise HTTPException(500, f"股票代码识别失败: {str(e)}")
