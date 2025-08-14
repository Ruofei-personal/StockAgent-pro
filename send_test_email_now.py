#!/usr/bin/env python3
"""
直接发送测试邮件，不管时间限制
"""

import sys
import os
sys.path.append(os.path.dirname(__file__))

# 手动加载.env文件
from dotenv import load_dotenv
load_dotenv()

from src.notification.notifier import send_email

def send_test_email():
    """发送测试邮件"""
    print("🚀 直接发送测试邮件...")
    
    # 测试邮件：DeepResearch汇总
    subject = "[股票日报] 测试DeepResearch汇总 (1只股票) - 22:00"
    
    body = """# 股票日报 - 测试DeepResearch汇总

## 📊 今日统计 (22:00)
• 总触发数量：1只
• 买入建议：1只
• 观望建议：0只
• 平均投资评分：0.85

## 🔥 高优先级 - 建议立即关注：
• **NVDA**: 买入建议，投资评分0.85，证据分2.8
  - 快评：强烈买入建议，AI革命核心受益者
  - 推荐理由：AI芯片需求强劲, 财报超预期
  - 执行时间：30.0分钟

---

## 📝 详细报告
所有详细报告已保存到数据库，可登录系统查看完整分析。

## ⏰ 下次汇总时间
• 早上：09:00
• 中午：13:00  
• 下午：18:00

---
*此邮件由股票代理系统自动生成，仅供参考，投资有风险，决策需谨慎。*"""
    
    try:
        print("📧 正在发送邮件...")
        send_email(subject, body)
        print("✅ 邮件发送成功！")
        print("请检查你的邮箱，看是否收到这封测试邮件")
        
    except Exception as e:
        print(f"❌ 邮件发送失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    send_test_email()
