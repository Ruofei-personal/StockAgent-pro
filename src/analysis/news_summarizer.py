#!/usr/bin/env python3
"""
新闻汇总模块
将相似新闻合并成一条，生成汇总摘要
"""

import json
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.analysis.llm_client import _client
from src.utils.config import config
from src.utils.logging import log

def summarize_similar_news(news_list):
    """
    将相似新闻汇总成一条
    
    Args:
        news_list: 新闻列表
    
    Returns:
        dict: 汇总后的新闻
    """
    if len(news_list) <= 1:
        return news_list[0] if news_list else None
    
    try:
        client = _client()
        
        # 使用prompt管理器获取汇总prompt
        from src.utils.prompts import prompt_manager
        prompt = prompt_manager.get_news_summarization_prompt(json.dumps(news_list, ensure_ascii=False, indent=2))

        # 调用GPT
        response = client.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        
        result_text = response.output[1].content[0].text.strip()
        
        try:
            result = json.loads(result_text)
            
            # 构建汇总后的新闻
            summarized_news = {
                "title": result.get("title", "新闻汇总"),
                "summary": result.get("summary", ""),
                "sources": result.get("sources", []),
                "key_points": result.get("key_points", []),
                "original_count": len(news_list),
                "is_summarized": True
            }
            
            # 计算汇总后的权重（取最高权重，但不超过2.0）
            max_score = max(news.get("score", 0) for news in news_list)
            summarized_news["score"] = min(max_score, 2.0)
            
            log("news_summarization_success", 
                original_count=len(news_list), 
                summarized_score=summarized_news["score"])
            
            return summarized_news
            
        except json.JSONDecodeError as e:
            log("news_summarization_json_error", error=str(e), response=result_text)
            # 如果GPT返回的不是有效JSON，使用简单的文本拼接
            return create_simple_summary(news_list)
            
    except Exception as e:
        log("news_summarization_error", error=str(e))
        # 出错时使用简单拼接
        return create_simple_summary(news_list)

def create_simple_summary(news_list):
    """创建简单的新闻汇总（fallback方案）"""
    if not news_list:
        return None
    
    # 简单拼接标题和摘要
    titles = [news.get("title", "") for news in news_list]
    summaries = [news.get("summary", "") for news in news_list]
    sources = [news.get("source", "") for news in news_list]
    
    # 取第一条新闻作为基础，添加其他信息
    base_news = news_list[0].copy()
    base_news["title"] = f"多源新闻汇总: {titles[0]}"
    base_news["summary"] = f"{summaries[0]} 此外，{summaries[1] if len(summaries) > 1 else ''}"
    base_news["sources"] = list(set(sources))  # 去重来源
    base_news["key_points"] = [f"来自{source}的报道" for source in list(set(sources))]  # 添加关键要点
    base_news["original_count"] = len(news_list)
    base_news["is_summarized"] = True
    
    # 权重取最高，但不超过2.0
    max_score = max(news.get("score", 0) for news in news_list)
    base_news["score"] = min(max_score, 2.0)
    
    return base_news

def process_news_batch(news_batch, ticker):
    """
    处理新闻批次，将相似新闻汇总
    
    Args:
        news_batch: 新闻批次
        ticker: 股票代码
    
    Returns:
        list: 处理后的新闻列表
    """
    if not news_batch:
        return []
    
    # 简单的相似性判断：标题包含相同关键词
    processed_news = []
    processed_indices = set()
    
    for i, news in enumerate(news_batch):
        if i in processed_indices:
            continue
            
        # 查找相似新闻
        similar_news = [news]
        similar_indices = [i]
        
        for j in range(i + 1, len(news_batch)):
            if j in processed_indices:
                continue
                
            # 简单的相似性判断：标题包含相同关键词
            if is_similar_news(news, news_batch[j]):
                similar_news.append(news_batch[j])
                similar_indices.extend([j])
        
        # 标记已处理
        processed_indices.update(similar_indices)
        
        if len(similar_news) > 1:
            # 汇总相似新闻
            summarized = summarize_similar_news(similar_news)
            if summarized:
                processed_news.append(summarized)
        else:
            # 单条新闻直接添加
            processed_news.append(news)
    
    return processed_news

def is_similar_news(news1, news2):
    """简单的相似性判断"""
    title1 = news1.get("title", "").lower()
    title2 = news2.get("title", "").lower()
    
    # 检查是否包含相同的关键词
    keywords = ["earnings", "财报", "merger", "并购", "acquisition", "收购", 
                "sec", "监管", "rating", "评级", "guidance", "业绩预告"]
    
    for keyword in keywords:
        if keyword in title1 and keyword in title2:
            return True
    
    return False

if __name__ == "__main__":
    # 测试新闻汇总功能
    test_news = [
        {
            "title": "NVIDIA Q3 Earnings Beat Expectations",
            "summary": "NVIDIA reported strong Q3 results with revenue up 45%",
            "source": "Reuters",
            "score": 1.4
        },
        {
            "title": "NVIDIA Reports Strong Q3 Results", 
            "summary": "NVIDIA's Q3 earnings exceeded analyst expectations",
            "source": "Bloomberg",
            "score": 1.4
        },
        {
            "title": "NVIDIA Q3 Performance Exceeds Estimates",
            "summary": "NVIDIA delivered better-than-expected Q3 financial results",
            "source": "CNBC", 
            "score": 1.4
        }
    ]
    
    print("=== 测试新闻汇总功能 ===")
    print(f"原始新闻数量: {len(test_news)}")
    print(f"原始总权重: {sum(n['score'] for n in test_news):.1f}")
    
    # 汇总相似新闻
    summarized = summarize_similar_news(test_news)
    
    if summarized:
        print(f"\n汇总后:")
        print(f"标题: {summarized['title']}")
        print(f"摘要: {summarized['summary'][:100]}...")
        print(f"来源: {', '.join(summarized['sources'])}")
        print(f"权重: {summarized['score']:.1f}")
        print(f"原始新闻数: {summarized['original_count']}")
        
        # 计算权重变化
        original_weight = sum(n['score'] for n in test_news)
        summarized_weight = summarized['score']
        weight_reduction = original_weight - summarized_weight
        
        print(f"\n权重变化:")
        print(f"原始总权重: {original_weight:.1f}")
        print(f"汇总后权重: {summarized_weight:.1f}")
        print(f"权重减少: {weight_reduction:.1f} ({weight_reduction/original_weight*100:.1f}%)")
        
        # 对DeepResearch触发的影响
        threshold = 2.0
        print(f"\n对DeepResearch触发的影响:")
        print(f"触发阈值: {threshold}")
        print(f"原始证据分: {original_weight:.1f} {'✅ 触发' if original_weight >= threshold else '❌ 不触发'}")
        print(f"汇总后证据分: {summarized_weight:.1f} {'✅ 触发' if summarized_weight >= threshold else '❌ 不触发'}")
        
        if original_weight >= threshold and summarized_weight < threshold:
            print("🎯 汇总成功避免了误触发！")
        elif original_weight < threshold and summarized_weight >= threshold:
            print("⚠️ 汇总后反而触发了，需要检查逻辑")
        else:
            print("📊 汇总对触发状态无影响")
