#!/usr/bin/env python3
"""
DeepResearch任务监控器
定期检查Redis中存储的DeepResearch任务状态
"""
import os, json, asyncio
import redis.asyncio as redis
from src.utils.logging import log
from src.utils.config import config

def _r():
    return redis.from_url(config.redis.url, decode_responses=True)

async def check_deep_research_tasks():
    """检查所有待处理的DeepResearch任务"""
    r = _r()
    
    try:
        # 获取所有DeepResearch任务
        pattern = "dr:task:*"
        keys = await r.keys(pattern)
        
        if not keys:
            return
        
        log("checking_deep_research_tasks", count=len(keys))
        
        for key in keys:
            ticker = key.split(":")[-1]  # 从 "dr:task:NVDA" 提取 "NVDA"
            task_id = await r.get(key)
            
            if not task_id:
                continue
            
            # 检查任务状态
            from src.analysis.llm_client import query_deepresearch_result
            result = query_deepresearch_result(task_id, max_wait=60)  # 只等待1分钟检查
            
            if result.get("status") == "completed":
                # 任务完成，发送结果处理事件
                event = {
                    "type": "deep_research_result",
                    "ticker": ticker,
                    "task_id": task_id
                }
                
                await r.lpush("event_queue", json.dumps(event, ensure_ascii=False))
                log("deep_research_result_queued", ticker=ticker, task_id=task_id)
                
                # 删除任务记录
                await r.delete(key)
                
            elif result.get("status") in ["failed", "timeout"]:
                # 任务失败或超时，记录日志并删除任务记录
                log("deep_research_task_failed", ticker=ticker, task_id=task_id, status=result.get("status"))
                await r.delete(key)
                
            # 如果任务还在运行，继续等待
                
    except Exception as e:
        log("deep_research_monitor_error", error=str(e))

async def main():
    """主循环"""
    log("deep_research_monitor_start")
    
    while True:
        try:
            await check_deep_research_tasks()
            await asyncio.sleep(config.deep_research.check_interval)
        except Exception as e:
            log("deep_research_monitor_main_error", error=str(e))
            await asyncio.sleep(60)  # 出错时等待1分钟

if __name__ == "__main__":
    asyncio.run(main())
