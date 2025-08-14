#!/bin/bash

echo "🚀 启动股票智能助手系统..."

# 检查Docker
if ! command -v docker &> /dev/null; then
    echo "❌ 未安装Docker，请先安装Docker"
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ 未安装Docker Compose，请先安装Docker Compose"
    exit 1
fi

# 创建必要目录
echo "📁 创建必要目录..."
mkdir -p data
mkdir -p logs

# 检查环境变量文件
if [ ! -f .env ]; then
    echo "❌ 未找到.env文件，请先配置环境变量"
    exit 1
fi

# 启动所有服务
echo "🐳 使用Docker Compose启动所有服务..."
docker-compose up -d

# 等待服务启动
echo "⏳ 等待服务启动..."
sleep 10

# 检查服务状态
echo "🔍 检查服务状态..."
docker-compose ps

echo ""
echo "✅ 所有服务已启动！"
echo ""
echo "📱 前端地址: http://localhost:8080"
echo "🔌 API地址: http://localhost:8080/health"
echo "🔴 Redis地址: localhost:6379"
echo ""
echo "📋 服务状态:"
echo "   API服务: http://localhost:8080"
echo "   轮询器: 后台运行"
echo "   工作进程: 后台运行"
echo "   DeepResearch监控: 后台运行"
echo "   Redis: 后台运行"
echo ""
echo "🛑 停止所有服务: ./stop.sh"
echo "📊 查看状态: ./status.sh"
echo "📝 查看日志: ./logs.sh"
