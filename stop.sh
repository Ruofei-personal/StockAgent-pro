#!/bin/bash

echo "🛑 停止股票智能助手系统..."

# 检查Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ 未安装Docker Compose"
    exit 1
fi

# 停止所有服务
echo "🐳 停止所有Docker服务..."
docker-compose down

# 清理残留容器
echo "🧹 清理残留容器..."
docker rm -f stockagent-redis 2>/dev/null || echo "无残留Redis容器"

# 清理残留进程（以防万一）
echo "🔍 清理残留进程..."
pkill -f "src.core.server" 2>/dev/null
pkill -f "src.monitoring.news_monitor" 2>/dev/null
pkill -f "src.monitoring.price_monitor" 2>/dev/null
pkill -f "src.monitoring.deep_research_monitor" 2>/dev/null
pkill -f "src.core.worker" 2>/dev/null
pkill -f "src.core.poller" 2>/dev/null

echo "✅ 所有服务已停止！"
