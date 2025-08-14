#!/bin/bash

echo "📝 股票智能助手系统日志"

# 检查Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ 未安装Docker Compose"
    exit 1
fi

# 显示Docker服务日志
echo ""
echo "🐳 Docker服务日志:"
echo "选择要查看的服务:"
echo "1) API服务 (api)"
echo "2) 轮询器 (poller)"
echo "3) 工作进程 (worker)"
echo "4) DeepResearch监控 (deep_research_monitor)"
echo "5) Redis (redis)"
echo "6) 所有服务"
echo "7) 实时跟踪所有日志"

read -p "请输入选择 (1-7): " choice

case $choice in
    1)
        echo "📰 查看API服务日志..."
        docker-compose logs api
        ;;
    2)
        echo "🔄 查看轮询器日志..."
        docker-compose logs poller
        ;;
    3)
        echo "⚙️  查看工作进程日志..."
        docker-compose logs worker
        ;;
    4)
        echo "🔬 查看DeepResearch监控日志..."
        docker-compose logs deep_research_monitor
        ;;
    5)
        echo "🔴 查看Redis日志..."
        docker-compose logs redis
        ;;
    6)
        echo "📋 查看所有服务日志..."
        docker-compose logs
        ;;
    7)
        echo "👀 实时跟踪所有日志 (按Ctrl+C退出)..."
        docker-compose logs -f
        ;;
    *)
        echo "❌ 无效选择"
        exit 1
        ;;
esac




