#!/usr/bin/env python3
"""
股票代码智能映射系统
支持硬编码映射和LLM智能识别
"""

from typing import List, Dict
import re
from src.analysis.llm_client import _client
from src.utils.config import config

# 硬编码映射表：股票代码 -> 相关名称/别名
TICKER_MAPPINGS = {
    "NVDA": ["nvidia", "nvidia corporation", "nvidia inc"],
    "AAPL": ["apple", "apple inc", "apple computer", "iphone", "ipad", "mac"],
    "MSFT": ["microsoft", "microsoft corporation", "windows", "office", "azure"],
    "GOOGL": ["google", "alphabet", "alphabet inc", "youtube", "android"],
    "AMZN": ["amazon", "amazon.com", "amazon inc", "aws", "prime"],
    "META": ["facebook", "meta", "meta platforms", "instagram", "whatsapp"],
    "TSLA": ["tesla", "tesla inc", "tesla motors", "model s", "model 3"],
    "AMD": ["advanced micro devices", "amd inc", "ryzen", "radeon"],
    "NFLX": ["netflix", "netflix inc"],
    "CRM": ["salesforce", "salesforce.com", "salesforce inc"],
    "ORCL": ["oracle", "oracle corporation"],
    "INTC": ["intel", "intel corporation", "intel corp"],
    "QCOM": ["qualcomm", "qualcomm incorporated"],
    "NVDA": ["nvidia", "nvidia corporation", "nvidia inc"],
    "AMD": ["advanced micro devices", "amd inc", "ryzen", "radeon"],
}

def find_tickers_by_hardcoded_mapping(text: str) -> List[str]:
    """
    使用硬编码映射表查找股票代码
    性能高，处理常见情况
    """
    text_lower = text.lower()
    found_tickers = []
    
    for ticker, aliases in TICKER_MAPPINGS.items():
        if any(alias in text_lower for alias in aliases):
            found_tickers.append(ticker)
    
    return found_tickers

def identify_tickers_by_llm(text: str) -> List[str]:
    """
    使用LLM智能识别新闻中的股票代码
    处理特殊情况，准确度高
    """
    try:
        client = _client()
        
        # 构建提示词
        prompt = f"""你是一个股票代码识别专家。请识别以下新闻文本中提到的股票代码。

新闻文本：
{text}

请分析文本中提到的公司，并返回对应的股票代码。只返回JSON格式，不要其他内容。

返回格式示例：
{{"tickers": ["NVDA", "MSFT"]}}

如果没有找到相关股票，返回：
{{"tickers": []}}

注意：
1. 只返回在新闻中明确提到的公司对应的股票代码
2. 如果提到"NVIDIA"，应该返回"NVDA"
3. 如果提到"Microsoft"，应该返回"MSFT"
4. 不要推测或添加未明确提到的公司"""

        # 调用LLM
        response = client.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        
        result_text = response.output[1].content[0].text.strip()
        
        # 尝试解析JSON
        import json
        try:
            result = json.loads(result_text)
            tickers = result.get("tickers", [])
            # 验证股票代码格式
            valid_tickers = [t for t in tickers if isinstance(t, str) and len(t) <= 5]
            return valid_tickers
        except json.JSONDecodeError:
            # 如果JSON解析失败，尝试正则提取
            return extract_tickers_by_regex(result_text)
            
    except Exception as e:
        # LLM调用失败时，回退到正则表达式
        return extract_tickers_by_regex(text)

def extract_tickers_by_regex(text: str) -> List[str]:
    """
    使用正则表达式提取股票代码
    作为LLM失败时的备用方案
    """
    # 匹配大写字母组成的股票代码（2-5个字符）
    ticker_pattern = r'\b[A-Z]{2,5}\b'
    potential_tickers = re.findall(ticker_pattern, text.upper())
    
    # 过滤掉常见的非股票代码词汇
    common_words = {'THE', 'AND', 'FOR', 'ARE', 'NOT', 'BUT', 'YOU', 'ALL', 'CAN', 'HAS', 'HER', 'HIS', 'ITS', 'OUR', 'THEY', 'WAS', 'WILL', 'WITH', 'FROM', 'THAT', 'THIS', 'HAVE', 'BEEN', 'SAID', 'EACH', 'WHICH', 'SHE', 'DO', 'HOW', 'THEIR', 'IF', 'WILL', 'UP', 'ONE', 'ABOUT', 'OUT', 'MANY', 'THEN', 'THEM', 'THESE', 'SO', 'SOME', 'HER', 'WOULD', 'MAKE', 'LIKE', 'INTO', 'HIM', 'TIME', 'TWO', 'MORE', 'GO', 'NO', 'WAY', 'COULD', 'MY', 'THAN', 'FIRST', 'BEEN', 'CALL', 'WHO', 'ITS', 'NOW', 'FIND', 'LONG', 'DOWN', 'DAY', 'DID', 'GET', 'COME', 'MADE', 'MAY', 'PART'}
    
    valid_tickers = [t for t in potential_tickers if t not in common_words]
    return valid_tickers

def find_related_tickers(text: str, use_llm: bool = True) -> List[str]:
    """
    混合方案：先硬编码匹配，再LLM补充，最后正则表达式兜底
    
    Args:
        text: 新闻文本
        use_llm: 是否使用LLM（默认True）
    
    Returns:
        找到的股票代码列表
    """
    found_tickers = []
    
    # 1. 硬编码映射匹配（快速）
    hardcoded_tickers = find_tickers_by_hardcoded_mapping(text)
    found_tickers.extend(hardcoded_tickers)
    
    # 2. 正则表达式匹配（处理股票代码直接出现的情况）
    regex_tickers = extract_tickers_by_regex(text)
    found_tickers.extend(regex_tickers)
    
    # 3. 如果前两步都没找到，且启用LLM，则使用LLM智能识别
    if not found_tickers and use_llm:
        llm_tickers = identify_tickers_by_llm(text)
        found_tickers.extend(llm_tickers)
    
    # 4. 去重并过滤
    unique_tickers = list(set(found_tickers))
    
    # 5. 只返回配置中允许的股票代码
    allowed_tickers = set(config.news.tickers)
    filtered_tickers = [t for t in unique_tickers if t in allowed_tickers]
    
    return filtered_tickers

def get_ticker_aliases(ticker: str) -> List[str]:
    """
    获取指定股票代码的所有别名
    """
    return TICKER_MAPPINGS.get(ticker.upper(), [])

def add_ticker_alias(ticker: str, alias: str):
    """
    添加新的股票代码别名
    """
    ticker_upper = ticker.upper()
    if ticker_upper not in TICKER_MAPPINGS:
        TICKER_MAPPINGS[ticker_upper] = []
    
    if alias.lower() not in TICKER_MAPPINGS[ticker_upper]:
        TICKER_MAPPINGS[ticker_upper].append(alias.lower())

# 测试函数
if __name__ == "__main__":
    # 测试硬编码映射
    test_text = "NVIDIA shares jump after earnings, Microsoft also reports strong results"
    print("测试文本:", test_text)
    
    # 硬编码匹配
    hardcoded = find_tickers_by_hardcoded_mapping(test_text)
    print("硬编码匹配:", hardcoded)
    
    # 混合方案
    mixed = find_related_tickers(test_text, use_llm=False)
    print("混合方案（无LLM）:", mixed)
