#!/usr/bin/env python3
"""
Prompt模板系统
集中管理所有LLM提示词，便于维护和优化
"""

from typing import Dict, Any
from string import Template

class PromptTemplates:
    """Prompt模板集合"""
    
    # 情感分析模板
    SENTIMENT_ANALYSIS = Template(
        "判定文本的情绪（positive/neutral/negative）并给出置信度0~1。只返回JSON。文本：$text"
    )
    
    # 价值筛选模板
    VALUE_SCREENING = Template(
        "判断以下信息是否'可能影响财报/市场份额/监管/估值'，请只输出JSON："
        "{\"keep\":true/false,\"value_score\":0~1,\"category\":\"earnings|share|regulatory|valuation|other\",\"reasons\":\"<=20字中文\"}。"
        "信息：$text"
    )
    
    # 快速判断模板
    QUICK_JUDGE = Template(
        "你是股票交易顾问，用简洁中文给出结论（买/卖/观望）与置信度，并列出理由。信息：$context"
    )
    
    # DeepResearch中文报告模板
    DEEP_RESEARCH_CHINESE = Template(
        "请对$ticker股票进行深度研究和分析，基于以下线索摘要生成中文报告。\n\n"
        "分析要求：\n"
        "1. 新闻事件：详细描述每个重要事件，包括时间、地点、人物、具体数字\n"
        "2. 市场影响：分析对股价、成交量、市场情绪的具体影响\n"
        "3. 技术分析：包括价格走势、支撑阻力位、技术指标变化\n"
        "4. 基本面分析：财务数据、业务发展、竞争态势\n"
        "5. 风险因素：政策风险、市场风险、技术风险等\n"
        "6. 投资建议：短期、中期、长期的投资策略建议\n"
        "7. 相关股票：分析对相关股票的影响\n"
        "8. 行业影响：对整个行业的影响\n"
        "9. 未来展望：基于当前情况的未来3-6个月预测\n"
        "10. 数据支撑：尽可能提供具体的数据、图表描述、百分比等\n\n"
        "线索摘要: $evidence_summary\n\n"
        "请确保报告内容详实、分析深入、数据准确，使用中文输出，总字数不少于10000字符。"
    )
    
    # 简化版DeepResearch模板（用于测试）
    DEEP_RESEARCH_SIMPLE = Template(
        "你是卖方分析师。请用中文写一份面向交易决策的简报，包含以下内容：\n"
        "- 关键事实（含数字）\n"
        "- 潜在影响（收入/利润/估值/监管）\n"
        "- 不确定性分析\n"
        "- 引用来源\n\n"
        "标的: $ticker\n"
        "线索摘要: $evidence_summary\n\n"
        "请给出近30天最关键变化，并提供引用链接。输出JSON格式。"
    )
    
    # 新闻去重模板
    NEWS_DEDUPLICATION = Template(
        "你是一个专业的金融新闻去重专家。请分析以下新闻列表，识别内容相似或重复的新闻。\n\n"
        "新闻列表：\n$news_list\n\n"
        "请按以下JSON格式返回结果：\n"
        "{\n"
        '  "similarity_groups": [\n'
        '    {\n'
        '      "group_id": "group_1",\n'
        '      "event_type": "earnings",\n'
        '      "main_news": 0,\n'
        '      "similar_news": [1, 2],\n'
        '      "similarity_reason": "都报道了NVIDIA Q3财报，核心数据相同",\n'
        '      "similarity_score": 0.95\n'
        '    }\n'
        '  ],\n'
        '  "unique_news_indices": [0, 3, 4],\n'
        '  "deduplication_reason": "基于事件类型和内容相似性分析，保留最具代表性的新闻",\n'
        '  "event_summary": "NVIDIA Q3财报超预期，多家媒体报道同一事件"\n'
        '}\n\n'
        "判断标准：\n"
        "1. 事件类型匹配：财报、并购、监管、评级等\n"
        "2. 核心事实相同：数据、时间、金额等关键信息\n"
        "3. 影响评估相似：对股价、行业的影响预期\n"
        "4. 相似度阈值：>0.9高度重复，>0.8中度重复\n\n"
        "请确保返回有效的JSON格式，相似度评分要准确反映内容重复程度。"
    )

    # 新闻汇总模板
    NEWS_SUMMARIZATION = Template(
        "请将以下几条关于同一事件的新闻汇总成一条，保留最重要的信息：\n\n"
        "新闻列表：\n$news_list\n\n"
        "请按以下格式返回：\n"
        "{\n"
        '    "title": "汇总后的标题",\n'
        '    "summary": "汇总后的摘要，包含所有重要信息",\n'
        '    "sources": ["来源1", "来源2", "来源3"],\n'
        '    "key_points": ["要点1", "要点2", "要点3"]\n'
        "}\n\n"
        "要求：\n"
        "1. 标题简洁明了\n"
        "2. 摘要包含所有关键信息\n"
        "3. 列出所有来源\n"
        "4. 提取3-5个关键要点"
    )

class PromptManager:
    """Prompt管理器"""
    
    def __init__(self):
        self.templates = PromptTemplates()
    
    def get_sentiment_prompt(self, text: str) -> str:
        """获取情感分析prompt"""
        return self.templates.SENTIMENT_ANALYSIS.substitute(text=text)
    
    def get_value_screening_prompt(self, text: str) -> str:
        """获取价值筛选prompt"""
        return self.templates.VALUE_SCREENING.substitute(text=text)
    
    def get_quick_judge_prompt(self, context: Dict[str, Any]) -> str:
        """获取快速判断prompt"""
        context_str = str(context)
        return self.templates.QUICK_JUDGE.substitute(context=context_str)
    
    def get_deep_research_prompt(self, ticker: str, evidence_summary: str, simple: bool = False) -> str:
        """获取DeepResearch prompt"""
        if simple:
            return self.templates.DEEP_RESEARCH_SIMPLE.substitute(
                ticker=ticker, 
                evidence_summary=evidence_summary
            )
        else:
            return self.templates.DEEP_RESEARCH_CHINESE.substitute(
                ticker=ticker, 
                evidence_summary=evidence_summary
            )
    
    def get_news_deduplication_prompt(self, news_list: str) -> str:
        """获取新闻去重prompt"""
        return self.templates.NEWS_DEDUPLICATION.substitute(news_list=news_list)
    
    def get_news_summarization_prompt(self, news_list: str) -> str:
        """获取新闻汇总prompt"""
        return self.templates.NEWS_SUMMARIZATION.substitute(news_list=news_list)

# 全局prompt管理器实例
prompt_manager = PromptManager()

# 为了向后兼容，提供直接的函数接口
def get_sentiment_prompt(text: str) -> str:
    """获取情感分析prompt"""
    return prompt_manager.get_sentiment_prompt(text)

def get_value_screening_prompt(text: str) -> str:
    """获取价值筛选prompt"""
    return prompt_manager.get_value_screening_prompt(text)

def get_quick_judge_prompt(context: Dict[str, Any]) -> str:
    """获取快速判断prompt"""
    return prompt_manager.get_quick_judge_prompt(context)

def get_deep_research_prompt(ticker: str, evidence_summary: str, simple: bool = False) -> str:
    """获取DeepResearch prompt"""
    return prompt_manager.get_deep_research_prompt(ticker, evidence_summary, simple)

def get_news_deduplication_prompt(news_list: str) -> str:
    """获取新闻去重prompt"""
    return prompt_manager.get_news_deduplication_prompt(news_list)

def get_news_summarization_prompt(news_list: str) -> str:
    """获取新闻汇总prompt"""
    return prompt_manager.get_news_summarization_prompt(news_list)
