import os, json, asyncio, time
import redis.asyncio as redis
from src.utils.logging import log
from src.utils import db
from src.analysis.llm_client import quick_judge, deep_research_chinese, query_deepresearch_result
from src.analysis.scoring import compute_buy_score
from src.notification.notifier import send_email, send_sms
from src.utils.config import config

# ==============================
# Redis 客户端工厂
# 说明：使用 .env 中的 REDIS_URL，通过我们封装的 config 读取，返回异步 redis 实例
# ==============================
def _r():
    return redis.from_url(config.redis.url, decode_responses=True)

# ==============================
# 处理 DeepResearch 触发事件（"want_deep"）
# 流程：
# 1) 去重/冷却/并发控制
# 2) 汇总近窗口证据摘要
# 3) 调用 deep_research_chinese：
#    - 若返回 status=queued，则只记录任务ID，等待结果事件（deep_research_result）
#    - 否则使用 fallback 的 LLM 直接给出简版报告
# 4) 计算候选打分（compute_buy_score）并发送邮件通知
# 5) 设置冷却时间
# ==============================
async def handle_want_deep(r, evt: dict):
    tkr = (evt.get("ticker") or "").upper()       # 标的代码（统一大写）
    ev  = float(evt.get("evidence", 0))            # 累计证据分（用于邮件说明/审计）
    if not tkr:
        return

    # ===== 持仓优先：根据是否持仓决定冷却时长 =====
    held = {h["ticker"] for h in db.list_holdings() if (h["qty"] or 0) > 0}
    cooldown = config.deep_research.cooldown_hours_held if tkr in held else config.deep_research.cooldown_hours

    # 冷却检查：相同 ticker 冷却期内直接忽略（防止频繁研究）
    if await r.get(f"dr:cool:{tkr}"):
        return

    # ===== 并发控制：限制同时运行的 DeepResearch 数量 =====
    running = int(await r.incr("dr:running"))
    if running > config.deep_research.max_concurrent:
        await r.decr("dr:running")
        return

    try:
        # 取近窗口内证据项（用于提示模型和写报告引用）
        evid_list = db.list_evidence(tkr, config.deep_research.evidence_window_hours, 20)
        evidence_summary = "\n".join([f"- [{e['tag']}] {e['title']} ({e['source']})" for e in evid_list])
        
        # ===== 创建 DeepResearch 任务 / 或回退 LLM =====
        rep = deep_research_chinese(tkr, evidence_summary)
        
        if rep.get("status") == "queued":
            # 情况 A：DeepResearch 异步任务已进入队列
            task_id = rep.get("task_id")
            log("deep_research_queued", ticker=tkr, task_id=task_id)
            # 存储任务ID，供后续结果回调查询（超时 1 小时）
            await r.setex(f"dr:task:{tkr}", 3600, task_id)
            # 不在此时发送邮件，等结果出来再统一通知
        else:
            # 情况 B：使用 fallback 的 LLM 同步返回一个结构化/半结构化结果
            title = f"{tkr} 近30天要点（LLM分析）"
            sources_json = json.dumps(rep.get("sources", []), ensure_ascii=False)
            # 落库中文报告（content 存 JSON 字符串，sources 以 JSON 列表保存）
            db.insert_report(tkr, title, json.dumps(rep, ensure_ascii=False), sources_json, ev, float(rep.get("confidence",0.6)))

            # ===== 计算候选打分 =====
            # 注意：compute_buy_score 内部可实现“动态权重”（基于 SPY 趋势），此处只调用即可
            base_score, reasons = compute_buy_score(tkr)
            report_conf = float(rep.get("confidence", 0.6))
            final_score = max(0.0, min(1.0, 0.7*base_score + 0.3*report_conf))

            # 保存候选打分与理由
            db.execute("INSERT INTO candidates(ticker,score,reasons,created_at) VALUES(?,?,?,datetime('now'))",
                       (tkr, final_score, "\n".join(reasons)))

            # ===== 快评（中文） =====
            quick = quick_judge({
                "type":"llm_analysis_done",
                "ticker":tkr,
                "evidence":ev,
                "score":final_score,
                "reasons":reasons
            })

            # ===== 生成操作建议邮件（≥0.7 买入；否则观望） =====
            action = "买入" if final_score >= 0.7 else "观望"
            body = f"""[股票操作建议] {tkr} - {action}

证据分: {ev:.2f}
投资评分: {final_score:.2f}
操作建议: {action}

推荐理由:
{chr(10).join(reasons)}

快评: {quick}

（详细报告已保存到数据库）"""
            send_email(f"[股票操作建议] {tkr} - {action}", body)

        # ===== 设置冷却 =====
        await r.setex(f"dr:cool:{tkr}", cooldown*3600, "1")
        log("deep_queued", ticker=tkr, evidence=ev)
        
    finally:
        # 并发计数 -1（无论成功失败都要释放名额）
        await r.decr("dr:running")

# ==============================
# 处理 DeepResearch 结果事件（"deep_research_result"）
# 说明：当异步 DeepResearch 任务完成时，会推送该事件到队列；
#       这里负责查询结果、存库、算分、发通知。
# ==============================
async def handle_deep_research_result(r, evt: dict):
    tkr = evt.get("ticker", "").upper()     # 标的
    task_id = evt.get("task_id", "")         # 任务ID（由创建时返回）
    
    if not tkr or not task_id:
        return
    
    try:
        # 查询 DeepResearch 结果（内部封装了 API 调用/解析）
        result = query_deepresearch_result(task_id)
        
        if result.get("status") == "completed":
            # ===== 任务完成 =====
            if result.get("raw_output", False):
                # A. 返回原始文本，需要直接落库为全文报告
                content = result.get("content", "")
                title = f"{tkr} 深度研究报告（DeepResearch）"
                db.insert_report(tkr, title, content, "", 0.0, result.get("confidence", 0.8))
                
                # 结合估值/动量打分（compute_buy_score 可内含动态权重）
                base_score, reasons = compute_buy_score(tkr)
                report_conf = result.get("confidence", 0.8)
                final_score = max(0.0, min(1.0, 0.7*base_score + 0.3*report_conf))
                
                db.execute("INSERT INTO candidates(ticker,score,reasons,created_at) VALUES(?,?,?,datetime('now'))",
                           (tkr, final_score, "\n".join(reasons)))
                
                # 生成中文快评
                quick = quick_judge({
                    "type":"deep_research_completed",
                    "ticker":tkr,
                    "content_length":len(content),
                    "score":final_score,
                    "reasons":reasons
                })
                
                # 将邮件信息存储到队列，等待汇总发送
                email_info = {
                    "type": "deep_research_summary",  # 统一邮件类型
                    "ticker": tkr,
                    "action": "买入" if final_score >= 0.7 else "观望",
                    "evidence_score": result.get('evidence', 0.0),
                    "investment_score": final_score,
                    "reasons": reasons,
                    "quick_judge": quick,
                    "execution_time": result.get('execution_time', 0),
                    "timestamp": time.time()
                }
                await r.lpush("email_queue", json.dumps(email_info, ensure_ascii=False))
                log("email_queued", ticker=tkr, action=email_info["action"])
                
                log("deep_research_completed", ticker=tkr, task_id=task_id, content_length=len(content), score=final_score)
                
            else:
                # B. 已是结构化 JSON 结果（包含 sources/highlights 等），直接 JSON 落库
                title = f"{tkr} 深度研究报告（DeepResearch）"
                sources_json = json.dumps(result.get("sources", []), ensure_ascii=False)
                db.insert_report(tkr, title, json.dumps(result, ensure_ascii=False), sources_json, 0.0, result.get("confidence", 0.8))
                
                # 此处可复用同样的评分/通知逻辑（如需）
                log("deep_research_completed_json", ticker=tkr, task_id=task_id)
                
        elif result.get("status") == "failed":
            # 任务失败：记录日志，不发邮件，避免噪音
            log("deep_research_failed", ticker=tkr, task_id=task_id, error=result.get("error", ""))
            
        elif result.get("status") == "timeout":
            # 任务超时：记录日志，不发邮件
            log("deep_research_timeout", ticker=tkr, task_id=task_id)
            
    except Exception as e:
        # 查询或处理出现异常：记录错误，便于排查
        log("deep_research_result_error", ticker=tkr, task_id=task_id, error=str(e))

# ==============================
# 处理风险事件（止损/止盈/追踪止损）
# 说明：这里只发邮件提示，不直接下单；实际交易由你确认。
# ==============================
async def handle_risk(r, evt: dict):
    t = evt.get("type")                 # 风险类型：stop_loss/take_profit/trailing_stop
    tkr = evt.get("ticker")            # 标的
    
    # 根据风险类型组合操作建议文案
    if t == "stop_loss":
        action = "卖出"; reason = "触发止损，建议立即卖出"
    elif t == "take_profit":
        action = "卖出"; reason = "达到止盈目标，建议获利了结"
    elif t == "trailing_stop":
        action = "卖出"; reason = "触发追踪止损，建议卖出"
    else:
        action = "关注"; reason = "风险事件，建议关注"
    
    body = f"""[股票操作建议] {tkr} - {action}

风险类型: {t.upper()}
操作建议: {action}
原因: {reason}

当前价格: {evt.get('price', 'N/A')}
触发阈值: {evt.get('threshold', 'N/A')}

建议立即关注并考虑{action}操作"""
    
    send_email(f"[股票操作建议] {tkr} - {action}", body)

# ==============================
# 主循环：从 Redis 队列消费事件并分发
# 支持的事件：want_deep / deep_research_result / stop_loss / take_profit / trailing_stop
# ==============================
async def main():
    r = _r()
    log("worker_start")
    while True:
        try:
            # 从右侧阻塞弹出事件（队列为空时最多等待5秒）
            item = await r.brpop("event_queue", timeout=5)
            if not item:
                await asyncio.sleep(0.1)
                continue
            _, raw = item
            evt = json.loads(raw)
            et = evt.get("type")
            
            # 事件路由
            if et == "want_deep":
                await handle_want_deep(r, evt)
            elif et == "deep_research_result":
                await handle_deep_research_result(r, evt)
            elif et in ("stop_loss","take_profit","trailing_stop"):
                await handle_risk(r, evt)
            else:
                log("evt_skip", et=et)
        except Exception as ex:
            # 捕获所有异常，避免 worker 退出
            log("worker_error", err=str(ex))

if __name__ == "__main__":
    asyncio.run(main())
