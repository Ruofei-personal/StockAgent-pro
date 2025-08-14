import os
from typing import Optional, List
from dataclasses import dataclass
from pathlib import Path

@dataclass
class OpenAIConfig:
    """OpenAI配置"""
    api_key: str
    project_id: Optional[str] = None
    llm_model: str = "gpt-5"
    deep_research_model: str = "o4-mini-deep-research-2025-06-26"

@dataclass
class NewsConfig:
    """新闻配置"""
    tickers: List[str]
    rss_urls: List[str]
    keywords: List[str]
    value_score_threshold: float = 0.55
    check_interval_hours: int = 2  # 新闻检查间隔（小时）

@dataclass
class DeepResearchConfig:
    """DeepResearch配置"""
    evidence_window_hours: int = 24
    evidence_threshold: float = 2.0
    evidence_threshold_held: float = 1.6
    debounce_min: int = 15
    cooldown_hours: int = 8
    cooldown_hours_held: int = 6
    max_concurrent: int = 4
    fast_jump: float = 1.5
    check_interval: int = 300  # 5分钟

@dataclass
class RiskConfig:
    """风险管理配置"""
    poll_interval_sec: int = 7200  # 2小时，从1800秒改为7200秒
    stop_loss_pct: float = 0.07
    take_profit_pct: float = 0.15
    trail_stop_pct: float = 0.08
    risk_alert_cooldown_hr: int = 12

@dataclass
class StrategyConfig:
    """策略配置"""
    buy_score_min: float = 0.70
    max_buy_n: int = 3
    min_momentum_20d: float = 0.0
    require_price_above_sma50: bool = False

@dataclass
class ServiceConfig:
    """服务配置"""
    api_host: str = "0.0.0.0"
    api_port: int = 8080

@dataclass
class StorageConfig:
    """存储配置"""
    sqlite_path: str = "./data/agent.db"

@dataclass
class EmailConfig:
    """邮件配置"""
    smtp_host: Optional[str] = None
    smtp_port: int = 587
    smtp_user: Optional[str] = None
    smtp_pass: Optional[str] = None
    email_from: Optional[str] = None
    email_to: List[str] = None

@dataclass
class RedisConfig:
    """Redis配置"""
    url: str = "redis://redis:6379/0"

@dataclass
class AppConfig:
    """应用主配置"""
    openai: OpenAIConfig
    news: NewsConfig
    deep_research: DeepResearchConfig
    risk: RiskConfig
    strategy: StrategyConfig
    service: ServiceConfig
    storage: StorageConfig
    email: EmailConfig
    redis: RedisConfig

    @classmethod
    def from_env(cls) -> 'AppConfig':
        """从环境变量创建配置"""
        # OpenAI配置
        openai = OpenAIConfig(
            api_key=os.getenv("OPENAI_API_KEY", ""),
            project_id=os.getenv("OPENAI_PROJECT_ID"),
            llm_model=os.getenv("LLM_MODEL", "gpt-5"),
            deep_research_model=os.getenv("DEEPRESEARCH_MODEL", "o4-mini-deep-research-2025-06-26")
        )

        # 新闻配置
        tickers_str = os.getenv("TICKERS", "NVDA,MSFT,GOOGL,AMD,AMZN,META")
        tickers = [t.strip() for t in tickers_str.split(",") if t.strip()]
        
        rss_urls_str = os.getenv("NEWS_RSS", "")
        rss_urls = [u.strip() for u in rss_urls_str.split("|") if u.strip()]
        
        keywords_str = os.getenv("NEWS_KEYWORDS", "")
        keywords = [k.strip() for k in keywords_str.split(",") if k.strip()]
        
        news = NewsConfig(
            tickers=tickers,
            rss_urls=rss_urls,
            keywords=keywords,
            value_score_threshold=float(os.getenv("VALUE_SCORE_THRESHOLD", "0.55")),
            check_interval_hours=int(os.getenv("NEWS_CHECK_INTERVAL_HOURS", "2"))
        )

        # DeepResearch配置
        deep_research = DeepResearchConfig(
            evidence_window_hours=int(os.getenv("DR_EVIDENCE_WINDOW_HOURS", "24")),
            evidence_threshold=float(os.getenv("DR_EVIDENCE_THRESHOLD", "2.0")),
            evidence_threshold_held=float(os.getenv("DR_EVIDENCE_THRESHOLD_HELD", "1.6")),
            debounce_min=int(os.getenv("DR_DEBOUNCE_MIN", "15")),
            cooldown_hours=int(os.getenv("DR_COOLDOWN_HOURS", "8")),
            cooldown_hours_held=int(os.getenv("DR_COOLDOWN_HOURS_HELD", "6")),
            max_concurrent=int(os.getenv("DR_MAX_CONCURRENT", "4")),
            fast_jump=float(os.getenv("DR_FAST_JUMP", "1.5")),
            check_interval=int(os.getenv("DR_CHECK_INTERVAL", "300"))
        )

        # 风险管理配置
        risk = RiskConfig(
            poll_interval_sec=int(os.getenv("POLL_INTERVAL_SEC", "7200")),
            stop_loss_pct=float(os.getenv("STOP_LOSS_PCT", "0.07")),
            take_profit_pct=float(os.getenv("TAKE_PROFIT_PCT", "0.15")),
            trail_stop_pct=float(os.getenv("TRAIL_STOP_PCT", "0.08")),
            risk_alert_cooldown_hr=int(os.getenv("RISK_ALERT_COOLDOWN_HR", "12"))
        )

        # 策略配置
        strategy = StrategyConfig(
            buy_score_min=float(os.getenv("BUY_SCORE_MIN", "0.70")),
            max_buy_n=int(os.getenv("MAX_BUY_N", "3")),
            min_momentum_20d=float(os.getenv("MIN_MOMENTUM_20D", "0.0")),
            require_price_above_sma50=os.getenv("REQUIRE_PRICE_ABOVE_SMA50", "false").lower() == "true"
        )

        # 服务配置
        service = ServiceConfig(
            api_host=os.getenv("API_HOST", "0.0.0.0"),
            api_port=int(os.getenv("API_PORT", "8080"))
        )

        # 存储配置
        storage = StorageConfig(
            sqlite_path=os.getenv("SQLITE_PATH", "./data/agent.db")
        )

        # 邮件配置
        email_to_str = os.getenv("EMAIL_TO", "")
        email_to = [e.strip() for e in email_to_str.split(",") if e.strip()]
        
        email = EmailConfig(
            smtp_host=os.getenv("SMTP_HOST"),
            smtp_port=int(os.getenv("SMTP_PORT", "587")),
            smtp_user=os.getenv("SMTP_USER"),
            smtp_pass=os.getenv("SMTP_PASS"),
            email_from=os.getenv("EMAIL_FROM"),
            email_to=email_to
        )

        # Redis配置
        redis = RedisConfig(
            url=os.getenv("REDIS_URL", "redis://redis:6379/0")
        )

        return cls(
            openai=openai,
            news=news,
            deep_research=deep_research,
            risk=risk,
            strategy=strategy,
            service=service,
            storage=storage,
            email=email,
            redis=redis
        )

    def validate(self) -> bool:
        """验证配置的有效性"""
        if not self.openai.api_key:
            raise ValueError("OPENAI_API_KEY is required")
        
        if not self.news.tickers:
            raise ValueError("At least one TICKER is required")
        
        if not self.news.rss_urls:
            raise ValueError("At least one NEWS_RSS URL is required")
        
        if self.email.smtp_host and not all([self.email.smtp_user, self.email.smtp_pass, self.email.email_to]):
            raise ValueError("Email configuration incomplete")
        
        return True

# 全局配置实例
config = AppConfig.from_env()

# 为了向后兼容，保留原有的函数
def env_str(key: str, default: str = "") -> str:
    """获取字符串环境变量"""
    return os.getenv(key, default)

def env_int(key: str, default: int = 0) -> int:
    """获取整数环境变量"""
    try:
        return int(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

def env_float(key: str, default: float = 0.0) -> float:
    """获取浮点数环境变量"""
    try:
        return float(os.getenv(key, str(default)))
    except (ValueError, TypeError):
        return default

def env_bool(key: str, default: bool = False) -> bool:
    """获取布尔值环境变量"""
    val = os.getenv(key, str(default)).lower()
    return val in ('true', '1', 'yes', 'on')
