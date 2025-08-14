import os, json, time
from openai import OpenAI
from src.utils.config import config
from src.utils.prompts import prompt_manager

def _client():
    if config.openai.project_id:
        return OpenAI(project=config.openai.project_id)
    return OpenAI(api_key=config.openai.api_key)

def analyze_sentiment(text: str) -> dict:
    # Returns {'label': positive/neutral/negative, 'score': 0~1}
    try:
        c = _client()
        prompt = prompt_manager.get_sentiment_prompt(text)
        
        r = c.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        out = r.output[1].content[0].text.strip()
        data = json.loads(out)
        label = str(data.get("label","neutral")).lower()
        score = float(data.get("score", 0.5))
        return {"label": label, "score": score}
    except Exception as e:
        print(f"情感分析失败: {e}")
        return {"label":"neutral","score":0.5}

def value_screen(text: str) -> dict:
    # Keep if likely to affect earnings / share / regulatory / valuation
    try:
        c = _client()
        prompt = prompt_manager.get_value_screening_prompt(text)
        
        r = c.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        out = r.output[1].content[0].text.strip()
        data = json.loads(out)
        data["keep"] = bool(data.get("keep"))
        data["value_score"] = float(data.get("value_score", 0.0))
        data["category"] = (data.get("category") or "other").lower()
        data["reasons"] = data.get("reasons") or ""
        return data
    except Exception as e:
        print(f"价值筛选失败: {e}")
        return {"keep": False, "value_score": 0.0, "category":"other", "reasons": ""}

def quick_judge(context: dict) -> str:
    # short Chinese commentary for notification
    try:
        c = _client()
        prompt = prompt_manager.get_quick_judge_prompt(context)
        
        r = c.responses.create(
            model=config.openai.llm_model,
            input=prompt,
            reasoning={"effort": "minimal"}
        )
        return r.output[1].content[0].text.strip()
    except Exception as e:
        print(f"快速判断失败: {e}")
        return "（快评失败）"

def deep_research_chinese(ticker: str, evidence_summary: str) -> dict:
    # Chinese DeepResearch-like summary. Falls back to LLM if DR not available.
    c = _client()
    prompt = prompt_manager.get_deep_research_prompt(ticker, evidence_summary)
    
    try:
        # 使用DeepResearch模型
        r = c.responses.create(
            model=config.openai.deep_research_model,
            input=prompt,
            background=True,
            tools=[
                {'type': 'web_search_preview'}
            ]
        )
        
        # 返回任务ID，让调用方可以查询结果
        return {
            "task_id": r.id,
            "status": "queued",
            "message": f"DeepResearch任务已创建，任务ID: {r.id}。请使用query_deepresearch_result()函数查询结果。",
            "confidence": 0.8
        }
        
    except Exception as e:
        print(f"DeepResearch失败: {e}")
        # 如果DeepResearch失败，fallback到普通LLM
        try:
            prompt2 = prompt_manager.get_deep_research_prompt(ticker, evidence_summary, simple=True)
            
            r2 = c.responses.create(
                model=config.openai.llm_model,
                input=prompt2,
                reasoning={"effort": "minimal"}
            )
            out = r2.output[1].content[0].text.strip()
            data = json.loads(out)
            data["confidence"] = float(data.get("confidence", 0.55))
            return data
        except Exception as e2:
            print(f"LLM fallback也失败: {e2}")
            return {"highlights": [], "impacts": [], "uncertainties": [], "sources": [], "confidence": 0.5}

def query_deepresearch_result(task_id: str, max_wait: int = 2700) -> dict:
    """
    查询DeepResearch任务的结果
    
    Args:
        task_id: 任务ID
        max_wait: 最大等待时间（秒），默认45分钟
    
    Returns:
        包含结果或状态的字典
    """
    c = _client()
    start_time = time.time()
    
    while time.time() - start_time < max_wait:
        try:
            elapsed = int(time.time() - start_time)
            result = c.responses.retrieve(task_id)
            
            if result.status == 'completed':
                # 任务完成，解析结果
                try:
                    out = result.output_text.strip()
                    # 尝试解析为JSON，如果失败则返回原始文本
                    try:
                        data = json.loads(out)
                        data["confidence"] = float(data.get("confidence", 0.8))
                        data["task_id"] = task_id
                        data["status"] = "completed"
                        data["execution_time"] = elapsed
                        return data
                    except json.JSONDecodeError:
                        # 如果不是JSON格式，返回原始文本
                        return {
                            "task_id": task_id,
                            "status": "completed",
                            "content": out,
                            "confidence": 0.8,
                            "execution_time": elapsed,
                            "raw_output": True
                        }
                except Exception as e:
                    return {
                        "task_id": task_id,
                        "status": "error",
                        "error": f"解析结果失败: {str(e)}",
                        "confidence": 0.0
                    }
                    
            elif result.status == 'failed':
                return {
                    "task_id": task_id,
                    "status": "failed",
                    "error": result.error if result.error else "任务执行失败",
                    "confidence": 0.0
                }
            elif result.status in ['queued', 'running']:
                # 继续等待
                time.sleep(60)  # 等待1分钟
                continue
            else:
                # 未知状态
                time.sleep(60)
                continue
                
        except Exception as e:
            time.sleep(60)
            continue
    
    # 超时
    return {
        "task_id": task_id,
        "status": "timeout",
        "error": f"查询超时，已等待{max_wait}秒",
        "confidence": 0.0
    }
