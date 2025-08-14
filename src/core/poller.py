import os, json, time, asyncio
import redis.asyncio as redis
from src.utils.logging import log
from src.monitoring.news_monitor import iter_entries, entry_id
from src.analysis.llm_client import analyze_sentiment, value_screen
from src.analysis.dr_trigger import process_news_item
from src.monitoring.price_monitor import check_risk_events
from src.utils.config import config
from src.utils import db
from src.utils.ticker_mapping import find_related_tickers

# ==============================
# Redis 客户端工厂（异步）
# 说明：从配置对象读取 REDIS URL，返回可 await 的 redis 实例
# ==============================
def _r():
    return redis.from_url(config.redis.url, decode_responses=True)

# ==============================
# 统一的事件入队函数
# 说明：把任意 dict 事件序列化为 JSON，压入 Redis 列表（左侧 push），
#       供 worker 端通过 BRPOP 消费。
# ==============================
async def push_event(r, evt: dict):
    await r.lpush("event_queue", json.dumps(evt, ensure_ascii=False))

# ==============================
# 新闻轮询主循环
# 职责：
# 1) 迭代所有 RSS 源，逐条解析 entry
# 2) 去重（基于 link+published 哈希），避免重复处理
# 3) 情绪分析 + 价值轻筛（规则+LLM）
# 4) 进入证据累计（process_news_item）并计算总证据分
# 5) 触发式 DR：阈值 + 去抖 + 冷却 + 跃升判断，合格则发 want_deep 事件
# 6) 每轮休眠 config.news.check_interval_hours 小时
# ==============================
async def run_news_loop():
    r = _r()                                   # Redis 连接
    seen_key = "rss:seen"                      # 已处理 entry 的集合，用于 RSS 去重
    last_total = {}                            # 记录各 ticker 上一次的证据总分，用于“跃升”判断
    while True:
        try:
            for e in iter_entries():           # 遍历所有 RSS entries（已封装在 monitoring/news_monitor.py）
                eid = entry_id(e)              # 计算条目唯一 ID（link+published 哈希）
                if await r.sismember(seen_key, eid):
                    continue                   # 已处理过，跳过
                await r.sadd(seen_key, eid)    # 标记已处理（注意：当前无过期策略，长期运行集合会增长）

                # ===== LLM 情绪分析（便宜、快，结果用于情绪滑窗与证据权重小修正） =====
                text = (e.get("title","") + " " + e.get("summary","")).strip()
                s = analyze_sentiment(text)

                # ===== 智能股票代码识别：支持公司名称映射和LLM识别 =====
                tickers = find_related_tickers(text, use_llm=True)
                if not tickers:
                    continue                   # 找不到关联标的，跳过

                # ===== 价值轻筛（规则+LLM Gate） =====
                # 目的：仅保留“可能影响 财报/份额/监管/估值”的信息，降低 DR 触发敏感度
                try:
                    vs = value_screen(text)
                    keep = bool(vs.get("keep")) and float(vs.get("value_score",0)) >= config.news.value_score_threshold
                except Exception:
                    keep = False               # LLM 异常时，保守丢弃（也可以改为只走硬规则）
                if not keep:
                    continue

                # ===== GPT去重处理 =====
                from src.analysis.deduplication import deduplicate_news_batch
                
                # 收集当前时间窗口内的所有新闻
                current_news = []
                for ticker in tickers:
                    # 获取该股票最近24小时的新闻
                    from src.utils import db
                    recent_news = db.list_evidence(ticker, 24, 50)
                    
                    # 转换为去重格式
                    for news in recent_news:
                        current_news.append({
                            "title": news.get("title", ""),
                            "summary": news.get("summary", ""),
                            "source": news.get("source", ""),
                            "score": news.get("score", 0.0),
                            "ticker": ticker,
                            "timestamp": news.get("ts", "")
                        })
                
                # 添加当前新闻
                current_news.append({
                    "title": e.get("title", ""),
                    "summary": e.get("summary", ""),
                    "source": e.get("source", ""),
                    "score": 0.0,  # 待计算
                    "ticker": tickers[0],  # 主要股票
                    "timestamp": e.get("published", "")
                })
                
                # 执行GPT去重
                dedup_result = deduplicate_news_batch(current_news, tickers[0], 24)
                
                # 记录去重统计
                if dedup_result["deduplication_stats"]["duplicates"] > 0:
                    log("news_deduplication_applied", 
                        ticker=tickers[0],
                        total=dedup_result["deduplication_stats"]["total"],
                        unique=dedup_result["deduplication_stats"]["unique"],
                        duplicates=dedup_result["deduplication_stats"]["duplicates"])
                
                # ===== 进入证据累计（写 SQLite；返回当前窗口内总证据分） =====
                # 只处理去重后的新闻
                unique_news = dedup_result["unique_news"]
                totals = {}
                
                for news in unique_news:
                    if news.get("ticker") in tickers:
                        # 处理每条去重后的新闻
                        news_data = {
                            "title": news["title"],
                            "summary": news["summary"],
                            "link": news.get("source", ""),
                            "source": news["source"]
                        }
                        
                        # 重新计算权重（考虑相似性衰减）
                        from src.analysis.dr_trigger import process_news_item
                        news_totals = process_news_item(news_data, [news["ticker"]], s)
                        
                        # 累加到总结果
                        for ticker, total in news_totals.items():
                            if ticker not in totals:
                                totals[ticker] = 0.0
                            totals[ticker] += total

                # ===== 触发式 DeepResearch 判定 =====
                for tkr, total in totals.items():
                    # 根据是否持仓，使用不同触发阈值（持仓更敏感）
                    held = {x["ticker"] for x in db.list_holdings() if (x["qty"] or 0) > 0}
                    thr = config.deep_research.evidence_threshold_held if tkr in held else config.deep_research.evidence_threshold

                    # 跃升检测：与上次总分比较，若短时跳升 >= fast_jump，可跳过去抖直接触发
                    prev = last_total.get(tkr, 0.0)
                    last_total[tkr] = float(total)
                    jump = float(total) - float(prev)
                    fast = jump >= config.deep_research.fast_jump

                    # 去抖/冷却键名
                    debounce_key = f"dr:debounce:{tkr}"
                    cooldown_key = f"dr:cool:{tkr}"

                    # 冷却中则跳过（避免短时间重复 DR）
                    if await r.get(cooldown_key):
                        continue

                    now = int(time.time())
                    dts = await r.get(debounce_key)   # 首次触发时会写入一个时间戳，用于去抖窗口

                    should_fire = False
                    if total >= thr:                  # 达到阈值才考虑触发
                        if fast:                      # 跃升显著 → 立即触发（跳过去抖）
                            should_fire = True
                        else:
                            if not dts:
                                # 首次达到阈值：写入去抖时间戳，并设置过期（去抖窗口=debounce_min）
                                await r.setex(debounce_key, config.deep_research.debounce_min*60, str(now))
                            else:
                                # 已在去抖窗口，若等待已满 → 触发
                                if now - int(dts) >= config.deep_research.debounce_min*60:
                                    should_fire = True

                    if should_fire:
                        # 推送 DR 请求事件，由 worker 消费并实际调用 DeepResearch
                        await push_event(r, {"type":"want_deep","ticker":tkr,"evidence":float(total)})
                        await r.delete(debounce_key)   # 触发后删除去抖键，重置状态

                    # 记录证据累计日志，便于观察触发频率与调参
                    log("evidence_acc", ticker=tkr, total=round(float(total),3), jump=round(float(jump),3), fast=fast)
        except Exception as ex:
            # 捕获并记录新闻循环异常，防止任务退出
            log("news_loop_error", err=str(ex))

        # 轮询频率：按“小时”为单位（与 RSS 更新频率匹配；若想更快可调小该值）
        await asyncio.sleep(config.news.check_interval_hours * 3600)

# ==============================
# 价格/风控轮询主循环
# 职责：周期性扫描持仓，生成止损/止盈/移动止损事件，放入队列
# ==============================
async def run_price_loop():
    r = _r()
    while True:
        try:
            events = check_risk_events()       # 返回风控事件列表（见 monitoring/price_monitor.py）
            for evt in events:
                await push_event(r, evt)       # 入队，交由 worker 发送风险提醒邮件
        except Exception as ex:
            log("price_loop_error", err=str(ex))
        # 休眠秒数：从 config.risk.poll_interval_sec 读取（建议几分钟一次）
        await asyncio.sleep(config.risk.poll_interval_sec)

# ==============================
# 主启动入口：并发跑两个循环（新闻 + 价格）
# ==============================
async def main():
    await asyncio.gather(run_news_loop(), run_price_loop())

if __name__ == "__main__":
    asyncio.run(main())
