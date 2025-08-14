# 配置系统参考文档

## 概述

新的配置系统使用类型化的数据类来管理所有配置，替代了之前分散的 `os.getenv()` 调用。这种方式更加优雅、类型安全，并且易于维护。

## 配置结构

### 1. OpenAI配置 (`config.openai`)

```python
@dataclass
class OpenAIConfig:
    api_key: str                    # OpenAI API密钥
    project_id: Optional[str]       # OpenAI项目ID（可选）
    llm_model: str                  # LLM模型名称
    deep_research_model: str        # DeepResearch模型名称
```

**环境变量:**
- `OPENAI_API_KEY` - 必需
- `OPENAI_PROJECT_ID` - 可选
- `LLM_MODEL` - 默认: "gpt-5"
- `DEEPRESEARCH_MODEL` - 默认: "o4-mini-deep-research-2025-06-26"

### 2. 新闻配置 (`config.news`)

```python
@dataclass
class NewsConfig:
    tickers: List[str]              # 监控的股票代码列表
    rss_urls: List[str]             # RSS源URL列表
    keywords: List[str]             # 关键词列表
    value_score_threshold: float    # 价值评分阈值
```

**环境变量:**
- `TICKERS` - 逗号分隔的股票代码，默认: "NVDA,MSFT,GOOGL,AMD,AMZN,META"
- `NEWS_RSS` - 管道符分隔的RSS URL，默认: ""
- `NEWS_KEYWORDS` - 逗号分隔的关键词，默认: ""
- `VALUE_SCORE_THRESHOLD` - 默认: 0.55

### 3. DeepResearch配置 (`config.deep_research`)

```python
@dataclass
class DeepResearchConfig:
    evidence_window_hours: int      # 证据收集时间窗口
    evidence_threshold: float       # 证据阈值
    evidence_threshold_held: float  # 持仓股票证据阈值
    debounce_min: int              # 防抖时间（分钟）
    cooldown_hours: int            # 冷却时间（小时）
    cooldown_hours_held: int       # 持仓股票冷却时间
    max_concurrent: int            # 最大并发任务数
    fast_jump: float               # 快速跳转阈值
    check_interval: int            # 检查间隔（秒）
```

**环境变量:**
- `DR_EVIDENCE_WINDOW_HOURS` - 默认: 24
- `DR_EVIDENCE_THRESHOLD` - 默认: 2.0
- `DR_EVIDENCE_THRESHOLD_HELD` - 默认: 1.6
- `DR_DEBOUNCE_MIN` - 默认: 15
- `DR_COOLDOWN_HOURS` - 默认: 8
- `DR_COOLDOWN_HOURS_HELD` - 默认: 6
- `DR_MAX_CONCURRENT` - 默认: 4
- `DR_FAST_JUMP` - 默认: 1.5
- `DR_CHECK_INTERVAL` - 默认: 300

### 4. 风险管理配置 (`config.risk`)

```python
@dataclass
class RiskConfig:
    poll_interval_sec: int         # 轮询间隔（秒）
    stop_loss_pct: float          # 止损百分比
    take_profit_pct: float        # 止盈百分比
    trail_stop_pct: float         # 追踪止损百分比
    risk_alert_cooldown_hr: int   # 风险警报冷却时间（小时）
```

**环境变量:**
- `POLL_INTERVAL_SEC` - 默认: 300
- `STOP_LOSS_PCT` - 默认: 0.07 (7%)
- `TAKE_PROFIT_PCT` - 默认: 0.15 (15%)
- `TRAIL_STOP_PCT` - 默认: 0.08 (8%)
- `RISK_ALERT_COOLDOWN_HR` - 默认: 12

### 5. 策略配置 (`config.strategy`)

```python
@dataclass
class StrategyConfig:
    buy_score_min: float           # 买入评分最小值
    max_buy_n: int                # 最大买入数量
    min_momentum_20d: float       # 最小20日动量
    require_price_above_sma50: bool # 要求价格在SMA50之上
```

**环境变量:**
- `BUY_SCORE_MIN` - 默认: 0.70
- `MAX_BUY_N` - 默认: 3
- `MIN_MOMENTUM_20D` - 默认: 0.0
- `REQUIRE_PRICE_ABOVE_SMA50` - 默认: false

### 6. 服务配置 (`config.service`)

```python
@dataclass
class ServiceConfig:
    api_host: str                 # API主机地址
    api_port: int                 # API端口
```

**环境变量:**
- `API_HOST` - 默认: "0.0.0.0"
- `API_PORT` - 默认: 8080

### 7. 存储配置 (`config.storage`)

```python
@dataclass
class StorageConfig:
    sqlite_path: str              # SQLite数据库路径
```

**环境变量:**
- `SQLITE_PATH` - 默认: "./data/agent.db"

### 8. 邮件配置 (`config.email`)

```python
@dataclass
class EmailConfig:
    smtp_host: Optional[str]      # SMTP主机
    smtp_port: int                # SMTP端口
    smtp_user: Optional[str]      # SMTP用户名
    smtp_pass: Optional[str]      # SMTP密码
    email_from: Optional[str]     # 发件人地址
    email_to: List[str]           # 收件人地址列表
```

**环境变量:**
- `SMTP_HOST` - 默认: None
- `SMTP_PORT` - 默认: 587
- `SMTP_USER` - 默认: None
- `SMTP_PASS` - 默认: None
- `EMAIL_FROM` - 默认: None
- `EMAIL_TO` - 逗号分隔的收件人地址

### 9. Redis配置 (`config.redis`)

```python
@dataclass
class RedisConfig:
    url: str                      # Redis连接URL
```

**环境变量:**
- `REDIS_URL` - 默认: "redis://redis:6379/0"

## 使用方法

### 1. 基本访问

```python
from src.utils.config import config

# 访问OpenAI配置
api_key = config.openai.api_key
model = config.openai.llm_model

# 访问新闻配置
tickers = config.news.tickers
rss_urls = config.news.rss_urls

# 访问DeepResearch配置
threshold = config.deep_research.evidence_threshold
cooldown = config.deep_research.cooldown_hours
```

### 2. 配置验证

```python
try:
    config.validate()
    print("配置验证通过")
except ValueError as e:
    print(f"配置验证失败: {e}")
```

### 3. 动态创建配置

```python
from src.utils.config import AppConfig

# 从环境变量创建新配置
new_config = AppConfig.from_env()

# 验证配置
new_config.validate()
```

### 4. 向后兼容

为了保持向后兼容，仍然保留了原有的函数：

```python
from src.utils.config import env_str, env_int, env_float, env_bool

# 这些函数仍然可用
api_key = env_str("OPENAI_API_KEY")
port = env_int("API_PORT", 8080)
threshold = env_float("DR_EVIDENCE_THRESHOLD", 2.0)
debug = env_bool("DEBUG", False)
```

## 环境变量示例

```bash
# OpenAI配置
OPENAI_API_KEY=sk-...
OPENAI_PROJECT_ID=proj_...
LLM_MODEL=gpt-5
DEEPRESEARCH_MODEL=o4-mini-deep-research-2025-06-26

# 新闻配置
TICKERS=NVDA,MSFT,GOOGL,AMD,AMZN,META
NEWS_RSS=https://feeds.finance.yahoo.com/rss/2.0/headline|https://www.cnbc.com/id/100003114/device/rss/rss.html
NEWS_KEYWORDS=earnings,revenue,profit,loss,merger,acquisition
VALUE_SCORE_THRESHOLD=0.55

# DeepResearch配置
DR_EVIDENCE_THRESHOLD=2.0
DR_EVIDENCE_THRESHOLD_HELD=1.6
DR_COOLDOWN_HOURS=8
DR_MAX_CONCURRENT=4

# 风险管理配置
STOP_LOSS_PCT=0.07
TAKE_PROFIT_PCT=0.15
TRAIL_STOP_PCT=0.08

# 邮件配置
SMTP_HOST=smtp.gmail.com
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
EMAIL_TO=recipient1@example.com,recipient2@example.com
```

## 优势

1. **类型安全**: 使用数据类和类型提示
2. **集中管理**: 所有配置在一个地方
3. **易于维护**: 结构化的配置对象
4. **向后兼容**: 保留原有函数
5. **验证支持**: 内置配置验证
6. **IDE支持**: 更好的自动补全和错误检查

## 测试配置

运行配置测试脚本：

```bash
python test_config.py
```

这将验证所有配置是否正确加载和验证。
