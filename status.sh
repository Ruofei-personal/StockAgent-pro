#!/bin/bash

echo "📊 股票智能助手系统状态"

# 检查Docker Compose
if ! command -v docker-compose &> /dev/null; then
    echo "❌ 未安装Docker Compose"
    exit 1
fi

# 显示Docker服务状态
echo ""
echo "🐳 Docker服务状态:"
docker-compose ps

# 检查端口占用
echo ""
echo "🔌 端口占用情况:"
if command -v netstat &> /dev/null; then
    netstat -tlnp 2>/dev/null | grep -E ":(8080|6379)" || echo "未找到相关端口"
elif command -v ss &> /dev/null; then
    ss -tlnp 2>/dev/null | grep -E ":(8080|6379)" || echo "未找到相关端口"
else
    echo "无法检查端口占用"
fi

# 检查API健康状态
echo ""
echo "🏥 API健康检查:"
if curl -s http://localhost:8080/health > /dev/null 2>&1; then
    echo "✅ API服务正常 (http://localhost:8080)"
else
    echo "❌ API服务异常"
fi

# 检查Redis连接
echo ""
echo "🔴 Redis连接检查:"
if command -v redis-cli &> /dev/null; then
    if redis-cli -h localhost -p 6379 ping > /dev/null 2>&1; then
        echo "✅ Redis连接正常"
    else
        echo "❌ Redis连接异常"
    fi
else
    echo "⚠️  未安装redis-cli，无法检查Redis状态"
fi

# 显示日志文件
echo ""
echo "📝 日志文件:"
if [ -d "logs" ]; then
    ls -la logs/ 2>/dev/null || echo "logs目录为空"
else
    echo "logs目录不存在"
fi

# 显示数据文件
echo ""
echo "💾 数据文件:"
if [ -d "data" ]; then
    ls -la data/ 2>/dev/null || echo "data目录为空"
else
    echo "data目录不存在"
fi




