# 🚀 股票智能助手启动脚本使用说明

## 📋 脚本概览

- **`start.sh`** - 启动整个系统
- **`stop.sh`** - 停止所有服务
- **`status.sh`** - 查看服务状态
- **`logs.sh`** - 查看服务日志

## 🚀 快速开始

### 1. 启动系统
```bash
./start.sh
```

这将：
- 检查Docker和Docker Compose
- 验证环境变量配置
- 启动所有服务（API、轮询器、工作进程、DeepResearch监控、Redis）
- 等待服务启动完成
- 显示服务状态

### 2. 查看状态
```bash
./status.sh
```

显示：
- Docker服务状态
- 端口占用情况
- API健康状态
- Redis连接状态
- 日志和数据文件

### 3. 查看日志
```bash
./logs.sh
```

提供交互式日志查看：
- 选择特定服务
- 查看所有服务日志
- 实时跟踪日志

### 4. 停止系统
```bash
./stop.sh
```

停止所有服务并清理资源。

## 🐳 服务架构

```
┌─────────────────┐    ┌─────────────────┐    ┌─────────────────┐
│   前端/API      │    │    轮询器       │    │   工作进程      │
│   (端口8080)    │    │  (新闻/价格)    │    │ (DeepResearch)  │
└─────────────────┘    └─────────────────┘    └─────────────────┘
         │                       │                       │
         └───────────────────────┼───────────────────────┘
                                 │
                    ┌─────────────────┐
                    │     Redis       │
                    │   (端口6379)    │
                    └─────────────────┘
```

## 🔧 前置要求

1. **Docker** - 安装Docker Engine
2. **Docker Compose** - 安装Docker Compose
3. **环境变量** - 配置`.env`文件

## 📁 目录结构

```
stock-agent-dr/
├── start.sh              # 启动脚本
├── stop.sh               # 停止脚本
├── status.sh             # 状态查看
├── logs.sh               # 日志查看
├── docker-compose.yml    # Docker配置
├── .env                  # 环境变量
├── data/                 # 数据文件
└── logs/                 # 日志文件
```

## 🚨 故障排除

### 常见问题

1. **端口被占用**
   ```bash
   # 检查端口占用
   netstat -tlnp | grep :8080
   # 或
   ss -tlnp | grep :8080
   ```

2. **服务启动失败**
   ```bash
   # 查看详细日志
   ./logs.sh
   # 或直接查看Docker日志
   docker-compose logs
   ```

3. **环境变量问题**
   ```bash
   # 检查.env文件
   cat .env
   # 验证配置
   docker-compose config
   ```

### 手动操作

如果需要手动操作：

```bash
# 启动特定服务
docker-compose up -d api

# 重启服务
docker-compose restart worker

# 查看实时日志
docker-compose logs -f poller

# 进入容器调试
docker-compose exec api bash
```

## 📊 监控和维护

### 定期检查
- 使用 `./status.sh` 检查服务状态
- 使用 `./logs.sh` 查看错误日志
- 监控Redis内存使用情况

### 备份数据
```bash
# 备份数据库
cp data/agent.db data/agent.db.backup.$(date +%Y%m%d_%H%M%S)

# 备份环境配置
cp .env .env.backup.$(date +%Y%m%d_%H%M%S)
```

## 🔄 更新和升级

1. 停止服务：`./stop.sh`
2. 拉取最新代码
3. 更新环境变量（如需要）
4. 重新启动：`./start.sh`

## 📞 支持

如果遇到问题：
1. 检查日志：`./logs.sh`
2. 查看状态：`./status.sh`
3. 重启服务：`./stop.sh && ./start.sh`




