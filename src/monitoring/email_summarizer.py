#!/usr/bin/env python3
"""
邮件汇总服务
按英国时间一天三封发送：早上9点、中午13点、下午18点
"""

import os, json, asyncio, time
from datetime import datetime, timezone, timedelta
import redis.asyncio as redis
from src.utils.logging import log
from src.utils.config import config
from src.notification.notifier import send_email

def _r():
    return redis.from_url(config.redis.url, decode_responses=True)

def get_uk_time():
    """获取英国时间"""
    # 英国时间 = UTC + 0 (夏令时) 或 UTC + 1 (冬令时)
    # 简化处理，使用UTC时间
    utc_time = datetime.now(timezone.utc)
    uk_time = utc_time.replace(tzinfo=timezone.utc)
    return uk_time

def should_send_email():
    """判断是否应该发送邮件"""
    uk_time = get_uk_time()
    hour = uk_time.hour
    
    # 英国时间：早上9点、中午13点、下午18点
    # 对应UTC时间：早上9点、中午13点、下午18点
    # 添加测试模式：如果环境变量TEST_MODE=1，则总是返回True
    if os.getenv("TEST_MODE") == "1":
        return True
    
    return hour in [9, 13, 18]

def get_email_period():
    """获取当前邮件时段"""
    uk_time = get_uk_time()
    hour = uk_time.hour
    
    if hour == 9:
        return "早上", "09:00"
    elif hour == 13:
        return "中午", "13:00"
    elif hour == 18:
        return "下午", "18:00"
    else:
        return "未知", "00:00"

async def collect_email_queue():
    """收集邮件队列中的所有邮件"""
    r = _r()
    emails = []
    
    try:
        # 获取队列中的所有邮件
        while True:
            email_data = await r.rpop("email_queue")
            if not email_data:
                break
            
            try:
                email_info = json.loads(email_data)
                emails.append(email_info)
            except json.JSONDecodeError:
                log("email_decode_error", data=email_data)
                continue
                
    except Exception as e:
        log("collect_email_error", error=str(e))
    
    return emails

def generate_summary_email(emails, period, time_str):
    """生成汇总邮件内容"""
    if not emails:
        return None, None
    
    # 按投资评分排序
    emails.sort(key=lambda x: x.get('investment_score', 0), reverse=True)
    
    # 统计信息
    total_count = len(emails)
    buy_count = sum(1 for e in emails if e.get('action') == '买入')
    watch_count = total_count - buy_count
    avg_score = sum(e.get('investment_score', 0) for e in emails) / total_count
    
    # 按优先级分组（支持新的邮件类型）
    high_priority = [e for e in emails if e.get('investment_score', 0) >= 0.7]
    medium_priority = [e for e in emails if 0.5 <= e.get('investment_score', 0) < 0.7]
    low_priority = [e for e in emails if e.get('investment_score', 0) < 0.5]
    
    # 生成邮件内容
    subject = f"[股票日报] {period}DeepResearch汇总 ({total_count}只股票) - {time_str}"
    
    body = f"""# 股票日报 - {period}DeepResearch汇总

## 📊 今日统计 ({time_str})
• 总触发数量：{total_count}只
• 买入建议：{buy_count}只
• 观望建议：{watch_count}只
• 平均投资评分：{avg_score:.2f}

"""

    if high_priority:
        body += f"""## 🔥 高优先级 - 建议立即关注：
"""
        for email in high_priority:
            body += f"""• **{email['ticker']}**: {email['action']}建议，投资评分{email['investment_score']:.2f}，证据分{email['evidence_score']:.1f}
  - 快评：{email['quick_judge']}
  - 推荐理由：{', '.join(email['reasons'][:2])}
  - 执行时间：{email['execution_time']/60:.1f}分钟

"""

    if medium_priority:
        body += f"""## ⚠️ 中优先级 - 建议关注：
"""
        for email in medium_priority:
            body += f"""• **{email['ticker']}**: {email['action']}建议，投资评分{email['investment_score']:.2f}，证据分{email['evidence_score']:.1f}
  - 快评：{email['quick_judge']}

"""

    if low_priority:
        body += f"""## 📈 低优先级 - 可关注：
"""
        for email in low_priority:
            body += f"""• **{email['ticker']}**: {email['action']}建议，投资评分{email['investment_score']:.2f}，证据分{email['evidence_score']:.1f}

---

## 📝 详细报告
所有详细报告已保存到数据库，可登录系统查看完整分析。

## ⏰ 下次汇总时间
• 早上：09:00
• 中午：13:00  
• 下午：18:00

---
*此邮件由股票代理系统自动生成，仅供参考，投资有风险，决策需谨慎。*
"""
    
    return subject, body

async def send_summary_email():
    """发送汇总邮件"""
    if not should_send_email():
        return
    
    period, time_str = get_email_period()
    emails = await collect_email_queue()
    
    if not emails:
        log("no_emails_to_send", period=period)
        return
    
    subject, body = generate_summary_email(emails, period, time_str)
    
    if subject and body:
        try:
            send_email(subject, body)
            log("summary_email_sent", period=period, count=len(emails))
        except Exception as e:
            log("summary_email_failed", period=period, error=str(e))

async def main():
    """主循环"""
    log("email_summarizer_start")
    
    while True:
        try:
            await send_summary_email()
            
            # 每分钟检查一次
            await asyncio.sleep(60)
            
        except Exception as e:
            log("email_summarizer_error", error=str(e))
            await asyncio.sleep(60)

if __name__ == "__main__":
    asyncio.run(main())
