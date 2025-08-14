#!/usr/bin/env python3
"""
GPT去重模块
使用GPT检测新闻内容相似性，避免重复新闻累积权重
"""

import json
import time
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))

from src.analysis.llm_client import _client
from src.utils.config import config
from src.utils.logging import log

def check_news_similarity(news_list, max_similarity=0.8):
    """
    使用GPT检测新闻相似性
    
    Args:
        news_list: 新闻列表，每个元素包含title, summary, source
        max_similarity: 最大相似度阈值，超过则认为重复
    
    Returns:
        dict: 去重后的新闻列表和相似性分析
    """
    if len(news_list) <= 1:
        return {
            "unique_news": news_list,
            "similarity_groups": [],
            "deduplication_stats": {"total": len(news_list), "unique": len(news_list), "duplicates": 0}
        }
    
    try:
        client = _client()
        
        # 使用prompt管理器获取去重prompt
        from src.utils.prompts import prompt_manager
        prompt = prompt_manager.get_news_deduplication_prompt(json.dumps(news_list, ensure_ascii=False, indent=2))

        # 调用GPT
        response = client.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        
        result_text = response.output[1].content[0].text.strip()
        
        try:
            result = json.loads(result_text)
            
            # 验证结果格式
            if not isinstance(result, dict) or "unique_news_indices" not in result:
                raise ValueError("GPT返回格式不正确")
            
            # 构建去重后的新闻列表
            unique_news = [news_list[i] for i in result.get("similarity_groups", [])]
            
            # 添加统计信息
            dedup_stats = {
                "total": len(news_list),
                "unique": len(unique_news),
                "duplicates": len(news_list) - len(unique_news)
            }
            
            log("gpt_deduplication_success", 
                total=dedup_stats["total"], 
                unique=dedup_stats["unique"], 
                duplicates=dedup_stats["duplicates"])
            
            return {
                "unique_news": unique_news,
                "similarity_groups": result.get("similarity_groups", []),
                "deduplication_stats": dedup_stats
            }
            
        except json.JSONDecodeError as e:
            log("gpt_deduplication_json_error", error=str(e), response=result_text)
            # 如果GPT返回的不是有效JSON，返回原始列表
            return {
                "unique_news": news_list,
                "similarity_groups": [],
                "deduplication_stats": {"total": len(news_list), "unique": len(news_list), "duplicates": 0}
            }
            
    except Exception as e:
        log("gpt_deduplication_error", error=str(e))
        # 出错时返回原始列表
        return {
            "unique_news": news_list,
            "similarity_groups": [],
            "deduplication_stats": {"total": len(news_list), "unique": len(news_list), "duplicates": 0}
        }

def apply_similarity_decay(news_list, similarity_groups):
    """
    根据相似性分析结果应用权重衰减
    
    Args:
        news_list: 原始新闻列表
        similarity_groups: 相似性分组结果
    
    Returns:
        list: 应用衰减后的新闻列表
    """
    if not similarity_groups:
        return news_list
    
    # 创建衰减后的新闻列表
    decayed_news = []
    
    for i, news in enumerate(news_list):
        # 检查是否在相似组中
        in_similarity_group = False
        decay_factor = 1.0
        
        for group in similarity_groups:
            if i in group.get("similar_news", []):
                in_similarity_group = True
                # 根据相似度应用衰减
                similarity_score = group.get("similarity_score", 0.8)
                if similarity_score > 0.9:
                    decay_factor = 0.2  # 高度相似，衰减80%
                elif similarity_score > 0.8:
                    decay_factor = 0.5  # 中度相似，衰减50%
                break
        
        # 应用衰减
        if in_similarity_group:
            # 在原始新闻中添加衰减标记
            news_copy = news.copy()
            news_copy["similarity_decay"] = decay_factor
            news_copy["original_score"] = news.get("score", 1.0)
            news_copy["score"] = news.get("score", 1.0) * decay_factor
            news_copy["deduplication_note"] = f"内容相似，权重衰减{int((1-decay_factor)*100)}%"
            decayed_news.append(news_copy)
        else:
            decayed_news.append(news)
    
    return decayed_news

def deduplicate_news_batch(news_batch, ticker, window_hours=24):
    """
    批量去重新闻
    
    Args:
        news_batch: 新闻批次
        ticker: 股票代码
        window_hours: 时间窗口
    
    Returns:
        dict: 去重结果
    """
    if not news_batch:
        return {"unique_news": [], "similarity_groups": [], "deduplication_stats": {"total": 0, "unique": 0, "duplicates": 0}}
    
    # 检查新闻批次大小，如果太大则分批处理
    max_batch_size = 20  # GPT一次处理的最大新闻数量
    
    if len(news_batch) <= max_batch_size:
        # 小批次直接处理
        return check_news_similarity(news_batch)
    else:
        # 大批次分批处理
        all_unique_news = []
        all_similarity_groups = []
        total_duplicates = 0
        
        for i in range(0, len(news_batch), max_batch_size):
            batch = news_batch[i:i+max_batch_size]
            result = check_news_similarity(batch)
            
            all_unique_news.extend(result["unique_news"])
            all_similarity_groups.extend(result["similarity_groups"])
            total_duplicates += result["deduplication_stats"]["duplicates"]
            
            # 避免API调用过于频繁
            if i + max_batch_size < len(news_batch):
                time.sleep(1)
        
        return {
            "unique_news": all_unique_news,
            "similarity_groups": all_similarity_groups,
            "deduplication_stats": {
                "total": len(news_batch),
                "unique": len(all_unique_news),
                "duplicates": total_duplicates
            }
        }

if __name__ == "__main__":
    # 测试去重功能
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
    
    print("=== 测试GPT去重功能 ===")
    print(f"原始新闻数量: {len(test_news)}")
    
    result = check_news_similarity(test_news)
    
    print(f"去重后新闻数量: {result['deduplication_stats']['unique']}")
    print(f"重复新闻数量: {result['deduplication_stats']['duplicates']}")
    
    if result['similarity_groups']:
        print("\n相似性分组:")
        for group in result['similarity_groups']:
            print(f"- 组 {group['group_id']}: 相似度 {group['similarity_score']:.2f}")
            print(f"  原因: {group['similarity_reason']}")
    
    print("\n去重后的新闻:")
    for i, news in enumerate(result['unique_news']):
        print(f"{i+1}. {news['title']} ({news['source']})")
